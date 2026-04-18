"""
DocuVerse — Frontend (Streamlit)
Interfaz de usuario para búsqueda semántica y chat con RAG.

Ejecución:
    streamlit run frontend/app.py

Requiere que el backend FastAPI esté corriendo en http://localhost:8000
"""

import streamlit as st
import requests

# ── Configuración ───────────────────────────────────────────────

API_URL = "http://localhost:8000/api"
REQUEST_TIMEOUT = 500  # segundos


# ── Helpers ─────────────────────────────────────────────────────


def api_get(endpoint: str, timeout: int = 10):
    """GET al backend. Retorna JSON o None."""
    try:
        r = requests.get(f"{API_URL}/{endpoint}", timeout=timeout)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return None
    except requests.exceptions.HTTPError:
        return None


def api_post(endpoint: str, payload: dict, timeout: int = REQUEST_TIMEOUT):
    """POST al backend. Retorna (json, error_str | None)."""
    try:
        r = requests.post(
            f"{API_URL}/{endpoint}", json=payload, timeout=timeout
        )
        if r.status_code == 200:
            return r.json(), None
        try:
            detail = r.json().get("detail", r.text)
        except (ValueError, KeyError):
            detail = r.text or "Error desconocido"
        return None, detail
    except requests.exceptions.ConnectionError:
        return None, "No se pudo conectar al backend. ¿Está ejecutándose?"
    except Exception as e:
        return None, str(e)


# ── Página principal ────────────────────────────────────────────


def main():
    st.set_page_config(
        page_title="DocuVerse",
        page_icon="📚",
        layout="wide",
    )

    st.title("📚 DocuVerse")
    st.caption("Buscador Semántico de Documentación Institucional Universitaria")

    # ── Sidebar: Gestión de Documentos ──────────────────────────

    with st.sidebar:
        st.header("📄 Documentos")

        # Subir archivo
        uploaded = st.file_uploader(
            "Subir documento",
            type=["pdf", "docx", "txt", "md", "html"],
            help="Formatos: PDF, DOCX, TXT, Markdown, HTML",
        )

        if uploaded and st.button("📤 Indexar documento", type="primary"):
            with st.spinner(f"Procesando {uploaded.name}…"):
                try:
                    files = {"file": (uploaded.name, uploaded.getvalue())}
                    r = requests.post(
                        f"{API_URL}/documents/upload",
                        files=files,
                        timeout=REQUEST_TIMEOUT,
                    )
                    if r.status_code == 200:
                        result = r.json()
                        st.success(f"✅ {result['message']}")
                    else:
                        detail = r.json().get("detail", r.text)
                        st.error(f"❌ {detail}")
                except requests.exceptions.ConnectionError:
                    st.error("❌ Backend no disponible.")

        st.divider()

        # Lista de documentos indexados
        st.subheader("Documentos indexados")
        docs = api_get("documents")

        if docs is None:
            st.warning("Backend no disponible.")
        elif not docs:
            st.info("No hay documentos indexados todavía.")
        else:
            if st.button("🧹 Eliminar todos", type="secondary"):
                deleted_docs = 0
                failed_docs = []

                with st.spinner("Eliminando todos los documentos indexados…"):
                    for doc in docs:
                        try:
                            response = requests.delete(
                                f"{API_URL}/documents/{doc['filename']}",
                                timeout=10,
                            )
                            if response.status_code == 200:
                                deleted_docs += 1
                            else:
                                failed_docs.append(doc["filename"])
                        except Exception:
                            failed_docs.append(doc["filename"])

                if deleted_docs:
                    st.success(f"✅ Se eliminaron {deleted_docs} documento(s).")
                if failed_docs:
                    st.error(
                        "❌ No se pudieron eliminar: "
                        + ", ".join(failed_docs)
                    )
                st.rerun()

            for doc in docs:
                col1, col2 = st.columns([4, 1])
                with col1:
                    st.markdown(f"**{doc['filename']}**")
                    st.caption(
                        f"{doc['chunks_count']} fragmentos · {doc['format'].upper()}"
                    )
                with col2:
                    if st.button("🗑️", key=f"del_{doc['doc_id']}"):
                        try:
                            requests.delete(
                                f"{API_URL}/documents/{doc['filename']}",
                                timeout=10,
                            )
                            st.rerun()
                        except Exception:
                            st.error("Error al eliminar.")

        st.divider()

        # Estado del sistema
        st.subheader("⚙️ Estado del sistema")
        health = api_get("health")
        if health:
            c1, c2 = st.columns(2)
            c1.metric("Documentos", health["documents_count"])
            c2.metric("Fragmentos", health["chunks_count"])
            st.caption(f"Embeddings: {health['embedding_model']}")
            st.caption(f"LLM: {health['llm_model']}")
        else:
            st.error("Backend desconectado")

    # ── Contenido principal: Tabs ───────────────────────────────

    tab_chat, tab_search = st.tabs(["💬 Chat RAG", "🔎 Búsqueda"])

    # ── Tab: Chat ───────────────────────────────────────────────

    with tab_chat:
        # Historial de chat
        if "messages" not in st.session_state:
            st.session_state.messages = []

        # Mostrar historial
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("sources"):
                    with st.expander("📚 Fuentes consultadas"):
                        for src in msg["sources"]:
                            st.markdown(f"- **{src['document']}**")
                            st.caption(src["text_preview"][:150])

        # Campo de entrada
        question = st.chat_input(
            "Escribe tu pregunta sobre la documentación institucional…"
        )

        if question:
            # Agregar mensaje del usuario
            st.session_state.messages.append(
                {"role": "user", "content": question}
            )
            with st.chat_message("user"):
                st.markdown(question)

            # Generar respuesta
            with st.chat_message("assistant"):
                with st.spinner("Buscando y generando respuesta…"):
                    # Enviar historial para contexto conversacional
                    history = [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.messages[:-1]  # sin el último (ya enviado como question)
                    ]
                    data, err = api_post(
                        "chat",
                        {"question": question, "top_k": 5, "history": history[-6:]},
                    )

                    if err:
                        st.error(f"Error: {err}")
                    else:
                        st.markdown(data["answer"])

                        if data["sources"]:
                            with st.expander(
                                f"📚 {data['chunks_used']} fuentes consultadas"
                            ):
                                for src in data["sources"]:
                                    st.markdown(f"- **{src['document']}**")
                                    if src.get("page"):
                                        st.caption(f"  Página: {src['page']}")
                                    st.caption(src["text_preview"][:150])

                        st.caption(f"_Modelo: {data['model']}_")

                        st.session_state.messages.append(
                            {
                                "role": "assistant",
                                "content": data["answer"],
                                "sources": data["sources"],
                            }
                        )

    # ── Tab: Búsqueda ───────────────────────────────────────────

    with tab_search:
        query = st.text_input(
            "🔎 Buscar en documentos",
            placeholder="Ej: cancelación de materias, requisitos de grado…",
        )

        col_k, _ = st.columns([1, 4])
        with col_k:
            top_k = st.selectbox("Resultados", [3, 5, 10, 20], index=1)

        if query:
            with st.spinner("Buscando…"):
                data, err = api_post(
                    "search", {"query": query, "top_k": top_k}
                )

                if err:
                    st.error(f"Error: {err}")
                elif data:
                    st.caption(
                        f"✅ {data['total']} resultados en "
                        f"{data['search_time_ms']}ms"
                    )

                    for i, r in enumerate(data["results"], 1):
                        score_pct = r["score"] * 100
                        label = (
                            f"#{i}  —  {r['metadata']['source']}  "
                            f"(relevancia: {score_pct:.1f}%  ·  {r['search_type']})"
                        )
                        with st.expander(label):
                            st.markdown(r["text"])
                            st.caption(
                                f"Chunk {r['metadata']['chunk_index']} · "
                                f"Tipo: {r['metadata'].get('doc_type', 'N/A')} · "
                                f"Método: {r['search_type']}"
                            )


if __name__ == "__main__":
    main()
