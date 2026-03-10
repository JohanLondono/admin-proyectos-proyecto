"""
Módulo 8 — Servicio de Búsqueda Híbrida
Combina búsqueda semántica (vectorial) y léxica (BM25) con fusión RRF.

Pipeline:
  query → [embed → vector search] + [bm25 search] → RRF fusion → resultados
"""

import time
import logging

from config import settings
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.bm25_searcher import BM25Searcher

logger = logging.getLogger(__name__)


class SearchService:
    """Búsqueda híbrida: semántica + BM25 → Reciprocal Rank Fusion."""

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: VectorStore,
        bm25_searcher: BM25Searcher,
    ):
        self.embedding = embedding_service
        self.vector_store = vector_store
        self.bm25 = bm25_searcher

    def hybrid_search(
        self,
        query: str,
        top_k: int | None = None,
        top_k_retrieval: int | None = None,
    ) -> dict:
        """
        Ejecuta búsqueda híbrida completa.

        Returns:
            {"results": list[dict], "search_time_ms": float}
        """
        top_k = top_k or settings.TOP_K_FINAL
        top_k_retrieval = top_k_retrieval or settings.TOP_K_RETRIEVAL

        start = time.time()

        # 1. Búsqueda semántica
        query_embedding = self.embedding.embed_query(query)
        semantic_results = self.vector_store.search(
            query_embedding, top_k=top_k_retrieval
        )

        # 2. Búsqueda BM25
        bm25_results = self.bm25.search(query, top_k=top_k_retrieval)

        # 3. Fusión RRF
        fused = self._rrf_fusion(
            semantic_results, bm25_results, k=settings.RRF_K
        )

        # 4. Tomar top-K finales
        final = fused[:top_k]

        elapsed_ms = (time.time() - start) * 1000

        logger.info(
            f"Búsqueda: '{query[:50]}' → "
            f"semántica={len(semantic_results)}, bm25={len(bm25_results)}, "
            f"fusionados={len(fused)}, final={len(final)} "
            f"({elapsed_ms:.0f}ms)"
        )

        return {"results": final, "search_time_ms": round(elapsed_ms, 1)}

    # ── RRF Fusion ──────────────────────────────────────

    def _rrf_fusion(
        self,
        semantic_results: list[dict],
        bm25_results: list[dict],
        k: int = 60,
    ) -> list[dict]:
        """
        Reciprocal Rank Fusion: combina dos listas rankeadas.

        RRF(d) = Σ  1 / (k + rank_i(d))

        No requiere normalización de scores entre los dos métodos.
        """
        scores: dict[str, float] = {}
        docs: dict[str, dict] = {}

        # Puntajes de resultados semánticos
        for rank, result in enumerate(semantic_results):
            doc_id = result["id"]
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
            if doc_id not in docs:
                docs[doc_id] = dict(result)
                docs[doc_id]["search_type"] = "semantic"

        # Puntajes de resultados BM25
        for rank, result in enumerate(bm25_results):
            doc_id = result["id"]
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
            if doc_id not in docs:
                docs[doc_id] = dict(result)
                docs[doc_id]["search_type"] = "bm25"
            else:
                # Aparece en ambos → es resultado híbrido
                docs[doc_id]["search_type"] = "hybrid"

        # Ordenar por score RRF descendente
        sorted_ids = sorted(scores, key=lambda x: scores[x], reverse=True)

        results: list[dict] = []
        for doc_id in sorted_ids:
            doc = docs[doc_id]
            doc["score"] = round(scores[doc_id], 6)
            results.append(doc)

        return results
