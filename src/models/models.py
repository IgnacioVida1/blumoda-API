from typing import Optional, List
from sqlmodel import Field, Relationship, SQLModel
from datetime import datetime, timezone
from src.models.categoria import Categoria

# --- Modelo de Usuario ---
class Usuario(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    email: Optional[str] = Field(default=None, unique=True, index=True)
    telefono: Optional[str] = Field(default=None, max_length=20)
    hashed_password: str
    is_admin: bool = Field(default=True)
    activo: bool = Field(default=True)
    pedidos: List["Pedido"] = Relationship(back_populates="usuario")

# --- Modelo de Producto ---
class Producto(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    nombre: str = Field(index=True)
    descripcion: Optional[str] = None
    precio: float = Field(gt=0)
    activo: bool = Field(default=True)

    categoria_id: Optional[int] = Field(default=None, foreign_key="categoria.id")
    categoria: Optional["Categoria"] = Relationship(back_populates="productos")

    variantes: List["Variante"] = Relationship(back_populates="producto")

# --- Modelo de Variante (SKU) ---
class Variante(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    talla: str
    color: str
    stock: int = Field(default=0)
    image_url: Optional[str] = Field(default=None)

    producto_id: Optional[int] = Field(default=None, foreign_key="producto.id")
    producto: Optional[Producto] = Relationship(back_populates="variantes")

# --- Modelo de Pedido ---
class Pedido(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    usuario_id: int = Field(foreign_key="usuario.id", index=True)
    fecha_creacion: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    estado: str = Field(default="pendiente", index=True)  # pendiente, pagado, entregado, cancelado
    total: float = Field(default=0.0)

    # Relaciones
    usuario: Optional["Usuario"] = Relationship(back_populates="pedidos")
    detalles: List["DetallePedido"] = Relationship(back_populates="pedido", cascade_delete=True)

class DetallePedido(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    pedido_id: int = Field(foreign_key="pedido.id", index=True)
    variante_id: int = Field(foreign_key="variante.id", index=True)
    cantidad: int = Field(gt=0)
    precio_unitario: float
    subtotal: float

    pedido: Optional[Pedido] = Relationship(back_populates="detalles")
    variante: Optional["Variante"] = Relationship()
