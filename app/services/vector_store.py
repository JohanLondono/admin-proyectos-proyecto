"""
Módulo 4 — Vector Store (ChromaDB)
Almacena, indexa y recupera chunks de documentos con sus embeddings.

Operaciones:  add_chunks  |  search (ANN)  |  get_all  |  get_documents  |  delete
"""

import logging
from datetime import datetime

import chromadb
from config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    """Almacenamiento vectorial basado en ChromaDB (persistente)."""

    def __init__(
        self,
        persist_dir: str | None = None,
        collection_name: str | None = None,
    ):
        self.persist_dir = persist_dir or settings.CHROMA_PERSIST_DIR
        self.collection_name = collection_name or settings.CHROMA_COLLECTION

        self._client = chromadb.PersistentClient(path=self.persist_dir)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"VectorStore listo — colección '{self.collection_name}' "
            f"con {self._collection.count()} items"
        )

    # ── Escritura ───────────────────────────────────────

    def add_chunks(
        self, chunks: list[dict], embeddings: list[list[float]]
    ) -> int:
        """Almacena chunks con sus embeddings. Retorna cantidad almacenada."""
        if not chunks:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []
        timestamp = datetime.now().isoformat()

        for chunk in chunks:
            meta = chunk["metadata"]
            doc_id = f"{meta.get('filename', 'doc')}_{meta.get('chunk_index', 0)}"

            ids.append(doc_id)
            documents.append(chunk["text"])

            # ChromaDB requiere metadata plana (str, int, float, bool)
            flat_meta = {
                "source": str(meta.get("filename", "unknown")),
                "chunk_index": int(meta.get("chunk_index", 0)),
                "total_chunks": int(meta.get("total_chunks", 0)),
                "format": str(meta.get("format", "unknown")),
                "char_count": int(meta.get("char_count", len(chunk["text"]))),
                "ingested_at": timestamp,
            }
            if meta.get("pages") is not None:
                flat_meta["pages"] = int(meta["pages"])

            metadatas.append(flat_meta)

        # upsert para evitar duplicados al re-indexar
        self._collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        logger.info(
            f"Almacenados {len(chunks)} chunks — "
            f"total en colección: {self._collection.count()}"
        )
        return len(chunks)

    # ── Búsqueda ────────────────────────────────────────

    def search(
        self, query_embedding: list[float], top_k: int = 20
    ) -> list[dict]:
        """Búsqueda semántica por similitud coseno. Retorna top_k chunks."""
        total = self._collection.count()
        if total == 0:
            return []

        effective_k = min(top_k, total)

        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=effective_k,
            include=["documents", "metadatas", "distances"],
        )

        chunks: list[dict] = []
        for i in range(len(results["ids"][0])):
            chunks.append(
                {
                    "id": results["ids"][0][i],
                    "text": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "score": round(1.0 - results["distances"][0][i], 4),
                }
            )
        return chunks

    # ── Lectura completa ────────────────────────────────

    def get_all_chunks(self) -> list[dict]:
        """Retorna todos los chunks almacenados (para reconstruir BM25)."""
        if self._collection.count() == 0:
            return []

        results = self._collection.get(include=["documents", "metadatas"])
        return [
            {
                "id": results["ids"][i],
                "text": results["documents"][i],
                "metadata": results["metadatas"][i],
            }
            for i in range(len(results["ids"]))
        ]

    def get_documents(self) -> list[dict]:
        """Retorna lista de documentos únicos con su info."""
        all_chunks = self.get_all_chunks()
        docs: dict[str, dict] = {}

        for chunk in all_chunks:
            source = chunk["metadata"].get("source", "unknown")
            if source not in docs:
                docs[source] = {
                    "doc_id": source,
                    "filename": source,
                    "format": chunk["metadata"].get("format", "unknown"),
                    "chunks_count": 0,
                    "ingested_at": chunk["metadata"].get("ingested_at", ""),
                }
            docs[source]["chunks_count"] += 1

        return list(docs.values())

    # ── Eliminación ─────────────────────────────────────

    def delete_document(self, filename: str) -> int:
        """Elimina todos los chunks de un documento. Retorna cantidad eliminada."""
        all_chunks = self.get_all_chunks()
        ids_to_delete = [
            c["id"]
            for c in all_chunks
            if c["metadata"].get("source") == filename
        ]

        if ids_to_delete:
            self._collection.delete(ids=ids_to_delete)
            logger.info(f"Eliminados {len(ids_to_delete)} chunks de '{filename}'")

        return len(ids_to_delete)

    # ── Utilidades ──────────────────────────────────────

    @property
    def count(self) -> int:
        """Total de chunks almacenados."""
        return self._collection.count()
