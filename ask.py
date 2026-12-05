"""Terminalden soru sorma (çoklu ajan: doküman + SQL).

Kullanım:
    python ask.py "Satış ekibinin kalan yıllık izinleri ne kadar?"
    python ask.py            # etkileşimli mod
"""
import sys

from rag.agents import Orchestrator, SQLAgent
from rag.config import settings
from rag.llm import OllamaChat, OllamaEmbedder
from rag.pipeline import RAGPipeline
from rag.store import VectorStore


def answer(orch: Orchestrator, q: str) -> None:
    trace = orch.plan(q)
    print(f"[Yönlendirme: {trace.decision.route.value}] {trace.decision.reason}")
    if trace.sql is not None:
        print(f"[SQL] {trace.sql.sql}" + (f"  → HATA: {trace.sql.error}" if trace.sql.error
                                         else f"  → {len(trace.sql.rows)} satır"))
    print()
    for token in orch.answer_stream(trace):
        print(token, end="", flush=True)
    print()
    if trace.hits:
        print("\nKaynaklar:")
        for h in trace.hits:
            print(f"  - {h.source}, s. {h.page} (benzerlik {h.score:.2f})")


def main() -> None:
    store = VectorStore(OllamaEmbedder(), settings.chroma_dir, settings.collection)
    if store.count() == 0:
        sys.exit("İndeks boş. Önce `python ingest.py` çalıştırın.")
    chat = OllamaChat()
    orch = Orchestrator(chat, RAGPipeline(store, chat, top_k=settings.top_k),
                        SQLAgent(chat, settings.db_path))

    if len(sys.argv) > 1:
        answer(orch, " ".join(sys.argv[1:]))
        return
    print("Şirket Doküman Asistanı — çıkmak için 'q'")
    while (q := input("\nSoru> ").strip()).lower() not in {"q", "quit", "exit"}:
        if q:
            answer(orch, q)


if __name__ == "__main__":
    main()
