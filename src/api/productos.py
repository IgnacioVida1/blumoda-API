from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlmodel import Session, select
from sqlalchemy import func
from src.database.database import get_session
from src.models.models import Producto, Variante
from src.models.categoria import Categoria
from src.schemas.producto import ProductoCreate, ProductoRead, ProductoPatch, ProductoUpdate, VarianteRead, VarianteCreate, VarianteUpdate, VariantePatch, PaginatedResponse
from src.core.security import get_current_admin

import boto3
import os
from botocore.exceptions import ClientError
from botocore.client import Config
import shutil
import uuid
from fastapi import UploadFile, File

error_404 = ["Producto no encontrado"]

router_publico = APIRouter(prefix="/productos", tags=["Productos (publico)"])

# --- Listar todos los productos ---
@router_publico.get("/", response_model=PaginatedResponse[ProductoRead])
def listar_productos(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0, description="Registros a saltar"),
    limit: int = Query(20, ge=1, le=100, description="Cantidad máxima de registros a retornar"),
    categoria_id: Optional[int] = Query(None, description="Filtrar por categoría"),
    search: Optional[str] = Query(None, description="Buscar por nombre"),
    orden: Optional[str] = Query("nombre", description="Campo por el cual ordenar (nombre, precio)"),
    ):

    query = select(Producto).where(Producto.activo == True)

    if categoria_id is not None:
        query = query.where(Producto.categoria_id == categoria_id)

    if search and search.strip():
        query = query.where(Producto.nombre.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total = session.exec(count_query).one()

    if orden == "precio": 
        query = query.order_by(Producto.precio)
    else:
        query = query.order_by(Producto.nombre)

    query = query.offset(offset).limit(limit)

    items = session.exec(query).all()

    return PaginatedResponse[ProductoRead](total=total, offset=offset, limit=limit, items=items)

# --- Obtener un producto por ID ---
@router_publico.get("/{producto_id}", response_model=ProductoRead, responses={404: {"description": "Product Not Found"}})
def obtener_producto(producto_id: int, session: Session = Depends(get_session)):
    producto = session.get(Producto, producto_id)
    if not producto:
        raise HTTPException(status_code=404, detail=error_404[0])
    return producto


router = APIRouter(prefix="/admin/productos", tags=["Productos"], dependencies=[Depends(get_current_admin)])

@router.get("/", response_model=PaginatedResponse[ProductoRead])
def listar_todos_productos_admin(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    categoria_id: Optional[int] = Query(None, description="Filtrar por categoría"),
    search: Optional[str] = Query(None, description="Buscar por nombre"),
):
    query = select(Producto)
    if categoria_id is not None:
        query = query.where(Producto.categoria_id == categoria_id)
    if search:
        query = query.where(Producto.nombre.ilike(f"%{search}%"))
    
    query = query.order_by(Producto.nombre)
    
    count_query = select(func.count()).select_from(query.subquery())
    total = session.exec(count_query).one()
    items = session.exec(query.offset(offset).limit(limit)).all()

    # Cargar variantes para que el frontend no explote al leer prod.variantes
    for prod in items:
        variantes = session.exec(select(Variante).where(Variante.producto_id == prod.id)).all()
        prod.variantes = variantes if variantes else []

    return PaginatedResponse[ProductoRead](
        total=total, offset=offset, limit=limit, items=items
    )

# --- Listar por categoria y paginado
@router.get("/por-categoria")
def productos_por_categoria(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0, description="Offset de categorías"),
    limit: int = Query(3, ge=1, le=20, description="Categorías por página"),
    productos_offset: int = Query(0, ge=0, description="Offset de productos dentro de cada categoría"),
    productos_limit: int = Query(20, ge=1, le=50, description="Productos por categoría"),
    search: Optional[str] = Query(None, description="Buscar producto por nombre"),
):
    # 1. Paginar categorías
    cat_query = select(Categoria).order_by(Categoria.nombre)
    cat_count = select(func.count()).select_from(cat_query.subquery())
    total_categorias = session.exec(cat_count).one()
    categorias = session.exec(cat_query.offset(offset).limit(limit)).all()

    # 2. Para cada categoría, paginar sus productos y contar el total
    resultado = []
    for cat in categorias:
        # Contar total de productos de esta categoría (con filtro de búsqueda)
        prod_base = select(Producto).where(Producto.categoria_id == cat.id)
        if search:
            prod_base = prod_base.where(Producto.nombre.ilike(f"%{search}%"))

        prod_count_query = select(func.count()).select_from(prod_base.subquery())
        total_productos_cat = session.exec(prod_count_query).one()

        # Traer solo los productos de la página solicitada
        prod_query = prod_base.order_by(Producto.nombre).offset(productos_offset).limit(productos_limit)
        productos = session.exec(prod_query).all()

        # Cargar variantes de cada producto (solo de los de esta página)
        productos_con_variantes = []
        for prod in productos:
            variantes = session.exec(
                select(Variante).where(Variante.producto_id == prod.id)
            ).all()
            prod.variantes = variantes if variantes else []
            productos_con_variantes.append(prod)

        resultado.append({
            "categoria": cat,
            "productos": productos_con_variantes,
            "total_productos": total_productos_cat,  # <-- total real para la paginación interior
        })

    return {
        "total": total_categorias,          # total de categorías (paginación exterior)
        "offset": offset,
        "limit": limit,
        "productos_offset": productos_offset,
        "productos_limit": productos_limit,
        "items": resultado,
    }

# --- Crear un producto con sus variantes ---
@router.post("/", response_model=ProductoRead, status_code=status.HTTP_201_CREATED)
def crear_producto(producto_data: ProductoCreate, session: Session = Depends(get_session)):
    # Validar que la categoría exista si se envía
    if producto_data.categoria_id is not None:
        categoria = session.get(Categoria, producto_data.categoria_id)
        if not categoria:
            raise HTTPException(status_code=404, detail="Categoría no encontrada")

    producto = Producto(
        nombre=producto_data.nombre,
        descripcion=producto_data.descripcion,
        precio=producto_data.precio,
        activo=producto_data.activo,
        categoria_id=producto_data.categoria_id,
    )
    session.add(producto)
    session.commit()
    session.refresh(producto)

    for variante_data in producto_data.variantes:
        variante = Variante(**variante_data.model_dump(), producto_id=producto.id)
        session.add(variante)
    session.commit()
    session.refresh(producto)

    return producto

# --- Agregar una variante a un producto ---
@router.post("/{producto_id}/variantes", response_model=VarianteRead, status_code=201, responses={404: {"description": "Product Not Found"}, 400: {"description": "SKU already exists"}})
def agregar_variante(
    producto_id: int,
    variante_data: VarianteCreate,
    session: Session = Depends(get_session)
):
    producto = session.get(Producto, producto_id)
    if not producto:
        raise HTTPException(status_code=404, detail=error_404[0])

    variante = Variante(
        **variante_data.model_dump(),
        producto_id=producto_id
    )
    session.add(variante)
    session.commit()
    session.refresh(variante)
    return variante

# --- Eliminar un producto (y sus variantes en cascada) ---
@router.delete("/{producto_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {"description": "Product Not Found"}})
def eliminar_producto(producto_id: int, session: Session = Depends(get_session)):
    producto = session.get(Producto, producto_id)
    if not producto:
        raise HTTPException(status_code=404, detail=error_404[0])
    session.delete(producto)
    session.commit()
    return None

# --- Reemplazo total del producto ---
@router.put("/{producto_id}", response_model=ProductoRead, responses={404: {"description": "Product Not Found"}})
def reemplazar_producto(
    producto_id: int,
    producto_data: ProductoUpdate,
    session: Session = Depends(get_session)
):
    producto = session.get(Producto, producto_id)
    if not producto:
        raise HTTPException(status_code=404, detail=error_404[0])

    producto.nombre = producto_data.nombre
    producto.descripcion = producto_data.descripcion
    producto.categoria = producto_data.categoria_id
    producto.activo = producto_data.activo

    session.add(producto)
    session.commit()
    session.refresh(producto)
    return producto

# --- Actualización parcial de un producto ---
@router.patch("/{producto_id}", response_model=ProductoRead, responses={404: {"description": "Product Not Found"}})
def actualizar_producto_parcial(
    producto_id: int,
    producto_data: ProductoPatch,
    session: Session = Depends(get_session)
):
    producto = session.get(Producto, producto_id)
    if not producto:
        raise HTTPException(status_code=404, detail=error_404[0])

    datos = producto_data.model_dump(exclude_unset=True)
    for campo, valor in datos.items():
        setattr(producto, campo, valor)

    session.add(producto)
    session.commit()
    session.refresh(producto)
    return producto

# --- Reemplazo total de una variante ---
@router.put("/{producto_id}/variantes/{variante_id}", response_model=VarianteRead, responses={404: {"description": "Variante Not Found"}})
def reemplazar_variante(
    producto_id: int,
    variante_id: int,
    variante_data: VarianteUpdate,
    session: Session = Depends(get_session)
):
    variante = session.get(Variante, variante_id)
    if not variante or variante.producto_id != producto_id:
        raise HTTPException(status_code=404, detail="Variante no encontrada para este producto")

    variante.talla = variante_data.talla
    variante.color = variante_data.color
    variante.precio = variante_data.precio
    variante.stock = variante_data.stock

    session.add(variante)
    session.commit()
    session.refresh(variante)
    return variante

# --- Actualización parcial de una variante ---
@router.patch("/{producto_id}/variantes/{variante_id}", response_model=VarianteRead, responses={404: {"description": "Variante Not Found"}})
def actualizar_variante_parcial(
    producto_id: int,
    variante_id: int,
    variante_data: VariantePatch,
    session: Session = Depends(get_session)
):
    variante = session.get(Variante, variante_id)
    if not variante or variante.producto_id != producto_id:
        raise HTTPException(status_code=404, detail="Variante no encontrada para este producto")

    datos = variante_data.model_dump(exclude_unset=True)
    for campo, valor in datos.items():
        setattr(variante, campo, valor)

    session.add(variante)
    session.commit()
    session.refresh(variante)
    return variante

# --- Eliminar una variante de un producto ---
@router.delete("/{producto_id}/variantes/{variante_id}", status_code=204)
def eliminar_variante(
    producto_id: int,
    variante_id: int,
    session: Session = Depends(get_session)
):
    variante = session.get(Variante, variante_id)
    if not variante or variante.producto_id != producto_id:
        raise HTTPException(status_code=404, detail="Variante no encontrada")
    session.delete(variante)
    session.commit()
    return None

@router.post("/upload-imagen")
async def subir_imagen(file: UploadFile = File(...)):
    # Leer variables
    endpoint = os.getenv("S3_ENDPOINT_URL")
    access_key = os.getenv("S3_ACCESS_KEY_ID")
    secret_key = os.getenv("S3_SECRET_ACCESS_KEY")
    bucket_name = os.getenv("S3_BUCKET_NAME")
    region = os.getenv("S3_REGION", "auto")

    # Validar que existan
    if not all([endpoint, access_key, secret_key, bucket_name]):
        raise HTTPException(status_code=500, detail="Faltan credenciales del S3 en el servidor")

    # Crear el cliente AQUÍ adentro
    try:
        s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(s3={'addressing_style': 'path'})
        )
    except Exception as e:
        print(f"Error creando cliente S3: {e}")
        raise HTTPException(status_code=500, detail="Error de configuración de S3")

    # Generar nombre único
    extension = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    nombre_archivo = f"productos/{uuid.uuid4()}.{extension}"
    
    try:
        s3_client.upload_fileobj(
            file.file,
            bucket_name,
            nombre_archivo,
            ExtraArgs={"ContentType": file.content_type}
        )
        
        url_publica = f"{endpoint}/{bucket_name}/{nombre_archivo}"
        return {"imagen_url": url_publica}
        
    except ClientError as e:
        print(f"Error subiendo a S3: {e}")
        raise HTTPException(status_code=500, detail="Error al subir la imagen al almacenamiento" + str(e))
