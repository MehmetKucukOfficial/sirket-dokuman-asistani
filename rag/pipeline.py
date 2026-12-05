"""Retrieval + prompt + üretim: RAG akışının kalbi."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .llm import ChatModel
from .store import Hit, VectorStore

SYSTEM_PROMPT = """Sen bir şirketin iç dokümanlarına dayanarak çalışan yardımcı bir asistansın.
Kurallar:
1. YALNIZCA verilen BAĞLAM içindeki bilgilere dayanarak cevap ver.
2. Cevap bağlamda yoksa uydurma; "Bu bilgi dokümanlarda yer almıyor." de.
3. Kullandığın her bilginin sonuna kaynağını [dosya_adı, s. sayfa] biçiminde ekle.
4. Kullanıcı hangi dilde sorduysa o dilde, kısa ve net cevap ver."""

NO_CONTEXT_ANSWER = "Bu bilgi dokümanlarda yer almıyor."


@dataclass
class Answer:
    text: str
    hits: list[Hit]


def format_context(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[{i}] Kaynak: {h.source}, s. {h.page}\n{h.text}" for i, h in enumerate(hits, start=1)
    )


def build_user_prompt(question: str, hits: list[Hit]) -> str:
    return f"BAĞLAM:\n{format_context(hits)}\n\nSORU: {question}\n\nCEVAP:"


class RAGPipeline:
    def __init__(self, store: VectorStore, chat: ChatModel, top_k: int = 4,
                 min_score: float = 0.25):
        self.store = store
        self.chat = chat
        self.top_k = top_k
        self.min_score = min_score

    def retrieve(self, question: str) -> list[Hit]:
        hits = self.store.search(question, k=self.top_k)
        return [h for h in hits if h.score >= self.min_score]

    def ask(self, question: str) -> Answer:
        hits = self.retrieve(question)
        if not hits:
            return Answer(NO_CONTEXT_ANSWER, [])
        text = self.chat.generate(SYSTEM_PROMPT, build_user_prompt(question, hits))
        return Answer(text.strip(), hits)

    def ask_stream(self, question: str) -> tuple[Iterator[str], list[Hit]]:
        hits = self.retrieve(question)
        if not hits:
            return iter([NO_CONTEXT_ANSWER]), []
        return self.chat.stream(SYSTEM_PROMPT, build_user_prompt(question, hits)), hits
