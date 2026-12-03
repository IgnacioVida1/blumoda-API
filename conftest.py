import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, SQLModel
from sqlmodel.pool import StaticPool
from main import app
from src.database.database import get_session
from src.models.models import *
from src.models.categoria import Categoria
from src.core.security import get_password_hash


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session
    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="admin_token")
def admin_token_fixture(client, session):
    """Crea un admin en BD y devuelve su token."""
    from src.models.models import Usuario
    admin = Usuario(
        username="admin_test",
        email="admin@test.com",
        hashed_password=get_password_hash("admin123"),
        is_admin=True,
        activo=True,
    )
    session.add(admin)
    session.commit()
    resp = client.post("/auth/login", data={"username": "admin_test", "password": "admin123"})
    return resp.json()["access_token"]


@pytest.fixture(name="cliente_token")
def cliente_token_fixture(client, session):
    """Crea un usuario normal en BD y devuelve su token."""
    from src.models.models import Usuario
    user = Usuario(
        username="cliente_test",
        email="cliente@test.com",
        hashed_password=get_password_hash("cliente123"),
        is_admin=False,
        activo=True,
    )
    session.add(user)
    session.commit()
    resp = client.post("/auth/login", data={"username": "cliente_test", "password": "cliente123"})
    return resp.json()["access_token"]


@pytest.fixture(name="categoria")
def categoria_fixture(session):
    from src.models.categoria import Categoria
    cat = Categoria(nombre="Polos", descripcion="Polos de marca")
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return cat


@pytest.fixture(name="producto_con_variantes")
def producto_con_variantes_fixture(session, categoria):
    from src.models.models import Producto, Variante
    producto = Producto(
        nombre="Polo Tommy",
        descripcion="Polo de algodón",
        precio=29.99,
        activo=True,
        categoria_id=categoria.id,
    )
    session.add(producto)
    session.commit()
    session.refresh(producto)

    v1 = Variante(talla="M", color="Negro", stock=10, producto_id=producto.id)
    v2 = Variante(talla="L", color="Marrón", stock=5, producto_id=producto.id)
    session.add(v1)
    session.add(v2)
    session.commit()
    session.refresh(v1)
    session.refresh(v2)
    session.refresh(producto)

    producto.variantes = [v1, v2]
    return producto