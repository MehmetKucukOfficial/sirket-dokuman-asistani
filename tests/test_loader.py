import pytest

from rag.loader import Chunk, clean_text, load_directory, split_text
from tests.conftest import DOCS


def test_split_respects_size_and_overlap():
    text = " ".join(f"kelime{i}" for i in range(500))
    chunks = split_text(text, chunk_size=200, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    # ardışık parçalar örtüşmeli
    assert chunks[0][-20:].split()[-1] in chunks[1]


def test_split_short_and_empty():
    assert split_text("") == []
    assert split_text("kısa metin", 100, 10) == ["kısa metin"]


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, -1)])
def test_split_invalid_args(size, overlap):
    with pytest.raises(ValueError):
        split_text("abc", size, overlap)


def test_clean_text_joins_hyphenation():
    assert clean_text("bilgi-\ngüvenliği   politikası") == "bilgigüvenliği politikası"


def test_chunk_id_is_stable():
    a = Chunk("x", "a.pdf", 1, 0)
    b = Chunk("x", "a.pdf", 1, 0)
    assert a.id == b.id
    assert a.id != Chunk("y", "a.pdf", 1, 0).id


def test_load_sample_pdfs_keeps_turkish_and_pages():
    chunks = load_directory(DOCS)
    assert {c.source for c in chunks} == {
        "insan_kaynaklari_politikasi.pdf",
        "masraf_ve_seyahat_proseduru.pdf",
        "bilgi_guvenligi_politikasi.pdf",
    }
    assert any(c.page == 2 for c in chunks)
    assert any("Güvenliği" in c.text for c in chunks)
