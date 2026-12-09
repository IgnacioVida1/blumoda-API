from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from src.database.database import create_db_and_tables
from src.models.models import Producto, Variante, Usuario, Pedido, DetallePedido
from src.models.categoria import Categoria
from src.api.productos import router as productos_router, router_publico as productos_router_publico
from src.api.categorias import router as categorias_router, router_publico as categorias_router_publico
from src.api.pedidos import router as pedidos_router, router_publico as pedidos_router_publico
from src.api.usuarios import router as usuarios_router, router_publico as usuarios_router_publico
from src.api.auth import router as auth_router

from fastapi.staticfiles import StaticFiles
import os

from sqlalchemy import text
from src.database.database import engine

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(lifespan=lifespan, title="API Tienda de Ropa")

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/uploads"):
        response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
    else:
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(productos_router)
app.include_router(productos_router_publico)
app.include_router(categorias_router)
app.include_router(categorias_router_publico)
app.include_router(auth_router)
app.include_router(usuarios_router)
app.include_router(usuarios_router_publico)
app.include_router(pedidos_router)
app.include_router(pedidos_router_publico)

@app.get("/")
async def root():
    return {"message": "API de mi tienda de ropa funcionando"}

@app.get("/health", tags=["Health"])
def health_check():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception as e:
        return {"status": "error", "database": str(e)}
