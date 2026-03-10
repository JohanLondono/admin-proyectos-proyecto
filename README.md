# DocuVerse — Buscador Semántico de Documentación Institucional

Sistema de búsqueda semántica con RAG (Retrieval Augmented Generation) para documentación institucional universitaria.

---

## Arquitectura

```
DocuVerse/
├── config.py                          # Configuración central (.env)
├── main.py                            # Punto de entrada FastAPI
├── requirements.txt                   # Dependencias Python
├── .env.example                       # Plantilla de variables de entorno
│
├── app/
│   ├── models/
│   │   └── schemas.py                 # Modelos Pydantic (request/response)
│   │
│   ├── services/
│   │   ├── document_processor.py      # Extracción de texto (PDF, DOCX, TXT)
│   │   ├── text_cleaner.py            # Limpieza y normalización
│   │   ├── chunker.py                 # Fragmentación con estructura
│   │   ├── embedding_service.py       # Embeddings (sentence-transformers)
│   │   ├── vector_store.py            # Almacenamiento vectorial (ChromaDB)
│   │   ├── bm25_searcher.py           # Búsqueda léxica (BM25)
│   │   ├── search_service.py          # Búsqueda híbrida + fusión RRF
│   │   ├── rag_service.py             # Pipeline RAG (contexto + LLM)
│   │   └── ingestion_pipeline.py      # Orquestador de ingestión
│   │
│   └── api/
│       └── routes.py                  # Endpoints REST
│
├── frontend/
│   └── app.py                         # Interfaz Streamlit
│
└── data/
    ├── uploads/                       # Documentos subidos
    └── chroma_db/                     # Base de datos vectorial persistente
```

## Flujo del Sistema

```
┌─────────────────────────────── INGESTIÓN ────────────────────────────────┐
│                                                                          │
│  Documento  →  Extracción  →  Limpieza  →  Chunking  →  Embeddings     │
│  (PDF/DOCX)   (PyMuPDF)     (Unicode)    (Recursivo)  (MiniLM-L12)    │
│                                                    ↓                     │
│                                              ChromaDB + BM25             │
└──────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────── BÚSQUEDA ─────────────────────────────────┐
│                                                                          │
│  Query  →  Embed query  →  Vector search  ─┐                            │
│         →  Tokenize     →  BM25 search    ─┤→  RRF Fusion  →  Top-K    │
│                                             │                            │
└──────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────── CHAT RAG ─────────────────────────────────┐
│                                                                          │
│  Pregunta  →  Búsqueda Híbrida  →  Contexto  →  System Prompt  →  LLM  │
│                                                                   ↓      │
│                                              Respuesta con citaciones    │
└──────────────────────────────────────────────────────────────────────────┘
```

## Stack Tecnológico

| Componente       | Tecnología                             |
|------------------|----------------------------------------|
| Backend API      | FastAPI + Uvicorn                      |
| Embeddings       | sentence-transformers (MiniLM-L12-v2)  |
| Vector Store     | ChromaDB (persistente, coseno HNSW)    |
| Búsqueda léxica  | BM25Okapi (rank_bm25)                  |
| Fusión           | Reciprocal Rank Fusion (RRF)           |
| LLM              | OpenAI API / Ollama (compatible)       |
| Procesamiento    | PyMuPDF + python-docx                  |
| Frontend         | Streamlit                              |

---

## Instalación

### 1. Requisitos previos

- Python 3.11 o superior
- (Opcional) Ollama instalado si se desea usar LLM local

### 2. Crear entorno virtual

```bash
cd DocuVerse
python -m venv venv

# Windows:
venv\Scripts\activate

# Linux/Mac:
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

```bash
copy .env.example .env
```

Editar `.env` con tu configuración:

**Opción A — OpenAI (nube):**
```env
OPENAI_API_KEY=sk-tu-clave-aqui
LLM_MODEL=gpt-4o-mini
```

**Opción B — Ollama (local, gratuito):**
```env
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.1
```

Para Ollama, primero instalar y descargar el modelo:
```bash
ollama pull llama3.1
```

---

## Ejecución

### 1. Iniciar el backend (API)

```bash
cd DocuVerse
python main.py
```

La API estará disponible en:
- **API**: http://localhost:8000
- **Documentación interactiva (Swagger)**: http://localhost:8000/docs

> Nota: La primera ejecución descargará el modelo de embeddings (~120MB).

### 2. Iniciar el frontend (en otra terminal)

```bash
cd DocuVerse
streamlit run frontend/app.py
```

El frontend estará disponible en: http://localhost:8501

---

## Uso

### Desde el frontend (Streamlit)

1. **Subir documentos**: Usa el panel lateral para subir archivos PDF, DOCX o TXT.
2. **Chat**: En la pestaña "Chat RAG", escribe preguntas sobre la documentación.
3. **Búsqueda**: En la pestaña "Búsqueda", busca fragmentos relevantes.

### Desde la API (Swagger / curl)

**Subir documento:**
```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@mi_documento.pdf"
```

**Buscar:**
```bash
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{"query": "requisitos de grado", "top_k": 5}'
```

**Chat:**
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuáles son los requisitos para cancelar una materia?", "top_k": 5}'
```

**Listar documentos:**
```bash
curl http://localhost:8000/api/documents
```

---

## Endpoints de la API

| Método   | Ruta                          | Descripción                     |
|----------|-------------------------------|---------------------------------|
| `POST`   | `/api/documents/upload`       | Subir e indexar un documento    |
| `GET`    | `/api/documents`              | Listar documentos indexados     |
| `DELETE` | `/api/documents/{filename}`   | Eliminar documento y sus chunks |
| `POST`   | `/api/search`                 | Búsqueda híbrida                |
| `POST`   | `/api/chat`                   | Chat con RAG                    |
| `GET`    | `/api/health`                 | Estado del sistema              |

---

## Parámetros Configurables (.env)

| Variable              | Default                                  | Descripción                        |
|-----------------------|------------------------------------------|------------------------------------|
| `OPENAI_API_KEY`      | (vacío)                                  | Clave API de OpenAI                |
| `LLM_BASE_URL`        | (None → OpenAI default)                  | URL base para Ollama               |
| `LLM_MODEL`           | `gpt-4o-mini`                            | Modelo LLM a usar                  |
| `EMBEDDING_MODEL`     | `paraphrase-multilingual-MiniLM-L12-v2`  | Modelo de embeddings               |
| `CHUNK_SIZE`          | `800`                                    | Tamaño de chunk (caracteres)       |
| `CHUNK_OVERLAP`       | `150`                                    | Solapamiento entre chunks          |
| `TOP_K_RETRIEVAL`     | `20`                                     | Candidatos por método de búsqueda  |
| `TOP_K_FINAL`         | `5`                                      | Resultados finales tras fusión     |
| `RRF_K`               | `60`                                     | Constante k de RRF                 |
