import json
import sqlite3
from pathlib import Path

import pytest

from rag.agents import Orchestrator, Route, RouterAgent, SQLAgent, UnsafeSQLError, validate_sql
from rag.pipeline import NO_CONTEXT_ANSWER, RAGPipeline

DB = Path(__file__).resolve().parent.parent / "data" / "sirket.db"


class ScriptedChat:
    """Sistem promptundaki etikete göre ([ROUTER]/[SQL]/[SYNTH]) cevap veren sahte LLM."""

    def __init__(self, route="both", sqls=("SELECT 1",), docs_query=""):
        self.route = route
        self.docs_query = docs_query
        self.sqls = list(sqls)
        self.calls = []

    def generate(self, system, user, json_mode=False):
        self.calls.append((system[:8], user))
        if system.startswith("[ROUTER]"):
            if self.route not in {"docs", "sql", "both"}:
                return self.route  # ham çıktıyı olduğu gibi döndür (ayrıştırma testi)
            return json.dumps({"route": self.route, "reason": "test",
                               "docs_query": self.docs_query})
        if system.startswith("[SQL]"):
            return json.dumps({"sql": self.sqls.pop(0) if len(self.sqls) > 1 else self.sqls[0]})
        return "sentez"

    def stream(self, system, user):
        self.calls.append((system[:8], user))
        yield from ["sen", "tez"]


@pytest.fixture
def db_copy(tmp_path):
    target = tmp_path / "sirket.db"
    target.write_bytes(DB.read_bytes())
    return target


# --- SQL güvenliği ---------------------------------------------------------

@pytest.mark.parametrize("sql", [
    "SELECT * FROM calisanlar",
    "select ad_soyad from calisanlar;",
    "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
    "SELECT ad_soyad FROM calisanlar WHERE aciklama = 'drop table'",  # tırnak içi serbest
])
def test_validate_accepts_selects(sql):
    assert validate_sql(sql)


@pytest.mark.parametrize("sql", [
    "DROP TABLE calisanlar",
    "DELETE FROM masraflar",
    "SELECT 1; DROP TABLE calisanlar",
    "UPDATE calisanlar SET unvan='x'",
    "PRAGMA table_info(calisanlar)",
    "ATTACH DATABASE 'x.db' AS x",
    "WITH t AS (SELECT 1) DELETE FROM masraflar",
    "",
])
def test_validate_rejects_unsafe(sql):
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


def test_connection_is_read_only(db_copy):
    agent = SQLAgent(ScriptedChat(), db_copy)
    with pytest.raises(sqlite3.OperationalError):
        with agent._connect() as con:
            con.execute("DELETE FROM masraflar")


def test_unsafe_sql_is_not_executed(db_copy):
    agent = SQLAgent(ScriptedChat(sqls=["DELETE FROM masraflar"]), db_copy)
    result = agent.ask("masrafları sil")
    assert not result.ok and "SELECT" in result.error
    with sqlite3.connect(db_copy) as con:
        assert con.execute("SELECT COUNT(*) FROM masraflar").fetchone()[0] == 22


# --- SQL ajanı -------------------------------------------------------------

def test_sql_agent_runs_query(db_copy):
    sql = ("SELECT d.ad AS departman, COUNT(*) AS kisi FROM calisanlar c "
           "JOIN departmanlar d ON d.id = c.departman_id GROUP BY d.ad ORDER BY d.ad")
    result = SQLAgent(ScriptedChat(sqls=[sql]), db_copy).ask("Departman başına kaç kişi var?")
    assert result.ok
    assert result.columns == ["departman", "kisi"]
    assert dict(result.rows) == {"Finans": 3, "Satış": 3, "Yazılım": 4, "İnsan Kaynakları": 2}
    assert "| departman | kisi |" in result.as_markdown()


def test_sql_agent_self_corrects(db_copy):
    chat = ScriptedChat(sqls=["SELECT olmayan_sutun FROM calisanlar",
                              "SELECT COUNT(*) AS n FROM calisanlar"])
    result = SQLAgent(chat, db_copy).ask("Kaç çalışan var?")
    assert result.ok and result.rows == [(12,)]
    sql_calls = [u for s, u in chat.calls if s.startswith("[SQL]")]
    assert len(sql_calls) == 2 and "no such column" in sql_calls[1]


def test_sql_agent_row_limit(db_copy):
    result = SQLAgent(ScriptedChat(sqls=["SELECT * FROM masraflar"]), db_copy, max_rows=5).ask("x")
    assert len(result.rows) == 5 and result.truncated


def test_schema_summary(db_copy):
    summary = SQLAgent(ScriptedChat(), db_copy).schema_summary()
    assert "calisanlar(" in summary and "masraflar(" in summary and "ise_giris_tarihi" in summary


# --- Yönlendirici ----------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ('{"route": "sql", "reason": "kayıt"}', Route.SQL),
    ('```json\n{"route": "DOCS"}\n```', Route.DOCS),
    ("bozuk", Route.BOTH),
    ('{"route": "bilinmeyen"}', Route.BOTH),
])
def test_router_parsing(raw, expected):
    assert RouterAgent(ScriptedChat(route=raw), "şema").decide("soru").route == expected


# --- Orkestratör -----------------------------------------------------------

def make_orch(store, db_copy, chat):
    return Orchestrator(chat, RAGPipeline(store, chat, top_k=3), SQLAgent(chat, db_copy))


def test_orchestrator_docs_only_skips_sql(store, db_copy):
    chat = ScriptedChat(route="docs")
    answer, trace = make_orch(store, db_copy, chat).ask("Yıllık izin kaç iş günü?")
    assert answer == "sentez" and trace.hits and trace.sql is None
    assert not any(s.startswith("[SQL]") for s, _ in chat.calls)


def test_orchestrator_sql_only_skips_docs(store, db_copy):
    chat = ScriptedChat(route="sql", sqls=["SELECT COUNT(*) AS n FROM calisanlar"])
    answer, trace = make_orch(store, db_copy, chat).ask("Kaç çalışan var?")
    assert trace.hits == [] and trace.sql.rows == [(12,)]
    synth_prompt = chat.calls[-1][1]
    assert "VERİTABANI SONUCU" in synth_prompt and "DOKÜMAN BAĞLAMI" not in synth_prompt


def test_orchestrator_both_combines_sources(store, db_copy):
    sql = ("SELECT ad_soyad, ise_giris_tarihi, kullanilan_izin_2026 FROM calisanlar "
           "WHERE ad_soyad LIKE '%Ayşe%'")
    chat = ScriptedChat(route="both", sqls=[sql], docs_query="yıllık izin kıdem iş günü")
    answer, trace = make_orch(store, db_copy, chat).ask("Ayşe Demir'in yıllık izin hakkı ve kalan izni?")
    synth_prompt = chat.calls[-1][1]
    assert "DOKÜMAN BAĞLAMI" in synth_prompt and "Ayşe Demir" in synth_prompt
    assert "insan_kaynaklari_politikasi.pdf" in synth_prompt
    assert answer == "sentez"


def test_router_docs_query_parsed():
    raw = '{"route": "both", "reason": "r", "docs_query": "yıllık izin"}'
    assert RouterAgent(ScriptedChat(route=raw), "şema").decide("x").docs_query == "yıllık izin"


def test_orchestrator_no_context_skips_llm(store, db_copy):
    chat = ScriptedChat(route="sql", sqls=["SELECT * FROM calisanlar WHERE 1=0"])
    answer, trace = make_orch(store, db_copy, chat).ask("Hiç olmayan kayıt")
    assert answer == NO_CONTEXT_ANSWER
    assert not any(s.startswith("[SYNTH]") for s, _ in chat.calls)
