"""
Módulo 6 — Limpieza y Normalización de Texto
Aplica limpieza secuencial al texto extraído antes de chunking.

Flujo:  texto crudo → normalize unicode → fix hyphens → remove headers → normalize spaces → texto limpio
"""

import re
import unicodedata


class TextCleaner:
    """Pipeline de limpieza para texto extraído de documentos."""

    def clean(self, text: str) -> str:
        """Aplica todas las etapas de limpieza en orden."""
        if not text:
            return ""
        text = self._normalize_unicode(text)
        text = self._fix_hyphenation(text)
        text = self._remove_repeated_headers(text)
        text = self._normalize_whitespace(text)
        return text.strip()

    def _normalize_unicode(self, text: str) -> str:
        """NFKC normaliza caracteres Unicode (e.g. Ã¡ → á)."""
        return unicodedata.normalize("NFKC", text)

    def _fix_hyphenation(self, text: str) -> str:
        """Reconstruye palabras cortadas por guion al final de línea."""
        return re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    def _remove_repeated_headers(self, text: str) -> str:
        """Elimina líneas que se repiten >3 veces (headers/footers de PDF)."""
        lines = text.split("\n")
        if len(lines) < 20:
            return text

        counts: dict[str, int] = {}
        for line in lines:
            stripped = line.strip()
            if 5 < len(stripped) < 100:
                counts[stripped] = counts.get(stripped, 0) + 1

        repeated = {line for line, n in counts.items() if n > 3}
        if not repeated:
            return text

        return "\n".join(ln for ln in lines if ln.strip() not in repeated)

    def _normalize_whitespace(self, text: str) -> str:
        """Normaliza espacios múltiples y saltos de línea excesivos."""
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text
