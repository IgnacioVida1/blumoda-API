from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from sqlalchemy import func, select as sa_select
from typing import Optional
from src.database.database import get_session
from src.models.models import Pedido, DetallePedido, Variante, Usuario, Producto
from src.schemas.pedido import PedidoEstadoUpdate, PedidoRead, PedidoCreate
from src.schemas.producto import PaginatedResponse
from src.core.security import get_current_user, get_current_admin
from src.core.deps import obtener_variante_para_compra

errores = ["Pedido no encontrado"]

router = APIRouter(prefix="/admin/pedidos", tags=["Pedidos"], dependencies=[Depends(get_current_admin)])

# --- Total de ventas de pedidos no cancelados ---
@router.get("/total-ventas")
def total_ventas(
    session: Session = Depends(get_session),
    estado: Optional[str] = Query(None, description="Filtrar por estado del pedido")
):
    query = select(func.sum(Pedido.total))
    if estado:
        query = query.where(Pedido.estado == estado)
    else:
        query = query.where(Pedido.estado not in ("cancelado", "pendiente"))
    
    total = session.exec(query).one()
    return {"total": total or 0.0, "estado_filtrado": estado}

# --- Listar todos los pedidos ---
@router.get("/", response_model=PaginatedResponse[PedidoRead])
def listar_todos_pedidos(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    estado: Optional[str] = Query(None)
    ):
    query = select(Pedido)

    if estado:
        query = query.where(Pedido.estado == estado)
    query = query.order_by(Pedido.fecha_creacion.desc())

    count_query = select(func.count()).select_from(query.subquery())

    total = session.exec(count_query).one()
    items = session.exec(query.offset(offset).limit(limit)).all()

    return PaginatedResponse[PedidoRead](
        total=total,
        offset=offset,
        limit=limit,
        items=items
    )
    

# --- Obtener un pedido específico ---
@router.get("/{pedido_id}", response_model=PedidoRead)
def obtener_pedido_admin(
    pedido_id: int,
    session: Session = Depends(get_session)
):
    pedido = session.get(Pedido, pedido_id)
    if not pedido:
        raise HTTPException(status_code=404, detail=errores[0])
    return pedido

# --- Modificar estado de un pedido ---
@router.patch("/{pedido_id}/estado", response_model=PedidoRead)
def cambiar_estado_pedido(
    pedido_id: int,
    data: PedidoEstadoUpdate,
    session: Session = Depends(get_session)
):
    """Cambia el estado de un pedido. Si se cancela, devuelve stock."""
    pedido = session.get(Pedido, pedido_id)
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    estados_validos = {"pendiente", "pagado", "enviado", "entregado", "cancelado"}
    if data.estado not in estados_validos:
        raise HTTPException(status_code=400, detail=f"Estado inválido. Use: {estados_validos}")

    # Si se cancela desde un estado que aún no ha salido, devolver stock
    if data.estado == "cancelado" and pedido.estado not in ("cancelado", "enviado", "entregado"):
        for detalle in pedido.detalles:
            variante = session.get(Variante, detalle.variante_id)
            if variante:
                variante.stock += detalle.cantidad
                session.add(variante)

    pedido.estado = data.estado
    session.add(pedido)
    session.commit()
    session.refresh(pedido)
    return pedido

@router.delete("/{pedido_id}", status_code=204)
def eliminar_pedido_admin(
    pedido_id: int,
    session: Session = Depends(get_session)
):
    pedido = session.get(Pedido, pedido_id)
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    
    if pedido.estado not in ("cancelado", "entregado"):
        raise HTTPException(status_code=400, detail="Solo se pueden eliminar pedidos cancelados o entregados")
    
    session.delete(pedido)
    session.commit()
    return None


router_publico = APIRouter(prefix="/pedidos", tags=["Pedidos (Usuarios)"])

# --- Crear un pedido ---
@router_publico.post("/", response_model=PedidoRead, status_code=201)
def crear_pedido(
    data: PedidoCreate,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(get_current_user)
):
    # 1. Validar variantes y calcular total
    total = 0.0
    detalles_a_crear = []

    for item in data.detalles:
        variante = obtener_variante_para_compra(session, item.variante_id)
        if not variante:
            raise HTTPException(status_code=404, detail=f"Variante {item.variante_id} no encontrada")

        producto = session.get(Producto, variante.producto_id)
        if not producto or not producto.activo:
            raise HTTPException(400, detail=f"El producto de la variante {item.variante_id} no está disponible")

        if variante.stock < item.cantidad:
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente. Disponible: {variante.stock}"
            )
        
        subtotal = producto.precio * item.cantidad
        total += subtotal
        detalles_a_crear.append({
            "variante": variante,
            "cantidad": item.cantidad,
            "precio_unitario": producto.precio,
            "subtotal": subtotal
        })

    # 2. Crear el pedido
    pedido = Pedido(usuario_id=usuario.id, total=total, estado="pendiente")
    session.add(pedido)
    session.commit()
    session.refresh(pedido)

    # 3. Crear los detalles y descontar stock
    for d in detalles_a_crear:
        detalle = DetallePedido(
            pedido_id=pedido.id,
            variante_id=d["variante"].id,
            cantidad=d["cantidad"],
            precio_unitario=d["precio_unitario"],
            subtotal=d["subtotal"]
        )
        session.add(detalle)
        d["variante"].stock -= d["cantidad"]
        session.add(d["variante"])

    session.commit()
    session.refresh(pedido)
    return pedido




# --- Obtener pedidos de usuario ---
@router_publico.get("/mis-pedidos", response_model=PaginatedResponse[PedidoRead])
def mis_pedidos(
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    estado: Optional[str] = Query(None, description="Filtrar por estado del pedido"),
):
    query = select(Pedido).where(Pedido.usuario_id == usuario.id)

    if estado:
        query = query.where(Pedido.estado == estado)

    query = query.order_by(Pedido.fecha_creacion.desc())

    count_query = select(func.count()).select_from(query.subquery())
    total = session.exec(count_query).one()
    items = session.exec(query.offset(offset).limit(limit)).all()

    return PaginatedResponse[PedidoRead](
        total=total,
        offset=offset,
        limit=limit,
        items=items
    )

# --- Obtener un pedido específico de usuario ---
@router_publico.get("/{pedido_id}", response_model=PedidoRead)
def obtener_mi_pedido(
    pedido_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(get_current_user)
):
    """Devuelve un pedido solo si pertenece al usuario autenticado."""
    pedido = session.get(Pedido, pedido_id)
    if not pedido or pedido.usuario_id != usuario.id:
        raise HTTPException(status_code=404, detail=errores[0])
    return pedido

# --- Cancelar un pedido ---
@router_publico.patch("/{pedido_id}/cancelar", response_model=PedidoRead)
def cancelar_mi_pedido(
    pedido_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(get_current_user)
):
    """Cancela un pedido propio si está en estado pendiente o pagado, y devuelve stock."""
    pedido = session.get(Pedido, pedido_id)
    if not pedido or pedido.usuario_id != usuario.id:
        raise HTTPException(status_code=404, detail=errores[0])

    if pedido.estado not in ("pendiente", "pagado"):
        raise HTTPException(
            status_code=400,
            detail=f"No se puede cancelar un pedido en estado '{pedido.estado}'"
        )

    for detalle in pedido.detalles:
        variante = session.get(Variante, detalle.variante_id)
        if variante:
            variante.stock += detalle.cantidad
            session.add(variante)

    pedido.estado = "cancelado"
    session.add(pedido)
    session.commit()
    session.refresh(pedido)
    return pedido
