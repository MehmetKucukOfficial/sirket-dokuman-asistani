"""Streamlit sohbet arayüzü:  streamlit run app.py"""
import tempfile
from pathlib import Path

import streamlit as st

from rag.config import settings
from rag.llm import OllamaChat, OllamaEmbedder
from rag.loader import load_pdf
from rag.pipeline import RAGPipeline
from rag.store import VectorStore

st.set_page_config(page_title="Şirket Doküman Asistanı", page_icon="📄", layout="wide")


@st.cache_resource
def get_store() -> VectorStore:
    return VectorStore(OllamaEmbedder(), settings.chroma_dir, settings.collection)


def preview(text: str, limit: int = 300) -> str:
    """Kaynak önizlemesini tek satırlık alıntıya çevirir (markdown liste/başlık bozulmasın)."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit].rsplit(" ", 1)[0] + "…"


store = get_store()

with st.sidebar:
    st.header("📚 Dokümanlar")
    files = st.file_uploader("PDF yükle", type="pdf", accept_multiple_files=True)
    if files and st.button("İndeksle", type="primary"):
        with st.spinner("PDF'ler okunuyor ve vektörleştiriliyor..."):
            total = 0
            for f in files:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / f.name
                    path.write_bytes(f.getvalue())
                    chunks = load_pdf(path, settings.chunk_size, settings.chunk_overlap)
                store.delete_source(f.name)
                total += store.add(chunks)
        st.success(f"{len(files)} dosya, {total} parça eklendi.")

    st.caption(f"İndeksteki parça sayısı: **{store.count()}**")
    sources_md = "\n".join(f"- {name.replace('_', chr(92) + '_')}" for name in store.sources())
    if sources_md:
        st.caption(sources_md)

    st.divider()
    top_k = st.slider("Getirilecek parça sayısı (top-k)", 1, 10, settings.top_k)
    model = st.text_input("LLM modeli", settings.llm_model)
    if st.button("Sohbeti temizle"):
        st.session_state.messages = []

st.title("📄 Şirket Doküman Asistanı")
st.caption(f"Tamamen yerel RAG · Ollama ({model}) + Chroma · Cevaplar kaynak gösterir")

if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            with st.expander("Kaynaklar"):
                st.markdown(m["sources"])

if question := st.chat_input("Dokümanlar hakkında bir soru sorun..."):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        if store.count() == 0:
            text, sources = "Henüz doküman yok. Soldan PDF yükleyip indeksleyin.", ""
            st.markdown(text)
        else:
            pipe = RAGPipeline(store, OllamaChat(model=model), top_k=top_k)
            stream, hits = pipe.ask_stream(question)
            text = st.write_stream(stream)
            sources = "\n\n".join(
                f"**{h.source}**, s. {h.page} — benzerlik `{h.score:.2f}`\n\n> {preview(h.text)}"
                for h in hits)
            if sources:
                with st.expander("Kaynaklar"):
                    st.markdown(sources)
    st.session_state.messages.append({"role": "assistant", "content": text, "sources": sources})
