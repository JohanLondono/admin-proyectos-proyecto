"""
Módulo 8 — Búsqueda Léxica con BM25
Proporciona búsqueda basada en keywords usando BM25Okapi.

El índice se mantiene en memoria y se reconstruye al agregar documentos
o al reiniciar la aplicación (desde los datos de ChromaDB).

Flujo:  chunks → tokenize → build index  |  query → tokenize → score → rank
"""

import re
import logging

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


class BM25Searcher:
    """Búsqueda léxica BM25 sobre fragmentos de documentos."""

    def __init__(self):
        self._index: BM25Okapi | None = None
        self._chunks: list[dict] = []

    @property
    def is_indexed(self) -> bool:
        return self._index is not None and len(self._chunks) > 0

    # ── Indexación ──────────────────────────────────────

    def index(self, chunks: list[dict]) -> None:
        """Construye el índice BM25 desde cero con los chunks dados."""
        if not chunks:
            self._index = None
            self._chunks = []
            return

        self._chunks = list(chunks)
        tokenized = [self._tokenize(c["text"]) for c in self._chunks]
        self._index = BM25Okapi(tokenized)
        logger.info(f"Índice BM25 construido con {len(self._chunks)} chunks")

    def add_chunks(self, new_chunks: list[dict]) -> None:
        """Agrega chunks y reconstruye el índice (BM25 no soporta inserción incremental)."""
        self._chunks.extend(new_chunks)
        tokenized = [self._tokenize(c["text"]) for c in self._chunks]
        self._index = BM25Okapi(tokenized)
        logger.info(f"Índice BM25 reconstruido — {len(self._chunks)} chunks totales")

    # ── Búsqueda ────────────────────────────────────────

    def search(self, query: str, top_k: int = 20) -> list[dict]:
        """Busca chunks relevantes por BM25. Retorna top_k resultados."""
        if not self.is_indexed:
            return []

        tokens = self._tokenize(query)
        if not tokens:
            return []

        scores = self._index.get_scores(tokens)

        # Ordenar por score descendente
        ranked = sorted(
            range(len(scores)), key=lambda i: scores[i], reverse=True
        )[:top_k]

        results: list[dict] = []
        for idx in ranked:
            if scores[idx] > 0:
                results.append(
                    {
                        "id": self._chunks[idx].get("id", f"chunk_{idx}"),
                        "text": self._chunks[idx]["text"],
                        "metadata": self._chunks[idx].get("metadata", {}),
                        "score": float(scores[idx]),
                    }
                )
        return results

    # ── Tokenización ────────────────────────────────────

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Tokenización simple: lowercase + split en alfanuméricos + filtro."""
        tokens = re.findall(r"\b\w+\b", text.lower())
        # Filtrar tokens muy cortos (artículos, preposiciones)
        return [t for t in tokens if len(t) > 2]
