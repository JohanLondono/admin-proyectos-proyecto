"""
DocuVerse API — Rutas
Endpoints REST para gestión de documentos, búsqueda y chat con RAG.

Endpoints:
    POST /api/documents/upload  → Subir e indexar un documento
    GET  /api/documents         → Listar documentos indexados
    DELETE /api/documents/{fn}  → Eliminar un documento
    POST /api/search            → Búsqueda híbrida
    POST /api/chat              → Preguntar al asistente RAG
    GET  /api/health            → Estado del sistema
"""

import shutil
import logging
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from config import settings, UPLOAD_DIR
from app.models.schemas import (
    SearchRequest,
    SearchResponse,
    ChunkResult,
    ChunkMetadata,
    ChatRequest,
    ChatResponse,
    Source,
    DocumentInfo,
    DocumentUploadResponse,
    HealthResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["DocuVerse"])

# ── Inyección de servicios (configurados desde main.py) ────────

_ingestion = None
_search = None
_rag = None
_store = None


def init_routes(ingestion_pipeline, search_service, rag_service, vector_store):
    """Conecta las instancias de servicios creadas en main.py."""
    global _ingestion, _search, _rag, _store
    _ingestion = ingestion_pipeline
    _search = search_service
    _rag = rag_service
    _store = vector_store


# ── Documentos ──────────────────────────────────────────────────


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".html"}
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Sube un archivo, lo procesa y lo indexa en la base vectorial."""
    if not file.filename:
        raise HTTPException(400, "No se proporcionó un nombre de archivo.")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Formato no soportado: {suffix}. "
            f"Permitidos: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # Guardar archivo subido
    safe_name = Path(file.filename).name  # evitar path traversal
    file_path = UPLOAD_DIR / safe_name
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        result = _ingestion.ingest(file_path)
    except Exception as e:
        logger.error(f"Error al ingestar {safe_name}: {e}")
        raise HTTPException(500, f"Error durante la ingestión: {e}")

    if result["status"] == "error":
        raise HTTPException(422, result["message"])

    return DocumentUploadResponse(
        filename=result["filename"],
        chunks_created=result["chunks_created"],
        status=result["status"],
        message=result["message"],
    )  # status puede ser "success" o "skipped"


@router.get("/documents", response_model=list[DocumentInfo])
async def list_documents():
    """Lista todos los documentos indexados."""
    docs = _store.get_documents()
    return [
        DocumentInfo(
            doc_id=d["doc_id"],
            filename=d["filename"],
            format=d["format"],
            chunks_count=d["chunks_count"],
            ingested_at=d["ingested_at"],
        )
        for d in docs
    ]


@router.delete("/documents/{filename}")
async def delete_document(filename: str):
    """Elimina un documento y todos sus fragmentos."""
    deleted = _store.delete_document(filename)
    if deleted == 0:
        raise HTTPException(404, f"Documento '{filename}' no encontrado.")

    # Reconstruir índice BM25 sin el documento eliminado
    all_chunks = _store.get_all_chunks()
    _search.bm25.index(all_chunks)

    return {"message": f"Eliminados {deleted} fragmentos de '{filename}'."}


# ── Búsqueda ────────────────────────────────────────────────────


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    """Búsqueda híbrida (semántica + BM25 con fusión RRF)."""
    result = _search.hybrid_search(
        query=request.query, top_k=request.top_k
    )

    items = [
        ChunkResult(
            text=r["text"],
            metadata=ChunkMetadata(
                source=r["metadata"].get("source", "unknown"),
                chunk_index=r["metadata"].get("chunk_index", 0),
                page=r["metadata"].get("pages"),
                section=r["metadata"].get("section"),
                doc_type=r["metadata"].get("format"),
            ),
            score=r.get("score", 0.0),
            search_type=r.get("search_type", "hybrid"),
        )
        for r in result["results"]
    ]

    return SearchResponse(
        query=request.query,
        results=items,
        total=len(items),
        search_time_ms=result["search_time_ms"],
    )


# ── Chat (RAG) ──────────────────────────────────────────────────


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Responde una pregunta usando el pipeline RAG completo."""
    result = _rag.answer(
        question=request.question,
        top_k=request.top_k,
        history=request.history,
    )

    sources = [
        Source(
            document=s["document"],
            section=s.get("section"),
            page=s.get("page"),
            text_preview=s["text_preview"],
        )
        for s in result["sources"]
    ]

    return ChatResponse(
        answer=result["answer"],
        sources=sources,
        question=result["question"],
        chunks_used=result["chunks_used"],
        model=result["model"],
    )


# ── Salud ────────────────────────────────────────────────────────


@router.get("/health", response_model=HealthResponse)
async def health():
    """Verifica el estado del sistema."""
    return HealthResponse(
        status="healthy",
        documents_count=len(_store.get_documents()),
        chunks_count=_store.count,
        embedding_model=settings.EMBEDDING_MODEL,
        llm_model=settings.LLM_MODEL,
    )
