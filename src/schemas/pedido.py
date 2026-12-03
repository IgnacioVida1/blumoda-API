from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

# --- Para crear un pedido ---
class DetallePedidoCreate(BaseModel):
    variante_id: int
    cantidad: int = Field(..., gt=0)

class PedidoCreate(BaseModel):
    detalles: List[DetallePedidoCreate] = Field(..., min_length=1)

# --- Para leer un pedido ---
class DetallePedidoRead(BaseModel):
    id: int
    variante_id: int
    cantidad: int
    precio_unitario: float
    subtotal: float
    class Config:
        from_attributes = True

class PedidoRead(BaseModel):
    id: int
    usuario_id: int
    fecha_creacion: datetime
    estado: str
    total: float
    detalles: List[DetallePedidoRead] = []
    class Config:
        from_attributes = True

class PedidoEstadoUpdate(BaseModel):
    estado: str = Field(..., description="pendiente, pagado, enviado, entregado, cancelado")