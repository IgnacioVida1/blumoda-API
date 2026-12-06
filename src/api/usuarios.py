from src.core.security import get_current_admin, get_current_user
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from src.schemas.usuarios import UsuarioRead, UsuarioMe
from src.schemas.producto import PaginatedResponse
from src.database.database import get_session
from src.models.models import Usuario
from sqlmodel import Session, select
from sqlalchemy import func
from pydantic import BaseModel, Field, EmailStr

router = APIRouter(prefix="/usuarios", tags=["Usuarios"], dependencies=[Depends(get_current_admin)])

class UsuarioActivoUpdate(BaseModel):
    activo: bool

# --- Listar todos los usuarios ---
@router.get("/", response_model=PaginatedResponse[UsuarioRead])
def listar_usuarios(
    session: Session = Depends(get_session),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Buscar usuarios por nombre o correo"),
    admin: Annotated[Usuario, Depends(get_current_admin)] = None
):
    query = select(Usuario)

    if search:
        query = query.where(
            (Usuario.username.ilike(f"%{search}%")) |
            (Usuario.email.ilike(f"%{search}%"))
        )
    query = query.order_by(Usuario.username)

    count_query = select(func.count()).select_from(query.subquery())
    total = session.exec(count_query).one()
    items = session.exec(query.offset(offset).limit(limit)).all()

    return PaginatedResponse[UsuarioRead](
        total=total,
        offset=offset,
        limit=limit,
        items=items
    )
    

# --- Obtener un usuario por ID ---
@router.get("/{usuario_id}", response_model=UsuarioRead)
def obtener_usuario(
    usuario_id: int,
    session: Session = Depends(get_session),
    admin: Annotated[Usuario, Depends(get_current_admin)] = None
):
    usuario = session.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario

@router.patch("/{usuario_id}/activo", response_model=UsuarioRead)
def cambiar_estado_usuario(
    usuario_id: int,
    data: UsuarioActivoUpdate,
    session: Session = Depends(get_session)
):
    usuario = session.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    
    usuario.activo = data.activo
    session.add(usuario)
    session.commit()
    session.refresh(usuario)
    return usuario

router_publico = APIRouter(prefix="/me/usuarios", tags=["Usuarios (publico)"])
# Esquema para actualizar el perfil
class UsuarioUpdateMe(BaseModel):
    email: Optional[EmailStr] = None
    telefono: Optional[str] = Field(default=None, max_length=20)
    password: Optional[str] = Field(default=None, min_length=8)


@router_publico.patch("/me", response_model=UsuarioMe)
def actualizar_mi_perfil(
    data: UsuarioUpdateMe,
    usuario: Usuario = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Actualizar email si se envía
    if data.email is not None:
        # Verificar que el email no esté en uso por otro usuario
        existente = session.exec(
            select(Usuario).where(
                Usuario.email == data.email,
                Usuario.id != usuario.id
            )
        ).first()
        if existente:
            raise HTTPException(status_code=400, detail="El email ya está en uso")
        usuario.email = data.email

    # Actualizar teléfono si se envía
    if data.telefono is not None:
        usuario.telefono = data.telefono

    # Actualizar contraseña si se envía
    if data.password is not None:
        usuario.hashed_password = get_password_hash(data.password)

    session.add(usuario)
    session.commit()
    session.refresh(usuario)
    return usuario
