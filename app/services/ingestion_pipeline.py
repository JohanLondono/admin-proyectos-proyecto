"""
Pipeline de Ingestión de Documentos
Orquesta el flujo completo: extraer → limpiar → fragmentar → embebir → almacenar.

Este es el coordinador central que conecta todos los servicios del pipeline
offline (procesamiento que ocurre al cargar un nuevo documento).
"""

import hashlib
import logging
from pathlib import Path

from app.services.document_processor import DocumentProcessor
from app.services.text_cleaner import TextCleaner
from app.services.chunker import DocumentChunker
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.bm25_searcher import BM25Searcher

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Orquesta la ingestión completa de documentos."""

    def __init__(
        self,
        processor: DocumentProcessor,
        cleaner: TextCleaner,
        chunker: DocumentChunker,
        embedding_service: EmbeddingService,
        vector_store: VectorStore,
        bm25_searcher: BM25Searcher,
    ):
        self.processor = processor
        self.cleaner = cleaner
        self.chunker = chunker
        self.embedding = embedding_service
        self.vector_store = vector_store
        self.bm25 = bm25_searcher
        # Cache de hashes para evitar re-indexar documentos idénticos
        self._file_hashes: dict[str, str] = {}

    @staticmethod
    def _compute_hash(file_path: Path) -> str:
        """Calcula SHA-256 del archivo para detección de duplicados."""
        sha = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(8192), b""):
                sha.update(block)
        return sha.hexdigest()

    def ingest(self, file_path: Path) -> dict:
        """
        Ingesta un documento a través del pipeline completo.

        Args:
            file_path: ruta al archivo a procesar.

        Returns:
            {"filename", "status", "message", "chunks_created"}
        """
        file_path = Path(file_path)
        fname = file_path.name
        logger.info(f"═══ Ingestión iniciada: {fname} ═══")

        # ── Paso 0: Verificar duplicado por hash ──
        file_hash = self._compute_hash(file_path)
        if fname in self._file_hashes and self._file_hashes[fname] == file_hash:
            msg = f"Documento '{fname}' ya fue indexado (mismo contenido). Se omite."
            logger.info(f"  ⊘ {msg}")
            return {
                "filename": fname,
                "status": "skipped",
                "message": msg,
                "chunks_created": 0,
            }

        # ── Paso 1: Extraer texto ──
        logger.info(f"  [1/5] Extrayendo texto de {fname}...")
        extracted = self.processor.extract(file_path)
        raw_text = extracted["text"]
        metadata = extracted["metadata"]

        if len(raw_text.strip()) < 50:
            msg = "Texto extraído demasiado corto (<50 chars). ¿Está vacío o escaneado?"
            logger.warning(f"  ✗ {msg}")
            return {
                "filename": fname,
                "status": "error",
                "message": msg,
                "chunks_created": 0,
            }

        # ── Paso 2: Limpiar texto ──
        logger.info(f"  [2/5] Limpiando texto ({len(raw_text)} chars)...")
        cleaned = self.cleaner.clean(raw_text)
        logger.info(f"         → {len(cleaned)} chars después de limpieza")

        # ── Paso 3: Fragmentar ──
        logger.info(f"  [3/5] Fragmentando documento...")
        chunks = self.chunker.chunk(cleaned, metadata)

        if not chunks:
            msg = "No se generaron fragmentos del documento."
            logger.warning(f"  ✗ {msg}")
            return {
                "filename": fname,
                "status": "error",
                "message": msg,
                "chunks_created": 0,
            }

        # ── Paso 4: Generar embeddings ──
        texts = [c["text"] for c in chunks]
        logger.info(f"  [4/5] Generando embeddings para {len(texts)} chunks...")
        embeddings = self.embedding.embed_texts(texts)

        # ── Paso 5: Almacenar ──
        logger.info(f"  [5/5] Almacenando en ChromaDB + actualizando BM25...")
        self.vector_store.add_chunks(chunks, embeddings)

        # Actualizar índice BM25 con los nuevos chunks
        bm25_chunks = [
            {
                "id": f"{metadata['filename']}_{c['metadata']['chunk_index']}",
                "text": c["text"],
                "metadata": c["metadata"],
            }
            for c in chunks
        ]
        self.bm25.add_chunks(bm25_chunks)

        msg = f"Documento indexado correctamente: {len(chunks)} fragmentos creados."
        logger.info(f"  ✓ {msg}")
        logger.info(f"═══ Ingestión completada: {fname} ═══")

        # Registrar hash para evitar duplicados futuros
        self._file_hashes[fname] = file_hash

        return {
            "filename": fname,
            "status": "success",
            "message": msg,
            "chunks_created": len(chunks),
        }
