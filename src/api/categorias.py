from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlmodel import Session, select
from sqlalchemy import func
from src.database.database import get_session
from src.models.categoria import Categoria
from src.schemas.producto import CategoriaCreate, CategoriaRead, CategoriaBase, PaginatedResponse
from src.core.security import get_current_admin

errores = ["Categoría no encontrada"]

router_publico = APIRouter(prefix="/categorias", tags=["Categorías (Publico)"])

# --- Conseguir todas las categorias ---
@router_publico.get("/", response_model=PaginatedResponse[CategoriaRead])
def listar_categorias(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
    ):

    query = select(Categoria).order_by(Categoria.nombre)
    
    count_query = select(func.count()).select_from(query.subquery())

    total = session.exec(count_query).one()

    items = session.exec(query.offset(offset).limit(limit)).all()

    return PaginatedResponse[CategoriaRead](total=total, offset=offset, limit=limit, items=items)
    

# --- Conseguir una categoria por id ---
@router_publico.get("/{categoria_id}", response_model=CategoriaRead, responses={404: {"description": "Categoría no encontrada"}})
def obtener_categoria(categoria_id: int, session: Session = Depends(get_session)):
    categoria = session.get(Categoria, categoria_id)
    if not categoria:
        raise HTTPException(status_code=404, detail=errores[0])
    return categoria


router = APIRouter(prefix="/admin/categorias", tags=["Categorías"], dependencies=[Depends(get_current_admin)])

# --- Crear categoria nueva ---
@router.post("/", response_model=CategoriaRead, status_code=201, responses={400: {"description": "La categoría ya existe"}})
def crear_categoria(data: CategoriaCreate, session: Session = Depends(get_session)):
    existente = session.exec(select(Categoria).where(Categoria.nombre == data.nombre)).first()
    if existente:
        raise HTTPException(status_code=400, detail="La categoría ya existe")
    categoria = Categoria(**data.model_dump())
    session.add(categoria)
    session.commit()
    session.refresh(categoria)
    return categoria

# --- Borrar categoria existente ---
@router.delete("/{categoria_id}", status_code=204, responses={404: {"description": "Categoría no encontrada"}, 400: {"description": "No se puede eliminar: tiene productos asociados"}})
def eliminar_categoria(categoria_id: int, session: Session = Depends(get_session)):
    categoria = session.get(Categoria, categoria_id)
    if not categoria:
        raise HTTPException(status_code=404, detail=errores[0])
    if categoria.productos:
        raise HTTPException(status_code=400, detail="No se puede eliminar: tiene productos asociados")
    session.delete(categoria)
    session.commit()
    return None

@router.patch("/{categoria_id}", response_model=CategoriaRead)
def actualizar_categoria_parcial(
    categoria_id: int,
    data: CategoriaBase,
    session: Session = Depends(get_session)
):
    categoria = session.get(Categoria, categoria_id)
    if not categoria:
        raise HTTPException(status_code=404, detail=errores[0])
    
    datos = data.model_dump(exclude_unset=True)
    for campo, valor in datos.items():
        setattr(categoria, campo, valor)
    
    session.add(categoria)
    session.commit()
    session.refresh(categoria)
    return categoria