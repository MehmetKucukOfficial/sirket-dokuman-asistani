"""Orkestratör: yönlendirici → (doküman ajanı, SQL ajanı) → birleştirici."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from ..llm import ChatModel
from ..pipeline import NO_CONTEXT_ANSWER, RAGPipeline, format_context
from ..store import Hit
from .router import Route, RouteDecision, RouterAgent
from .sql_agent import SQLAgent, SQLResult

SYNTH_PROMPT = """[SYNTH] Sen bir şirketin iç asistanısın. Soruyu YALNIZCA verilen
DOKÜMAN BAĞLAMI ve VERİTABANI SONUCU ile cevapla.
Kurallar:
1. Politika/kural bilgisini dokümandan, kayıt/sayı bilgisini veritabanından al.
   Gerekirse ikisini birleştirerek hesapla ve hesabı kısaca göster.
2. Doküman bilgilerinin sonuna [dosya_adı, s. sayfa], veritabanı bilgilerinin sonuna
   [Veritabanı] yaz.
3. Bilgi yoksa uydurma; "Bu bilgi dokümanlarda yer almıyor." de.
4. Kullanıcının dilinde, kısa ve net cevap ver; gerekiyorsa tablo kullan."""


@dataclass
class Trace:
    question: str
    decision: RouteDecision
    hits: list[Hit] = field(default_factory=list)
    sql: SQLResult | None = None

    @property
    def has_context(self) -> bool:
        return bool(self.hits) or bool(self.sql and self.sql.ok and self.sql.rows)


def build_synth_prompt(trace: Trace) -> str:
    parts = []
    if trace.hits:
        parts.append("DOKÜMAN BAĞLAMI:\n" + format_context(trace.hits))
    if trace.sql is not None:
        parts.append(f"VERİTABANI SONUCU (sorgu: {trace.sql.sql}):\n{trace.sql.as_markdown()}")
    parts.append(f"SORU: {trace.question}\n\nCEVAP:")
    return "\n\n".join(parts)


class Orchestrator:
    def __init__(self, chat: ChatModel, docs: RAGPipeline, sql: SQLAgent):
        self.chat = chat
        self.docs = docs
        self.sql = sql
        self.router = RouterAgent(chat, sql.schema_summary())

    def plan(self, question: str) -> Trace:
        """Yönlendirir ve gerekli ajanları çalıştırır; cevabı henüz üretmez."""
        trace = Trace(question, self.router.decide(question))
        if trace.decision.route in (Route.DOCS, Route.BOTH):
            # Yönlendiricinin ürettiği arama ifadesi + orijinal soru; en iyi skorlar kalır
            queries = [q for q in (trace.decision.docs_query, question) if q]
            best: dict[tuple, Hit] = {}
            for q in queries:
                for h in self.docs.retrieve(q):
                    key = (h.source, h.page, h.text)
                    if key not in best or h.score > best[key].score:
                        best[key] = h
            trace.hits = sorted(best.values(), key=lambda h: h.score, reverse=True)[:self.docs.top_k]
        if trace.decision.route in (Route.SQL, Route.BOTH):
            trace.sql = self.sql.ask(question)
        return trace

    def answer_stream(self, trace: Trace) -> Iterator[str]:
        if not trace.has_context:
            return iter([NO_CONTEXT_ANSWER])
        return self.chat.stream(SYNTH_PROMPT, build_synth_prompt(trace))

    def ask(self, question: str) -> tuple[str, Trace]:
        trace = self.plan(question)
        return "".join(self.answer_stream(trace)).strip(), trace
