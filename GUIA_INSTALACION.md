# DocuVerse — Guia de Instalacion y Ejecucion Paso a Paso

**Buscador Semantico de Documentacion Institucional Universitaria**

> Este documento contiene **todos** los comandos necesarios para poner en
> funcionamiento el proyecto DocuVerse desde cero en Windows.
> Cada paso incluye una explicacion de que hace y por que.

---

## Requisitos Previos

Antes de comenzar, asegurate de tener instalado lo siguiente:

| Requisito | Detalle |
|-----------|---------|
| **Python 3.11+** | Descarga: https://www.python.org/downloads/ — Al instalar, **MARCAR** "Add Python to PATH". Verificar con: `python --version` |
| **Git** (opcional) | Para control de versiones. Descarga: https://git-scm.com/download/win |
| **Ollama** (opcional) | Solo si quieres usar un LLM local gratuito. Descarga: https://ollama.com/download — Si prefieres OpenAI, solo necesitas una API key |
| **RAM** | Minimo 4 GB disponible (el modelo de embeddings usa ~500MB) |
| **Disco** | Minimo 2 GB de espacio libre |

---

## Paso 1 — Navegar al directorio del proyecto

Abre una terminal (**PowerShell** o **CMD**) y navega a la carpeta del proyecto:

```powershell
cd "e:\Program Files (x86)\Streaming de Google Drive\Mi unidad\Universidad_del_Quindio\TESIS\DocuVerse"
```

---

## Paso 2 — Crear un entorno virtual de Python

Un entorno virtual aisla las dependencias de este proyecto para que no interfieran con otros proyectos de Python en tu PC.

```powershell
python -m venv venv
```

Esto crea una carpeta `venv/` con un Python limpio y aislado.

---

## Paso 3 — Activar el entorno virtual

> **IMPORTANTE:** Debes activar el entorno **CADA VEZ** que abras una terminal nueva.

**En PowerShell:**
```powershell
venv\Scripts\Activate.ps1
```

**En CMD (simbolo del sistema):**
```cmd
venv\Scripts\activate.bat
```

> Si PowerShell muestra el error *"ejecucion de scripts deshabilitada"*, ejecuta esto **una sola vez**:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

Sabras que esta activado porque veras `(venv)` al inicio de la linea de comandos.

---

## Paso 4 — Actualizar pip

Pip es la herramienta que instala las bibliotecas de Python. Es buena practica actualizarlo antes de instalar dependencias.

```powershell
python -m pip install --upgrade pip
```

---

## Paso 5 — Instalar todas las dependencias

El archivo `requirements.txt` lista todas las bibliotecas necesarias.
Este paso puede tomar **varios minutos** (descarga ~2GB la primera vez).

```powershell
pip install -r requirements.txt
```

**Que instala:**

| Paquete | Para que sirve |
|---------|----------------|
| `fastapi`, `uvicorn` | Servidor web API |
| `pydantic`, `pydantic-settings` | Validacion de datos y configuracion |
| `PyMuPDF` | Lectura de archivos PDF |
| `python-docx` | Lectura de archivos Word (.docx) |
| `sentence-transformers` | Modelo de embeddings (IA) |
| `chromadb` | Base de datos vectorial |
| `rank-bm25` | Busqueda por palabras clave |
| `openai` | Conexion al LLM (GPT o Ollama) |
| `tiktoken` | Conteo de tokens |
| `streamlit` | Interfaz web (frontend) |
| `requests` | Comunicacion HTTP |

> Si algun paquete falla, intentalo individualmente: `pip install nombre_del_paquete`

---

## Paso 6 — Configurar las variables de entorno (.env)

El archivo `.env` contiene la configuracion privada (claves API, etc.). Copia la plantilla de ejemplo:

```powershell
copy .env.example .env
```

Ahora **edita** el archivo `.env` con tu editor preferido:

```powershell
notepad .env
```

### Opcion A — Usar OpenAI (en la nube, requiere pago)

Edita `.env` y coloca tu clave API:

```env
OPENAI_API_KEY=sk-tu-clave-aqui
LLM_MODEL=gpt-4o-mini
```

Obten tu clave en: https://platform.openai.com/api-keys

### Opcion B — Usar Ollama (local, gratuito)

1. Instala Ollama desde https://ollama.com/download
2. Descarga un modelo (en **otra terminal**):
   ```powershell
   ollama pull llama3.1
   ```
   *(Esto descarga ~4GB, solo la primera vez)*

3. Edita `.env` con estas lineas:
   ```env
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.1
   ```

4. Ollama debe estar corriendo al usar DocuVerse. Si no lo esta, inicialo con:
   ```powershell
   ollama serve
   ```

---

## Paso 7 — Iniciar el Backend (servidor API)

Este comando arranca el servidor FastAPI que maneja toda la logica:

```powershell
python main.py
```

> **Nota:** La **primera ejecucion** es mas lenta porque descarga el modelo de embeddings (~120MB) y crea la base de datos vectorial. Las ejecuciones posteriores son mucho mas rapidas.

El servidor estara disponible en:

| Recurso | URL |
|---------|-----|
| **API** | http://localhost:8000 |
| **Swagger** (documentacion interactiva) | http://localhost:8000/docs |

Veras en la terminal:
```
╔══════════════════════════════════════╗
║       DocuVerse — ¡Listo!            ║
╚══════════════════════════════════════╝
```

> **DEJA ESTA TERMINAL ABIERTA** — el servidor debe seguir corriendo.

---

## Paso 8 — Iniciar el Frontend (interfaz visual)

**Abre una NUEVA terminal** (sin cerrar la anterior). Navega al proyecto y activa el entorno virtual de nuevo:

```powershell
cd "e:\Program Files (x86)\Streaming de Google Drive\Mi unidad\Universidad_del_Quindio\TESIS\DocuVerse"
venv\Scripts\Activate.ps1
```

Ejecuta Streamlit:

```powershell
streamlit run frontend/app.py
```

La interfaz se abrira automaticamente en tu navegador en: **http://localhost:8501**

> Si no se abre, copia la URL y pegala en tu navegador manualmente.

---

## Paso 9 — Usar DocuVerse

### 1. Subir documentos
- En el panel lateral izquierdo, haz clic en **"Browse files"**
- Selecciona un PDF, DOCX, TXT, MD o HTML
- Haz clic en **"Indexar documento"**
- Espera a que se procese (puede tomar 10-30 segundos por archivo)

### 2. Chatear (Pestana "Chat RAG")
- Escribe una pregunta en el campo de texto inferior
- El sistema buscara en los documentos y generara una respuesta
- Las fuentes consultadas se muestran en un desplegable
- El chat recuerda el contexto de mensajes anteriores

### 3. Buscar (Pestana "Busqueda")
- Escribe un termino o frase de busqueda
- Elige cuantos resultados quieres ver (3, 5, 10, 20)
- Cada resultado muestra: fuente, relevancia y tipo de busqueda

### 4. Gestionar documentos
- En el panel lateral se ven los documentos indexados
- Puedes eliminar documentos con el boton de eliminar

---

## Comandos Rapidos de Referencia

| Accion | Comando |
|--------|---------|
| Activar entorno (PowerShell) | `venv\Scripts\Activate.ps1` |
| Activar entorno (CMD) | `venv\Scripts\activate.bat` |
| Iniciar backend | `python main.py` |
| Iniciar frontend | `streamlit run frontend/app.py` |
| Documentacion API | Abrir http://localhost:8000/docs |
| Desactivar entorno | `deactivate` |
| Detener backend/frontend | `Ctrl+C` en la terminal |

**Subir documento por linea de comandos:**
```powershell
curl -X POST http://localhost:8000/api/documents/upload -F "file=@mi_doc.pdf"
```

**Hacer una pregunta por API:**
```powershell
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d '{"question": "Que dice el reglamento?"}'
```

**Verificar estado del sistema:**
```powershell
curl http://localhost:8000/api/health
```

---

## Solucion de Problemas Comunes

| Error | Solucion |
|-------|----------|
| `No module named 'xxx'` | Las dependencias no se instalaron. Ejecuta: `pip install -r requirements.txt` |
| *"ejecucion de scripts deshabilitada"* (PowerShell) | Ejecuta una vez: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| `Address already in use` (puerto 8000) | Otro programa usa el puerto. Cambia `API_PORT=8001` en `.env` |
| Error de `OPENAI_API_KEY` o *"Error al generar la respuesta"* | Verifica tu clave API en `.env`. Si usas Ollama, asegurate de que este corriendo: `ollama serve` |
| *"Backend no disponible"* en el frontend | El servidor API no esta corriendo. Inicia el backend primero (Paso 7) y luego el frontend (Paso 8) |
| El modelo de embeddings tarda mucho | La primera vez descarga ~120MB. Espera a que termine y verifica tu conexion a internet |
| La respuesta del LLM es lenta | **OpenAI:** depende de tu internet (~2-5 seg). **Ollama:** depende de tu GPU/CPU. Con GPU: ~3 seg. Sin GPU: ~15-30 seg |

---

## Estructura del Proyecto

```
DocuVerse/
├── main.py                         <- ARRANQUE del backend (FastAPI)
├── config.py                       <- Configuracion (.env -> Settings)
├── requirements.txt                <- Dependencias Python
├── .env                            <- TUS variables privadas
├── .env.example                    <- Plantilla de ejemplo
├── .gitignore                      <- Archivos ignorados por Git
│
├── app/
│   ├── models/
│   │   └── schemas.py              <- Modelos de datos (Pydantic)
│   ├── services/
│   │   ├── document_processor.py   <- Extrae texto de PDF/DOCX/TXT
│   │   ├── text_cleaner.py         <- Limpia y normaliza el texto
│   │   ├── chunker.py              <- Divide en fragmentos + tokens
│   │   ├── embedding_service.py    <- Genera vectores con IA
│   │   ├── vector_store.py         <- Almacena en ChromaDB
│   │   ├── bm25_searcher.py        <- Busqueda por palabras clave
│   │   ├── search_service.py       <- Busqueda hibrida (semantica+BM25)
│   │   ├── rag_service.py          <- Chat con IA (RAG)
│   │   └── ingestion_pipeline.py   <- Orquesta todo el procesamiento
│   └── api/
│       └── routes.py               <- Endpoints de la API REST
│
├── frontend/
│   └── app.py                      <- Interfaz Streamlit
│
└── data/                           <- (se crea automaticamente)
    ├── uploads/                    <- Documentos originales
    └── chroma_db/                  <- Base de datos vectorial
```
