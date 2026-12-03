import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from sqlmodel import Session, select
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import BaseModel
from src.models.models import Usuario
from src.database.database import get_session

# --- Configuración ---
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY no está definida en el .env")

ALGORITHM = os.getenv("ENCRIPT_ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# --- Hashing de contraseñas ---
password_hash = PasswordHash.recommended()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return password_hash.hash(password)

# --- Esquema OAuth2 (esto es lo que hace aparecer el botón Authorize en /docs) ---
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# --- Creación de tokens ---
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# --- Dependencia para obtener el usuario actual desde el token ---
def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Session = Depends(get_session)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales inválidas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
    except InvalidTokenError:
        raise credentials_exception

    usuario = session.exec(select(Usuario).where(Usuario.username == username)).first()
    if usuario is None or not usuario.activo:
        raise credentials_exception
    return usuario

# Y get_current_admin puede reutilizar get_current_user:
def get_current_admin(usuario: Usuario = Depends(get_current_user)):
    if not usuario.is_admin:
        raise HTTPException(status_code=403, detail="Se requieren permisos de administrador")
    return usuario