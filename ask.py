"""Terminalden soru sorma.

Kullanım:
    python ask.py "Yıllık izin kaç gün?"
    python ask.py            # etkileşimli mod
"""
import sys

from rag.config import settings
from rag.llm import OllamaChat, OllamaEmbedder
from rag.pipeline import RAGPipeline
from rag.store import VectorStore


def answer(pipe: RAGPipeline, q: str) -> None:
    stream, hits = pipe.ask_stream(q)
    for token in stream:
        print(token, end="", flush=True)
    print()
    if hits:
        print("\nKaynaklar:")
        for h in hits:
            print(f"  - {h.source}, s. {h.page} (benzerlik {h.score:.2f})")


def main() -> None:
    store = VectorStore(OllamaEmbedder(), settings.chroma_dir, settings.collection)
    if store.count() == 0:
        sys.exit("İndeks boş. Önce `python ingest.py` çalıştırın.")
    pipe = RAGPipeline(store, OllamaChat(), top_k=settings.top_k)

    if len(sys.argv) > 1:
        answer(pipe, " ".join(sys.argv[1:]))
        return
    print("Şirket Doküman Asistanı — çıkmak için 'q'")
    while (q := input("\nSoru> ").strip()).lower() not in {"q", "quit", "exit"}:
        if q:
            answer(pipe, q)


if __name__ == "__main__":
    main()
