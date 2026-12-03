from dotenv import load_dotenv
load_dotenv()

from sqlmodel import Session, select
from src.database.database import engine
from src.models.models import Usuario, Producto, Variante
from src.models.categoria import Categoria
from src.core.security import get_password_hash

def crear_admin():
    with Session(engine) as session:
        existente = session.exec(select(Usuario).where(Usuario.username == "admin")).first()
        if existente:
            print("El admin ya existe.")
            return
        
        admin = Usuario(
            username="admin",
            email="admin@mitienda.com",
            hashed_password=get_password_hash("admin123"),
            is_admin=True
        )
        session.add(admin)
        session.commit()
        print("Admin creado exitosamente.")

if __name__ == "__main__":
    crear_admin()