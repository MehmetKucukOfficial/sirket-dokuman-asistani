import json
import random

import pytest

from finetune.build_dataset import (build_examples, generate_synthetic, load_jsonl, normalize,
                                    split_by_group)
from finetune.evaluate import Score, cites, evaluate, is_refusal, to_markdown
from finetune.seed_data import OUT_OF_SCOPE, QA
from rag.loader import load_directory
from rag.pipeline import NO_CONTEXT_ANSWER, SYSTEM_PROMPT
from tests.conftest import DOCS


@pytest.fixture(scope="module")
def chunks():
    return load_directory(DOCS, chunk_size=800, overlap=150)


@pytest.fixture(scope="module")
def examples(chunks):
    return build_examples(chunks, random.Random(0))


# --- Veri seti -------------------------------------------------------------

def test_seed_facts_are_grounded_in_pdfs(chunks):
    """Tohum verideki her kritik bilgi, belirtilen PDF sayfasında gerçekten geçmeli."""
    for qa in QA:
        page = normalize(" ".join(c.text for c in chunks
                                  if c.source == qa["source"] and c.page == qa["page"]))
        for fact in qa["facts"]:
            assert normalize(fact) in page, f"{qa['id']}: '{fact}' sayfada yok"
            assert normalize(fact) in normalize(qa["answer"]), f"{qa['id']}: cevapta yok"


def test_normalize_turkish_and_numbers():
    assert normalize("İK Portalı") == "ik portalı"
    assert normalize("2.500 TL") == normalize("2500 tl")
    assert normalize("09:00") == "09:00"


def test_examples_match_runtime_prompt_format(examples):
    total_variants = sum(len(q["variants"]) for q in QA)
    assert len(examples) == total_variants + len(OUT_OF_SCOPE)
    for ex in examples:
        roles = [m["role"] for m in ex["messages"]]
        assert roles == ["system", "user", "assistant"]
        assert ex["messages"][0]["content"] == SYSTEM_PROMPT
        assert ex["messages"][1]["content"].startswith("BAĞLAM:")
        assert "SORU:" in ex["messages"][1]["content"]


def test_qa_context_contains_answer_and_citation(examples):
    for ex in (e for e in examples if e["meta"]["kind"] == "qa"):
        user, answer = ex["messages"][1]["content"], ex["messages"][2]["content"]
        for fact in ex["meta"]["facts"]:
            assert normalize(fact) in normalize(user)  # cevap bağlamda var
        assert cites(answer, ex["meta"]["source"])  # cevap kaynak gösteriyor
        assert "{" not in answer  # şablon yer tutucusu kalmamış


def test_refusals(examples):
    refusals = [e for e in examples if e["meta"]["kind"] == "refusal"]
    assert len(refusals) == len(OUT_OF_SCOPE)
    assert all(e["messages"][2]["content"] == NO_CONTEXT_ANSWER for e in refusals)


def test_split_has_no_group_leakage(examples):
    train, val = split_by_group(examples, 0.2, random.Random(1))
    assert len(train) + len(val) == len(examples)
    assert not {e["meta"]["group"] for e in train} & {e["meta"]["group"] for e in val}
    assert any(e["meta"]["kind"] == "refusal" for e in val)


def test_committed_dataset_is_valid():
    from finetune.build_dataset import OUT
    train, val = load_jsonl(OUT / "train.jsonl"), load_jsonl(OUT / "val.jsonl")
    assert len(train) > 40 and len(val) > 5
    assert not {e["meta"]["group"] for e in train} & {e["meta"]["group"] for e in val}


class GenChat:
    def __init__(self, outputs):
        self.outputs = list(outputs)

    def generate(self, system, user, json_mode=False):
        return self.outputs.pop(0) if self.outputs else "{}"


def test_synthetic_generation_filters_hallucinations(chunks):
    ik = [c for c in chunks if c.source == "insan_kaynaklari_politikasi.pdf"]
    good = json.dumps({"question": "Babalık izni?", "answer": "10 gün.", "fact": "10 gün"})
    bad = json.dumps({"question": "Doğum izni?", "answer": "16 hafta.", "fact": "16 hafta"})
    dup = good
    out = generate_synthetic(ik, GenChat([bad, "bozuk", good, dup]), n=5, rng=random.Random(0))
    assert [e["meta"]["question"] for e in out] == ["Babalık izni?"]
    assert out[0]["messages"][2]["content"].endswith("s. 2]")


# --- Değerlendirme ---------------------------------------------------------

def test_refusal_and_citation_detection():
    assert is_refusal("Bu bilgi dokümanlarda yer almıyor.")
    assert not is_refusal("Yıllık izin 14 iş günüdür.")
    assert cites("... [insan_kaynaklari_politikasi.pdf, s. 2]", "insan_kaynaklari_politikasi.pdf")
    assert not cites("... (insan kaynakları)", "insan_kaynaklari_politikasi.pdf")


class EchoChat:
    """Referans cevabı döndüren 'mükemmel' model ve hep reddeden 'kötü' model."""

    def __init__(self, examples, perfect=True):
        self.map = {e["messages"][1]["content"]: e["messages"][2]["content"] for e in examples}
        self.perfect = perfect

    def generate(self, system, user, json_mode=False):
        return self.map[user] if self.perfect else NO_CONTEXT_ANSWER


def test_evaluate_scores(examples):
    sample = examples[:6] + [e for e in examples if e["meta"]["kind"] == "refusal"][:2]
    best = evaluate(EchoChat(sample), sample).as_row()
    worst = evaluate(EchoChat(sample, perfect=False), sample).as_row()
    assert best == {"bilgi_dogrulugu_%": 100.0, "atif_%": 100.0, "reddetme_%": 100.0,
                    "yanlis_reddetme_%": 0.0}
    assert worst["bilgi_dogrulugu_%"] == 0.0 and worst["yanlis_reddetme_%"] == 100.0
    table = to_markdown({"iyi": best, "kötü": worst})
    assert "| iyi | %100.0 |" in table


# --- Eğitim (torch varsa: CI'da ayrı iş) -----------------------------------

def test_label_masking_and_smoke_training(tmp_path, examples):
    pytest.importorskip("torch")
    pytest.importorskip("peft")
    from finetune.train_lora import make_smoke_model_and_tokenizer, parse_args, tokenize_example, train

    texts = [m["content"] for e in examples for m in e["messages"]]
    _, tok = make_smoke_model_and_tokenizer(texts)
    ex = examples[0]
    row = tokenize_example(ex, tok, max_len=4096)
    masked = sum(1 for l in row["labels"] if l == -100)
    target = [t for t in row["labels"] if t != -100]
    assert 0 < masked < len(row["labels"])
    assert tok.decode(target).strip().startswith(ex["messages"][2]["content"][:20])

    small = tokenize_example(ex, tok, max_len=60)  # kırpma: cevap korunur
    assert len(small["input_ids"]) <= 60 and [t for t in small["labels"] if t != -100] == target

    adapter = train(parse_args(["--smoke-test", "--out", str(tmp_path)]))
    assert (adapter / "adapter_model.safetensors").exists()
    metrics = json.loads((tmp_path / "metrics.json").read_text())
    assert metrics["train_loss"] > 0 and "eval_loss" in metrics


def test_merge_export(tmp_path, examples):
    pytest.importorskip("peft")
    from finetune.merge_export import merge
    from finetune.train_lora import make_smoke_model_and_tokenizer, parse_args, train

    adapter = train(parse_args(["--smoke-test", "--out", str(tmp_path / "lora")]))
    texts = [m["content"] for e in examples for m in e["messages"]]
    base, tok = make_smoke_model_and_tokenizer(texts)
    out = merge(base, adapter, tmp_path / "merged", tokenizer=tok)
    assert (out / "model.safetensors").exists() and (out / "Modelfile").exists()
    assert "SYSTEM" in (out / "Modelfile").read_text()


def test_hf_chat_with_and_without_adapter(tmp_path, examples):
    pytest.importorskip("peft")
    from peft import PeftModel

    from finetune.evaluate import HFChat
    from finetune.train_lora import make_smoke_model_and_tokenizer, parse_args, train

    adapter = train(parse_args(["--smoke-test", "--out", str(tmp_path)]))
    texts = [m["content"] for e in examples for m in e["messages"]]
    base, tok = make_smoke_model_and_tokenizer(texts)
    model = PeftModel.from_pretrained(base, str(adapter)).eval()
    for use in (True, False):
        out = HFChat(model, tok, use_adapter=use, max_new_tokens=5).generate("sistem", "soru")
        assert isinstance(out, str)
    score = evaluate(HFChat(model, tok, max_new_tokens=5), examples[:2])
    assert score.n_qa == 2
