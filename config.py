"""
DocuVerse — Configuración Central
Carga las variables de entorno desde .env y expone un objeto `settings`.
"""

from pathlib import Path
from pydantic_settings import BaseSettings

PROJECT_ROOT = Path(__file__).parent


class Settings(BaseSettings):
    """Todas las configuraciones del sistema, cargadas desde .env."""

    # --- LLM ---
    OPENAI_API_KEY: str = ""
    LLM_BASE_URL: str | None = None          # None → OpenAI default
    LLM_API_KEY: str | None = None            # Override para Ollama
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 1500

    # --- Embeddings ---
    EMBEDDING_MODEL: str = "paraphrase-multilingual-MiniLM-L12-v2"

    # --- ChromaDB ---
    CHROMA_PERSIST_DIR: str = str(PROJECT_ROOT / "data" / "chroma_db")
    CHROMA_COLLECTION: str = "docuverse_chunks"

    # --- Chunking ---
    CHUNK_SIZE: int = 800            # caracteres
    CHUNK_OVERLAP: int = 150         # caracteres

    # --- Search ---
    TOP_K_RETRIEVAL: int = 20        # candidatos de cada método
    TOP_K_FINAL: int = 5             # resultados finales tras fusión
    RRF_K: int = 60                  # constante de RRF

    # --- API ---
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # --- Auto-ingesta al arranque ---
    AUTO_INGEST_ON_STARTUP: bool = True
    AUTO_INGEST_DIR: str = str(PROJECT_ROOT / "admin-proyectos-proyecto" / "downloads")

    model_config = {
        "env_file": str(PROJECT_ROOT / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()

# --- Directorios del proyecto ---
DATA_DIR = PROJECT_ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
