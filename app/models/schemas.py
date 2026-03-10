"""
DocuVerse — Modelos de Datos (Pydantic Schemas)
Define la estructura de requests/responses de toda la API.
"""

from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
#  Modelos de Búsqueda
# ──────────────────────────────────────────────

class ChunkMetadata(BaseModel):
    source: str
    chunk_index: int = 0
    page: int | None = None
    section: str | None = None
    doc_type: str | None = None
    total_chunks: int | None = None


class ChunkResult(BaseModel):
    text: str
    metadata: ChunkMetadata
    score: float = 0.0
    search_type: str = ""


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=50)


class SearchResponse(BaseModel):
    query: str
    results: list[ChunkResult]
    total: int
    search_time_ms: float


# ──────────────────────────────────────────────
#  Modelos de Chat / RAG
# ──────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    history: list[dict] = Field(
        default_factory=list,
        description="Historial de mensajes previos [{role, content}]",
    )


class Source(BaseModel):
    document: str
    section: str | None = None
    page: int | None = None
    text_preview: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    question: str
    chunks_used: int
    model: str


# ──────────────────────────────────────────────
#  Modelos de Documentos
# ──────────────────────────────────────────────

class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    format: str
    chunks_count: int
    ingested_at: str


class DocumentUploadResponse(BaseModel):
    filename: str
    chunks_created: int
    status: str
    message: str


# ──────────────────────────────────────────────
#  Modelos de Sistema
# ──────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    documents_count: int
    chunks_count: int
    embedding_model: str
    llm_model: str
