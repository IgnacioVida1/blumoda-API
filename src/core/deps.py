from sqlalchemy import select as sa_select
from sqlmodel import Session
from src.models.models import Variante

def obtener_variante_para_compra(session: Session, variante_id: int):
    if session.bind.dialect.name == "postgresql":
        return session.get(Variante, variante_id, with_for_update=True)
    return session.get(Variante, variante_id)
