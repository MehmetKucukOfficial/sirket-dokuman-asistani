from rag.pipeline import NO_CONTEXT_ANSWER, RAGPipeline, build_user_prompt
from rag.store import Hit, VectorStore
from tests.conftest import FakeEmbedder


def test_search_finds_right_document(store):
    hits = store.search("Yıllık izin kaç iş günü?", k=1)
    assert hits[0].source == "insan_kaynaklari_politikasi.pdf"
    assert hits[0].page == 2

    hits = store.search("Parolalar kaç karakter olmalı?", k=1)
    assert hits[0].source == "bilgi_guvenligi_politikasi.pdf"


def test_reindex_is_idempotent(store):
    before = store.count()
    from rag.loader import load_directory
    from tests.conftest import DOCS
    store.add(load_directory(DOCS, chunk_size=400, overlap=80))
    assert store.count() == before


def test_delete_source(store):
    store.delete_source("bilgi_guvenligi_politikasi.pdf")
    assert "bilgi_guvenligi_politikasi.pdf" not in store.sources()


def test_prompt_contains_context_and_citations():
    hits = [Hit("İzin 14 gündür.", "ik.pdf", 2, 0.9)]
    prompt = build_user_prompt("İzin kaç gün?", hits)
    assert "ik.pdf, s. 2" in prompt and "İzin 14 gündür." in prompt and "İzin kaç gün?" in prompt


def test_ask_uses_retrieved_context(store, chat):
    ans = RAGPipeline(store, chat, top_k=2).ask("Masraf beyanı kaç gün içinde yapılmalı?")
    assert ans.text == "sahte cevap"
    assert ans.hits and ans.hits[0].source == "masraf_ve_seyahat_proseduru.pdf"
    assert "30 gün" in chat.last_user


def test_empty_index_does_not_call_llm(chat):
    empty = VectorStore(FakeEmbedder(), persist_dir=None, collection="bos")
    empty.reset()
    ans = RAGPipeline(empty, chat).ask("herhangi bir şey")
    assert ans.text == NO_CONTEXT_ANSWER and chat.last_user is None


def test_irrelevant_question_is_filtered(store, chat):
    ans = RAGPipeline(store, chat, min_score=0.99).ask("Kuantum fiziği nedir?")
    assert ans.text == NO_CONTEXT_ANSWER and ans.hits == []


def test_stream(store, chat):
    stream, hits = RAGPipeline(store, chat).ask_stream("Çok faktörlü doğrulama zorunlu mu?")
    assert "".join(stream) == "sahte cevap" and hits
