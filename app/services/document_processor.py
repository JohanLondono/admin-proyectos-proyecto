"""
Módulo 6 — Extracción de Documentos
Extrae texto y metadata de archivos PDF, DOCX, TXT/MD y HTML.

Flujo:  archivo → detect format → extractor apropiado → {text, metadata}
"""

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Extrae texto crudo y metadata de documentos en diversos formatos."""

    SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".html"}

    def extract(self, file_path: Path) -> dict:
        """
        Punto de entrada principal.

        Args:
            file_path: ruta al archivo.

        Returns:
            {"text": str, "metadata": {filename, format, pages, total_chars}}
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {file_path}")

        suffix = file_path.suffix.lower()
        if suffix not in self.SUPPORTED:
            raise ValueError(
                f"Formato no soportado: {suffix}. "
                f"Soportados: {', '.join(sorted(self.SUPPORTED))}"
            )

        extractor = {
            ".pdf": self._extract_pdf,
            ".docx": self._extract_docx,
            ".txt": self._extract_text,
            ".md": self._extract_text,
            ".html": self._extract_html,
        }[suffix]

        result = extractor(file_path)
        logger.info(
            f"Extracted {result['metadata']['total_chars']} chars "
            f"from '{file_path.name}' ({suffix})"
        )
        return result

    # ── PDF (PyMuPDF) ───────────────────────────────────────

    def _extract_pdf(self, file_path: Path) -> dict:
        import fitz  # PyMuPDF

        doc = fitz.open(str(file_path))
        pages_text: list[str] = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")

            if len(text.strip()) < 50 and page.get_images():
                logger.warning(
                    f"Página {page_num + 1} parece escaneada "
                    "(OCR no aplicado en este prototipo)"
                )

            pages_text.append(text)

        doc.close()
        full_text = "\n\n".join(pages_text)

        return {
            "text": full_text,
            "metadata": {
                "filename": file_path.name,
                "format": "pdf",
                "pages": len(pages_text),
                "total_chars": len(full_text),
            },
        }

    # ── DOCX (python-docx) ─────────────────────────────────

    def _extract_docx(self, file_path: Path) -> dict:
        from docx import Document

        doc = Document(str(file_path))
        parts: list[str] = []

        for para in doc.paragraphs:
            stripped = para.text.strip()
            if stripped:
                parts.append(stripped)

        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))

        full_text = "\n\n".join(parts)

        return {
            "text": full_text,
            "metadata": {
                "filename": file_path.name,
                "format": "docx",
                "pages": None,
                "total_chars": len(full_text),
            },
        }

    # ── TXT / MD ───────────────────────────────────────────

    def _extract_text(self, file_path: Path) -> dict:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        return {
            "text": text,
            "metadata": {
                "filename": file_path.name,
                "format": file_path.suffix.lstrip("."),
                "pages": None,
                "total_chars": len(text),
            },
        }

    # ── HTML (regex simple) ────────────────────────────────

    def _extract_html(self, file_path: Path) -> dict:
        raw = file_path.read_text(encoding="utf-8", errors="replace")

        text = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.DOTALL)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()

        return {
            "text": text,
            "metadata": {
                "filename": file_path.name,
                "format": "html",
                "pages": None,
                "total_chars": len(text),
            },
        }
