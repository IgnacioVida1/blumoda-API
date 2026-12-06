from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from src.core.security import verify_password, create_access_token, get_password_hash, get_current_user
from src.database.database import get_session
from src.models.models import Usuario
from src.schemas.usuarios import UsuarioRead, UsuarioRegister, UsuarioMe
from sqlmodel import Session, select

router = APIRouter(prefix="/auth", tags=["Autenticación"])


# --- Registro público ---
@router.post("/register", response_model=UsuarioRead, status_code=201)
def registrar_usuario(data: UsuarioRegister, session: Session = Depends(get_session)):
    existente = session.exec(
        select(Usuario).where(Usuario.username == data.username)
    ).first()
    if existente:
        raise HTTPException(status_code=400, detail="El nombre de usuario ya está en uso")

    if data.email:
        email_existente = session.exec(
            select(Usuario).where(Usuario.email == data.email)
        ).first()
        if email_existente:
            raise HTTPException(status_code=400, detail="El email ya está registrado")

    usuario = Usuario(
        username=data.username,
        email=data.email,
        telefono=data.telefono,
        hashed_password=get_password_hash(data.password),
        is_admin=False,
        activo=True
    )
    session.add(usuario)
    session.commit()
    session.refresh(usuario)
    return usuario

# --- Login ---
@router.post("/login")
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Session = Depends(get_session)
    ):
    usuario = session.exec(select(Usuario).where(Usuario.username == form_data.username)).first()

    if not usuario or not verify_password(form_data.password, usuario.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Usuario o contraseña incorrectos",
        )

    if not usuario.activo:
        raise HTTPException(
            status_code=400,
            detail="Usuario inactivo",
        )

    access_token = create_access_token(data={"sub": usuario.username})

    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UsuarioMe)
def obtener_perfil(usuario: Usuario = Depends(get_current_user)):
    return usuario