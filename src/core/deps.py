from sqlalchemy import select as sa_select
from sqlmodel import Session
from src.models.models import Variante

def obtener_variante_para_compra(session: Session, variante_id: int):
    """En producción bloquea la fila; en tests (SQLite) solo la obtiene."""
    if session.bind.dialect.name == "postgresql":
        stmt = sa_select(Variante).where(Variante.id == variante_id).with_for_update()
        result = session.exec(stmt)
        variante = result.scalars().first() if hasattr(result, 'scalars') else result.first()
        return variante
    return session.get(Variante, variante_id)
