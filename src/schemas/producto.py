from typing import Optional, List, TypeVar, Generic
from pydantic import BaseModel, Field

class CategoriaBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=50)
    descripcion: Optional[str] = None

class CategoriaCreate(CategoriaBase):
    pass

class CategoriaRead(CategoriaBase):
    id: int
    class Config:
        from_attributes = True

# --- Esquemas para Variante ---
class VarianteBase(BaseModel):
    talla: str
    color: str
    stock: int = Field(default=0, ge=0, description="Stock no puede ser negativo")
    imagen_url: Optional[str] = None

class VarianteCreate(VarianteBase):
    pass

class VarianteRead(VarianteBase):
    id: int
    producto_id: int
    imagen_url: Optional[str] = None
    class Config:
        from_attributes = True

class VarianteUpdate(BaseModel):
    """Para PUT: reemplazo total (excepto producto_id y sku que son únicos)."""
    talla: str
    color: str
    stock: int = Field(..., ge=0)
    imagen_url: Optional[str] = None

class VariantePatch(BaseModel):
    """Para PATCH: actualización parcial."""
    talla: Optional[str] = None
    color: Optional[str] = None
    stock: Optional[int] = Field(default=None, ge=0)
    imagen_url: Optional[str] = None


# --- Esquemas para Producto ---
class ProductoBase(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=100)
    descripcion: Optional[str] = None
    precio: float = Field(..., gt=0)
    activo: bool = True

class ProductoCreate(ProductoBase):
    categoria_id: Optional[int] = None
    variantes: List[VarianteCreate] = []

class ProductoRead(ProductoBase):
    id: int
    categoria: Optional[CategoriaRead] = None
    variantes: List[VarianteRead] = []
    class Config:
        from_attributes = True

# --- Esquemas para actualizar Producto ---
class ProductoUpdate(BaseModel):
    """Para PUT: todos los campos son requeridos (o tienen default)."""
    nombre: str = Field(..., min_length=1, max_length=100)
    descripcion: Optional[str] = None
    precio: float = Field(..., gt=0)
    activo: bool = True
    categoria_id: Optional[int] = None

class ProductoPatch(BaseModel):
    """Para PATCH: todos los campos son opcionales."""
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=100)
    descripcion: Optional[str] = None
    precio: Optional[float] = Field(default=None, gt=0)
    activo: Optional[bool] = None
    categoria_id: Optional[int] = None

T = TypeVar("T")

class PaginatedResponse(BaseModel, Generic[T]):
    total: int
    offset: int
    limit: int
    items: List[T]