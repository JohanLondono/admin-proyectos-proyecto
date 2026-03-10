"""
Módulo 5 — Pipeline RAG (Retrieval Augmented Generation)
Orquesta búsqueda + construcción de prompt + generación con LLM.

Pipeline:
  pregunta → hybrid search → build context → system prompt + context + question → LLM → respuesta con fuentes
"""

import logging

from openai import OpenAI
from config import settings
from app.services.search_service import SearchService

logger = logging.getLogger(__name__)

# ── System Prompt ──────────────────────────────────────

SYSTEM_PROMPT = """Eres DocuVerse, un asistente especializado en documentación institucional \
universitaria. Tu rol es responder preguntas basándote EXCLUSIVAMENTE en los fragmentos \
de documentos proporcionados como contexto.

REGLAS:
1. Responde SOLO con información presente en los fragmentos de contexto.
2. CITA la fuente de cada afirmación: [Fuente: nombre_del_documento].
3. Si la información NO está en los fragmentos, responde: \
"No encontré información sobre este tema en los documentos disponibles."
4. Mantén un tono formal y preciso.
5. Si la información es parcial, indica qué pudiste responder y qué falta.

FORMATO:
- Respuesta clara y directa.
- Citaciones al final de cada afirmación relevante.
- Si es pertinente, organiza los puntos clave en lista."""


class RAGService:
    """Pipeline RAG: búsqueda → prompt → generación → respuesta con fuentes."""

    def __init__(self, search_service: SearchService):
        self.search = search_service

        # Inicializar cliente LLM (compatible con OpenAI y Ollama)
        api_key = settings.LLM_API_KEY or settings.OPENAI_API_KEY or "ollama"
        base_url = settings.LLM_BASE_URL  # None → default OpenAI

        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = settings.LLM_MODEL
        logger.info(f"RAG Service inicializado — modelo: {self.model}")

    def answer(self, question: str, top_k: int | None = None, history: list[dict] | None = None) -> dict:
        """
        Responde una pregunta usando el pipeline RAG completo.

        Args:
            question: pregunta del usuario.
            top_k: cantidad de chunks a usar como contexto.
            history: lista de mensajes previos [{"role": ..., "content": ...}].

        Returns:
            {answer, sources, question, chunks_used, model}
        """
        top_k = top_k or settings.TOP_K_FINAL

        # ── Paso 1: Buscar chunks relevantes ──
        search_result = self.search.hybrid_search(question, top_k=top_k)
        chunks = search_result["results"]

        if not chunks:
            return {
                "answer": (
                    "No encontré documentos relevantes para tu pregunta. "
                    "Asegúrate de que los documentos hayan sido indexados."
                ),
                "sources": [],
                "question": question,
                "chunks_used": 0,
                "model": self.model,
            }

        # ── Paso 2: Construir contexto estructurado ──
        context = self._build_context(chunks)

        # ── Paso 3: Generar respuesta con LLM ──
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Agregar historial de conversación (últimos 6 mensajes para no exceder contexto)
        if history:
            for msg in history[-6:]:
                role = msg.get("role", "user")
                if role in ("user", "assistant"):
                    messages.append({"role": role, "content": msg["content"]})

        messages.append({
            "role": "user",
            "content": f"CONTEXTO:\n{context}\n\nPREGUNTA: {question}",
        })

        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
            )
            answer_text = completion.choices[0].message.content
        except Exception as e:
            logger.error(f"Error en generación LLM: {e}")
            answer_text = (
                f"Error al generar la respuesta: {e}\n\n"
                "Verifica la configuración del LLM en el archivo .env "
                "(OPENAI_API_KEY o LLM_BASE_URL para Ollama)."
            )

        # ── Paso 4: Construir lista de fuentes ──
        sources = []
        for chunk in chunks:
            meta = chunk.get("metadata", {})
            sources.append(
                {
                    "document": meta.get("source", "desconocido"),
                    "section": meta.get("section"),
                    "page": meta.get("pages"),
                    "text_preview": (
                        chunk["text"][:200] + "..."
                        if len(chunk["text"]) > 200
                        else chunk["text"]
                    ),
                }
            )

        return {
            "answer": answer_text,
            "sources": sources,
            "question": question,
            "chunks_used": len(chunks),
            "model": self.model,
        }

    # ── Helpers ─────────────────────────────────────────

    def _build_context(self, chunks: list[dict]) -> str:
        """Construye el bloque de contexto con formato estructurado."""
        parts: list[str] = []
        for i, chunk in enumerate(chunks, 1):
            source = chunk.get("metadata", {}).get("source", "desconocido")
            header = f"[Fragmento {i} | Fuente: {source}]"
            parts.append(f"{header}\n{chunk['text']}")
        return "\n\n---\n\n".join(parts)
