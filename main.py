"""
DocuVerse — Punto de Entrada
Aplicación FastAPI que inicializa todos los servicios y expone la API REST.

Ejecución:
    uvicorn main:app --reload
    # o simplemente:
    python main.py
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from app.services.document_processor import DocumentProcessor
from app.services.text_cleaner import TextCleaner
from app.services.chunker import DocumentChunker
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.bm25_searcher import BM25Searcher
from app.services.search_service import SearchService
from app.services.rag_service import RAGService
from app.services.ingestion_pipeline import IngestionPipeline
from app.api.routes import router, init_routes

# ── Logging ─────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("docuverse")


# ── Lifespan (startup/shutdown) ─────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa servicios al arrancar y limpia al apagar."""
    logger.info("╔══════════════════════════════════════╗")
    logger.info("║       DocuVerse — Iniciando…         ║")
    logger.info("╚══════════════════════════════════════╝")

    # 1. Servicios base (sin dependencias entre sí)
    processor = DocumentProcessor()
    cleaner = TextCleaner()
    chunker = DocumentChunker()
    embedding_service = EmbeddingService()
    vector_store = VectorStore()
    bm25_searcher = BM25Searcher()

    # 2. Reconstruir índice BM25 desde ChromaDB existente
    existing = vector_store.get_all_chunks()
    if existing:
        bm25_searcher.index(existing)
        logger.info(f"Índice BM25 reconstruido con {len(existing)} chunks")

    # 3. Servicios compuestos
    search_service = SearchService(embedding_service, vector_store, bm25_searcher)
    rag_service = RAGService(search_service)
    ingestion_pipeline = IngestionPipeline(
        processor, cleaner, chunker,
        embedding_service, vector_store, bm25_searcher,
    )

    # 4. Conectar servicios a las rutas
    init_routes(ingestion_pipeline, search_service, rag_service, vector_store)

    logger.info("╔══════════════════════════════════════╗")
    logger.info("║       DocuVerse — ¡Listo!            ║")
    logger.info("╚══════════════════════════════════════╝")
    logger.info(f"  Embedding : {settings.EMBEDDING_MODEL}")
    logger.info(f"  LLM       : {settings.LLM_MODEL}")
    logger.info(f"  Documentos: {len(vector_store.get_documents())}")
    logger.info(f"  Chunks    : {vector_store.count}")
    logger.info(f"  API docs  : http://localhost:{settings.API_PORT}/docs")

    yield  # ← La app se ejecuta mientras este generator esté abierto

    logger.info("DocuVerse — Apagando…")


# ── Aplicación FastAPI ──────────────────────────────────────────

app = FastAPI(
    title="DocuVerse API",
    description=(
        "Buscador Semántico de Documentación Institucional Universitaria "
        "con RAG (Retrieval Augmented Generation)"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS (permite que el frontend Streamlit se comunique con la API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrar rutas
app.include_router(router)


@app.get("/")
async def root():
    """Ruta raíz — información básica de la API."""
    return {
        "name": "DocuVerse API",
        "version": "0.1.0",
        "docs": f"http://localhost:{settings.API_PORT}/docs",
    }


# ── Ejecución directa ──────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=True,
    )
