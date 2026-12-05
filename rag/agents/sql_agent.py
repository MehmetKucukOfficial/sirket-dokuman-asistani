"""SQL ajanı: doğal dil sorusunu salt-okunur SQL sorgusuna çevirip çalıştırır."""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from ..llm import ChatModel
from .jsonutil import parse_json

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|"
    r"reindex|truncate|grant|revoke|exec|execute|merge|upsert)\b",
    re.IGNORECASE,
)

SQL_PROMPT = """[SQL] Sen bir SQLite uzmanısın. Kullanıcının sorusunu cevaplayan TEK bir
SELECT sorgusu yaz.

Şema:
{schema}

Kurallar:
- Yalnızca SELECT (veya WITH ... SELECT). Veri değiştiren komut YASAK.
- Sadece şemadaki tablo ve sütunları kullan; isimleri JOIN ile getir, id gösterme.
- Bugünün tarihi: date('now'). Kıdem yılı için:
  CAST((julianday('now') - julianday(ise_giris_tarihi)) / 365.25 AS INTEGER)
- Metin eşleştirmede LIKE kullan (ör. ad_soyad LIKE '%Ahmet%').
- Sütunlara anlaşılır Türkçe takma adlar ver (AS).

Yalnızca şu JSON'u döndür: {{"sql": "<sorgu>"}}"""


class UnsafeSQLError(ValueError):
    pass


def validate_sql(sql: str) -> str:
    """Sorgunun tek ve salt-okunur bir SELECT olduğunu doğrular; temizlenmiş halini döndürür."""
    cleaned = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL).strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQLError("Boş sorgu")
    if ";" in cleaned:
        raise UnsafeSQLError("Birden fazla komut çalıştırılamaz")
    if not re.match(r"^(select|with)\b", cleaned, re.IGNORECASE):
        raise UnsafeSQLError("Yalnızca SELECT sorgularına izin verilir")
    # Tırnak içindeki metinleri yok sayarak yasaklı anahtar kelime ara
    without_strings = re.sub(r"'(?:[^']|'')*'", "''", cleaned)
    if m := FORBIDDEN.search(without_strings):
        raise UnsafeSQLError(f"Yasaklı komut: {m.group(0).upper()}")
    return cleaned


@dataclass
class SQLResult:
    sql: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    error: str = ""
    truncated: bool = False

    @property
    def ok(self) -> bool:
        return not self.error

    def as_markdown(self, max_rows: int = 50) -> str:
        if not self.ok:
            return f"(Sorgu hatası: {self.error})"
        if not self.rows:
            return "(Sorgu sonuç döndürmedi)"
        head = "| " + " | ".join(self.columns) + " |"
        sep = "|" + "---|" * len(self.columns)
        body = ["| " + " | ".join("" if v is None else str(v) for v in r) + " |"
                for r in self.rows[:max_rows]]
        return "\n".join([head, sep, *body])


class SQLAgent:
    def __init__(self, chat: ChatModel, db_path: str | Path, max_rows: int = 100,
                 max_attempts: int = 2):
        self.chat = chat
        self.db_path = Path(db_path)
        self.max_rows = max_rows
        self.max_attempts = max_attempts
        self.schema = self._read_schema()

    def _connect(self) -> sqlite3.Connection:
        # Salt-okunur bağlantı: doğrulayıcı bir şeyi kaçırsa bile veri değiştirilemez
        return sqlite3.connect(f"file:{self.db_path.resolve()}?mode=ro", uri=True)

    def _read_schema(self) -> str:
        with self._connect() as con:
            rows = con.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL").fetchall()
        return "\n".join(r[0].strip() + ";" for r in rows)

    def schema_summary(self) -> str:
        with self._connect() as con:
            tables = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            parts = []
            for t in tables:
                cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
                parts.append(f"- {t}({', '.join(cols)})")
        return "\n".join(parts)

    def execute(self, sql: str) -> SQLResult:
        try:
            safe = validate_sql(sql)
        except UnsafeSQLError as e:
            return SQLResult(sql=sql, error=str(e))
        try:
            with self._connect() as con:
                cur = con.execute(safe)
                rows = cur.fetchmany(self.max_rows + 1)
                cols = [d[0] for d in cur.description or []]
        except sqlite3.Error as e:
            return SQLResult(sql=safe, error=str(e))
        return SQLResult(sql=safe, columns=cols, rows=rows[:self.max_rows],
                         truncated=len(rows) > self.max_rows)

    def ask(self, question: str) -> SQLResult:
        system = SQL_PROMPT.format(schema=self.schema)
        user = f"SORU: {question}"
        result = SQLResult(error="Sorgu üretilemedi")
        for _ in range(self.max_attempts):
            try:
                sql = str(parse_json(self.chat.generate(system, user, json_mode=True))["sql"])
            except (ValueError, KeyError, TypeError) as e:
                result = SQLResult(error=f"Geçersiz model çıktısı: {e}")
                continue
            result = self.execute(sql)
            if result.ok:
                return result
            # Hatayı modele geri besleyip bir kez daha dene (self-correction)
            user = (f"SORU: {question}\n\nÖnceki sorgun:\n{sql}\n\nHata: {result.error}\n"
                    "Hatayı düzelterek yeni sorguyu yaz.")
        return result
