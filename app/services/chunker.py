"""
Módulo 7 — Chunking (Fragmentación Inteligente de Texto)
Divide documentos en fragmentos semánticamente coherentes con metadata.

Estrategias implementadas:
  1. Structure-aware: respeta artículos/secciones de docs normativos.
  2. Recursive character: divide por jerarquía de separadores naturales.

Flujo:  texto limpio + metadata → detect structure → split → add overlap → attach metadata → chunks
"""

import re
import logging

import tiktoken

from config import settings

logger = logging.getLogger(__name__)

# Tokenizer para conteo de tokens (compatible con modelos OpenAI)
_encoder = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Cuenta tokens usando el tokenizer cl100k_base (GPT-4/3.5)."""
    return len(_encoder.encode(text))


class DocumentChunker:
    """Fragmenta documentos en chunks con metadata lista para indexar."""

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ):
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP
        self.separators = ["\n\n", "\n", ". ", "; ", ", ", " "]

    # ── API pública ──────────────────────────────────────

    def chunk(self, text: str, metadata: dict) -> list[dict]:
        """
        Fragmenta un texto en chunks con metadata adjunta.

        Args:
            text:     texto limpio del documento.
            metadata: dict con filename, format, pages, etc.

        Returns:
            Lista de dicts: {"text": str, "metadata": dict}
        """
        if not text or len(text.strip()) < 50:
            return []

        # Intentar primero division por estructura normativa
        raw_chunks = self._structure_aware_split(text)

        # Si no detectó estructura, usar recursive splitting
        if not raw_chunks:
            raw_chunks = self._recursive_split(text)

        # Filtrar chunks muy cortos y adjuntar metadata
        result: list[dict] = []
        for chunk_text in raw_chunks:
            stripped = chunk_text.strip()
            if len(stripped) < 30:
                continue
            result.append({"text": stripped, "metadata": dict(metadata)})

        # Asignar índices finales y conteo de tokens
        for i, chunk in enumerate(result):
            chunk["metadata"]["chunk_index"] = i
            chunk["metadata"]["total_chunks"] = len(result)
            chunk["metadata"]["char_count"] = len(chunk["text"])
            chunk["metadata"]["token_count"] = count_tokens(chunk["text"])

        logger.info(
            f"Chunked '{metadata.get('filename', '?')}' → {len(result)} fragments "
            f"(strategy: {'structure' if self._has_articles(text) else 'recursive'})"
        )
        return result

    # ── Estrategia 1: Structure-aware ────────────────────

    _ARTICLE_RE = re.compile(
        r"^(ARTÍCULO|ART[IÍ]CULO|Art[ií]culo)\s+\d+", re.MULTILINE
    )

    def _has_articles(self, text: str) -> bool:
        return len(self._ARTICLE_RE.findall(text)) >= 3

    def _structure_aware_split(self, text: str) -> list[str]:
        """Divide por artículos/secciones de documentos normativos."""
        matches = list(self._ARTICLE_RE.finditer(text))
        if len(matches) < 3:
            return []

        chunks: list[str] = []

        # Preámbulo antes del primer artículo
        if matches[0].start() > 100:
            preamble = text[: matches[0].start()].strip()
            if len(preamble) > 30:
                chunks.append(preamble)

        # Cada artículo como chunk
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            article_text = text[start:end].strip()

            # Si el artículo es muy largo, subdividirlo
            if len(article_text) > self.chunk_size * 2:
                chunks.extend(self._recursive_split(article_text))
            elif len(article_text) > 30:
                chunks.append(article_text)

        return chunks

    # ── Estrategia 2: Recursive character splitting ──────

    def _recursive_split(self, text: str) -> list[str]:
        """Divide usando jerarquía de separadores: \\n\\n → \\n → . → , → espacio."""
        if len(text) <= self.chunk_size:
            return [text] if text.strip() else []

        for sep in self.separators:
            parts = text.split(sep)
            if len(parts) > 1:
                return self._merge_parts(parts, sep)

        # Último recurso: corte forzado por tamaño
        return self._force_split(text)

    def _merge_parts(self, parts: list[str], sep: str) -> list[str]:
        """Combina partes pequeñas en chunks del tamaño adecuado."""
        chunks: list[str] = []
        current = ""

        for part in parts:
            candidate = current + sep + part if current else part

            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                if len(part) > self.chunk_size:
                    chunks.extend(self._recursive_split(part))
                    current = ""
                else:
                    current = part

        if current:
            chunks.append(current)

        # Aplicar overlap entre chunks consecutivos
        if self.chunk_overlap > 0 and len(chunks) > 1:
            chunks = self._apply_overlap(chunks)

        return chunks

    def _apply_overlap(self, chunks: list[str]) -> list[str]:
        """Agrega overlap del chunk anterior al inicio del siguiente."""
        result = [chunks[0]]
        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            overlap = prev[-self.chunk_overlap :]
            # Cortar en un espacio para no partir palabras
            space_idx = overlap.find(" ")
            if space_idx > 0:
                overlap = overlap[space_idx + 1 :]
            result.append(overlap + " " + chunks[i] if overlap else chunks[i])
        return result

    def _force_split(self, text: str) -> list[str]:
        """Corte forzado por tamaño (último recurso)."""
        step = self.chunk_size - self.chunk_overlap
        return [
            text[i : i + self.chunk_size].strip()
            for i in range(0, len(text), max(step, 100))
            if text[i : i + self.chunk_size].strip()
        ]
