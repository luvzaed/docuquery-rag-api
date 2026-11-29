from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import documents, query, rag
from app.core.config import CORS_ORIGINS, validate_config
from app.core.database import Base, engine
from app.core.errors import ModelProtocolError, ModelTimeoutError, ModelUnavailableError


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
    try:
        try:
            async with engine.begin() as conn:
                available = await conn.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"))
                if not available:
                    raise RuntimeError("Enable pgvector in this database: CREATE EXTENSION IF NOT EXISTS vector;")
                await conn.run_sync(Base.metadata.create_all)
        except (SQLAlchemyError, OSError):
            raise RuntimeError("Database startup failed. Check PostgreSQL, DATABASE_URL, and pgvector. No connection details were logged.") from None
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="DocuQuery RAG API", lifespan=lifespan)
WEB_DIR = Path(__file__).resolve().parent / "app" / "web"
app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="chat-assets")
if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )


@app.exception_handler(ModelUnavailableError)
async def model_error_handler(request: Request, exc: ModelUnavailableError):
    status = 503
    if isinstance(exc, ModelTimeoutError):
        status = 504
    elif isinstance(exc, ModelProtocolError):
        status = 502
    return JSONResponse(status_code=status, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, exc: SQLAlchemyError):
    return JSONResponse(status_code=503, content={"detail": "Database operation failed. Check the local database and try again."})


@app.get("/", include_in_schema=False)
async def chat_page():
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/health", tags=["Health"])
async def health():
    """Liveness only; startup checks the database, models load on first use."""
    return {"status": "ok"}


app.include_router(documents.router)
app.include_router(query.router)
app.include_router(rag.router)
