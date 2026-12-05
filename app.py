"""Streamlit sohbet arayüzü:  streamlit run app.py"""
import tempfile
from pathlib import Path

import streamlit as st

from rag.agents import Orchestrator, SQLAgent, Trace
from rag.config import settings
from rag.llm import OllamaChat, OllamaEmbedder
from rag.loader import load_pdf
from rag.pipeline import RAGPipeline
from rag.store import VectorStore

ROUTE_LABELS = {"docs": "📄 Dokümanlar", "sql": "🗄️ Veritabanı", "both": "📄 Dokümanlar + 🗄️ Veritabanı"}

st.set_page_config(page_title="Şirket Doküman Asistanı", page_icon="📄", layout="wide")


@st.cache_resource
def get_store() -> VectorStore:
    return VectorStore(OllamaEmbedder(), settings.chroma_dir, settings.collection)


@st.cache_data
def get_schema_summary() -> str:
    return SQLAgent(None, settings.db_path).schema_summary()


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

    st.header("🗄️ Veritabanı")
    if Path(settings.db_path).exists():
        st.caption(f"`{Path(settings.db_path).name}` · salt-okunur bağlantı")
        st.caption(get_schema_summary().replace("_", chr(92) + "_"))
    else:
        st.caption("Veritabanı yok: `python scripts/make_sample_db.py`")

    st.divider()
    top_k = st.slider("Getirilecek parça sayısı (top-k)", 1, 10, settings.top_k)
    model = st.text_input("LLM modeli", settings.llm_model)
    if st.button("Sohbeti temizle"):
        st.session_state.messages = []

st.title("📄 Şirket Doküman Asistanı")
st.caption(f"Tamamen yerel çoklu ajan RAG · Ollama ({model}) + Chroma + SQL · "
           "Cevaplar kaynak gösterir")


def preview(text: str, limit: int = 300) -> str:
    """Kaynak önizlemesini tek satırlık alıntıya çevirir (markdown liste/başlık bozulmasın)."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit].rsplit(" ", 1)[0] + "…"


def render_trace(t: dict) -> None:
    """Ajanların ne yaptığını gösterir: yönlendirme, SQL sorgusu, doküman kaynakları."""
    with st.expander(f"🧭 Ajan akışı · {ROUTE_LABELS.get(t['route'], t['route'])}"):
        if t.get("reason"):
            st.markdown(f"**Yönlendirici:** {t['reason']}")
        if t.get("sql"):
            st.markdown("**SQL ajanı** (salt-okunur):")
            st.code(t["sql"], language="sql", wrap_lines=True)
            if t.get("sql_error"):
                st.error(t["sql_error"])
            elif t.get("rows"):
                st.dataframe([dict(zip(t["columns"], r)) for r in t["rows"]],
                             hide_index=True, use_container_width=True)
        if t.get("sources"):
            st.markdown("**Doküman ajanı** — kaynaklar:")
            st.markdown(t["sources"])


def trace_to_dict(trace: Trace) -> dict:
    d = {"route": trace.decision.route.value, "reason": trace.decision.reason,
         "sources": "\n\n".join(
             f"**{h.source}**, s. {h.page} — benzerlik `{h.score:.2f}`\n\n> {preview(h.text)}"
             for h in trace.hits)}
    if trace.sql is not None:
        d.update(sql=trace.sql.sql, sql_error=trace.sql.error,
                 columns=trace.sql.columns, rows=[list(r) for r in trace.sql.rows])
    return d


if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("trace"):
            render_trace(m["trace"])

if question := st.chat_input("Dokümanlar veya şirket verileri hakkında bir soru sorun..."):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        trace_d = None
        if store.count() == 0:
            text = "Henüz doküman yok. Soldan PDF yükleyip indeksleyin."
            st.markdown(text)
        else:
            chat = OllamaChat(model=model)
            orch = Orchestrator(chat, RAGPipeline(store, chat, top_k=top_k),
                                SQLAgent(chat, settings.db_path))
            with st.status("Ajanlar çalışıyor...", expanded=False) as status:
                trace = orch.plan(question)
                status.update(label=f"Yönlendirme: {ROUTE_LABELS[trace.decision.route.value]}",
                              state="complete")
            text = st.write_stream(orch.answer_stream(trace))
            trace_d = trace_to_dict(trace)
            render_trace(trace_d)
    st.session_state.messages.append({"role": "assistant", "content": text, "trace": trace_d})
