"""Yönlendirici ajan: soruyu doküman, veritabanı veya ikisine birden gönderir."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ..llm import ChatModel
from .jsonutil import parse_json


class Route(str, Enum):
    DOCS = "docs"
    SQL = "sql"
    BOTH = "both"


ROUTER_PROMPT = """[ROUTER] Sen bir yönlendirme ajanısın. Kullanıcının sorusunu cevaplamak için
hangi bilgi kaynağının gerektiğine karar ver:

- "docs": Şirket politikaları, prosedürler, kurallar, limitler (PDF dokümanları).
  Örn: "Yıllık izin kaç gün?", "Parola politikası nedir?"
- "sql": Çalışan, departman ve masraf KAYITLARI (sayma, toplama, listeleme, filtreleme).
  Örn: "Satış departmanında kaç kişi var?", "En yüksek masrafı kim yaptı?"
- "both": Kayıtların kurallarla karşılaştırılması / kurala göre yorumlanması gerekiyorsa.
  Örn: "Ahmet'in kalan izni ne kadar?", "Bekleyen masrafları kim onaylamalı?"

Veritabanı özeti:
{schema_summary}

"docs" veya "both" seçersen, dokümanlarda aranacak kişi adı içermeyen kısa bir arama
ifadesi de üret (ör. "Ahmet'in kalan izni?" → "yıllık izin hakkı kıdem iş günü").

Yalnızca şu JSON'u döndür:
{{"route": "docs|sql|both", "reason": "<kısa gerekçe>", "docs_query": "<arama ifadesi>"}}"""


@dataclass
class RouteDecision:
    route: Route
    reason: str
    docs_query: str = ""


class RouterAgent:
    def __init__(self, chat: ChatModel, schema_summary: str):
        self.chat = chat
        self.system = ROUTER_PROMPT.format(schema_summary=schema_summary)

    def decide(self, question: str) -> RouteDecision:
        try:
            data = parse_json(self.chat.generate(self.system, question, json_mode=True))
            return RouteDecision(Route(str(data["route"]).strip().lower()),
                                 str(data.get("reason", "")).strip(),
                                 str(data.get("docs_query") or "").strip())
        except (ValueError, KeyError, TypeError):
            # Model geçersiz çıktı verirse iki kaynağa da bak: cevap kaçırmaktan iyidir
            return RouteDecision(Route.BOTH, "Yönlendirme belirsiz; iki kaynak da kullanıldı.")
