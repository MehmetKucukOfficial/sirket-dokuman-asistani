"""Tohum verisinden RAG biçiminde talimat (instruction) veri seti üretir.

Her örnek, uygulamanın çalışma anında kullandığı prompt'un aynısıdır:
    system = SYSTEM_PROMPT, user = BAĞLAM (doğru parça + yanıltıcı parçalar) + SORU
    assistant = kaynak gösteren cevap  |  kapsam dışıysa "Bu bilgi dokümanlarda yer almıyor."
Böylece model hem alan bilgisini hem de atıf/reddetme davranışını öğrenir.

Kullanım:
    python -m finetune.build_dataset                       # data/finetune/{train,val}.jsonl
    python -m finetune.build_dataset --generate 40         # + Ollama ile sentetik örnek
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

from rag.loader import Chunk, load_directory
from rag.pipeline import NO_CONTEXT_ANSWER, SYSTEM_PROMPT, build_user_prompt
from rag.store import Hit

from .seed_data import OUT_OF_SCOPE, QA

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "docs"
OUT = ROOT / "data" / "finetune"
SOURCES = {"IK": "insan_kaynaklari_politikasi.pdf", "MASRAF": "masraf_ve_seyahat_proseduru.pdf",
           "GUV": "bilgi_guvenligi_politikasi.pdf"}


def normalize(text: str) -> str:
    """Karşılaştırma için: küçük harf (Türkçe İ/I dahil), binlik ayırıcı ve boşluk farkı yok."""
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def page_chunks(chunks: list[Chunk], source: str, page: int) -> list[Chunk]:
    return [c for c in chunks if c.source == source and c.page == page]


def as_hits(chunks: list[Chunk]) -> list[Hit]:
    return [Hit(text=c.text, source=c.source, page=c.page, score=1.0) for c in chunks]


def make_example(question: str, context: list[Chunk], answer: str, *, kind: str, group: str,
                 facts: list[str], source: str = "") -> dict:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(question, as_hits(context))},
            {"role": "assistant", "content": answer},
        ],
        "meta": {"kind": kind, "group": group, "question": question, "facts": facts,
                 "source": source},
    }


def build_examples(chunks: list[Chunk], rng: random.Random, distractors: int = 1) -> list[dict]:
    examples = []
    for qa in QA:
        gold = page_chunks(chunks, qa["source"], qa["page"])
        if not gold:
            raise ValueError(f"{qa['id']}: {qa['source']} s.{qa['page']} bulunamadı")
        others = [c for c in chunks if c.source != qa["source"]]
        answer = qa["answer"].format(**SOURCES)
        for question in qa["variants"]:
            # Doğru parçanın yeri karışık olsun: model sıraya değil içeriğe bakmayı öğrensin
            context = gold + rng.sample(others, k=min(distractors, len(others)))
            rng.shuffle(context)
            examples.append(make_example(question, context, answer, kind="qa", group=qa["id"],
                                         facts=qa["facts"], source=qa["source"]))
    for i, question in enumerate(OUT_OF_SCOPE):
        # Alakasız ama gerçek parçalar: "bağlam var ama cevap yok" durumunda reddetme
        context = rng.sample(chunks, k=min(2, len(chunks)))
        examples.append(make_example(question, context, NO_CONTEXT_ANSWER, kind="refusal",
                                     group=f"oos-{i}", facts=[]))
    return examples


def split_by_group(examples: list[dict], val_ratio: float, rng: random.Random):
    """Aynı bilginin farklı soruluşları aynı tarafta kalır → doğrulamada sızıntı olmaz."""
    groups = sorted({e["meta"]["group"] for e in examples})
    rng.shuffle(groups)
    qa_groups = [g for g in groups if not g.startswith("oos-")]
    oos_groups = [g for g in groups if g.startswith("oos-")]
    val = set(qa_groups[:max(1, round(len(qa_groups) * val_ratio))])
    val |= set(oos_groups[:max(1, round(len(oos_groups) * val_ratio))])
    train = [e for e in examples if e["meta"]["group"] not in val]
    valid = [e for e in examples if e["meta"]["group"] in val]
    return train, valid


# --- İsteğe bağlı: Ollama ile sentetik veri ---------------------------------

GEN_PROMPT = """Aşağıdaki şirket doküman parçasından, cevabı parçada AÇIKÇA geçen tek bir soru
ve kısa bir cevap üret. Cevap parçadaki bir sayı veya terimi aynen içersin.
Yalnızca şu JSON'u döndür: {"question": "...", "answer": "...", "fact": "<cevaptaki kritik ifade>"}"""


def generate_synthetic(chunks: list[Chunk], chat, n: int, rng: random.Random) -> list[dict]:
    """Yerel LLM ile parçalardan soru-cevap üretir; parçada geçmeyen 'fact' içerenleri eler."""
    from rag.agents.jsonutil import parse_json

    out, seen = [], set()
    for chunk in (rng.choice(chunks) for _ in range(n * 3)):
        if len(out) >= n:
            break
        try:
            data = parse_json(chat.generate(GEN_PROMPT, chunk.text, json_mode=True))
            q, a, fact = (str(data[k]).strip() for k in ("question", "answer", "fact"))
        except (ValueError, KeyError, TypeError):
            continue
        key = normalize(q)
        if not q or key in seen or normalize(fact) not in normalize(chunk.text) \
                or normalize(fact) not in normalize(a):
            continue  # halüsinasyon filtresi: bilgi kaynakta ve cevapta birebir geçmeli
        seen.add(key)
        answer = f"{a} [{chunk.source}, s. {chunk.page}]"
        others = [c for c in chunks if c.source != chunk.source]
        context = [chunk] + rng.sample(others, k=min(1, len(others)))
        rng.shuffle(context)
        group = "syn-" + hashlib.sha1(key.encode()).hexdigest()[:8]
        out.append(make_example(q, context, answer, kind="qa", group=group, facts=[fact],
                                source=chunk.source))
    return out


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--docs", default=str(DOCS))
    p.add_argument("--out", default=str(OUT))
    p.add_argument("--val-ratio", type=float, default=0.2)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--generate", type=int, default=0, help="Ollama ile üretilecek sentetik örnek")
    args = p.parse_args()

    rng = random.Random(args.seed)
    chunks = load_directory(args.docs, chunk_size=800, overlap=150)
    examples = build_examples(chunks, rng)
    if args.generate:
        from rag.llm import OllamaChat
        examples += generate_synthetic(chunks, OllamaChat(), args.generate, rng)
    train, val = split_by_group(examples, args.val_ratio, rng)
    write_jsonl(Path(args.out) / "train.jsonl", train)
    write_jsonl(Path(args.out) / "val.jsonl", val)
    kinds = lambda rows: {k: sum(r["meta"]["kind"] == k for r in rows) for k in ("qa", "refusal")}
    print(f"train: {len(train)} {kinds(train)}  val: {len(val)} {kinds(val)}  → {args.out}")


if __name__ == "__main__":
    main()
