from pydantic import BaseModel, EmailStr, Field
from typing import Optional

# --- Esquema para registro público ---
class UsuarioRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr  # Requiere email-validator
    password: str = Field(..., min_length=8)  # Mínimo 8 caracteres
    telefono: Optional[str] = Field(default=None, max_length=20)

# --- Esquema para respuestas ---
class UsuarioRead(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    telefono: Optional[str] = None
    is_admin: bool
    activo: bool

    class Config:
        from_attributes = True

class UsuarioMe(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    telefono: Optional[str] = None
    is_admin: bool

    class Config:
        from_attributes = True