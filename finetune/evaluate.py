"""Temel model ile ince ayarlı modeli doğrulama setinde karşılaştırır (Ollama üzerinden).

Ölçütler (örnek başına, sonra ortalama):
- Bilgi doğruluğu: beklenen kritik ifadelerin (rakam, terim) TAMAMI cevapta geçiyor mu?
- Atıf: cevap doğru kaynak dosyayı [dosya, s. X] biçiminde gösteriyor mu?
- Reddetme: kapsam dışı soruda "yer almıyor" diyor mu (uydurmuyor mu)?
- Format ihlali: kapsam içi soruyu yanlışlıkla reddediyor mu?

    python -m finetune.evaluate --models qwen2.5:1.5b sirket-asistan          # Ollama
    python -m finetune.evaluate --hf Qwen/Qwen2.5-1.5B-Instruct \
                                --adapter outputs/lora/adapter                  # Colab/GPU
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .build_dataset import load_jsonl, normalize

ROOT = Path(__file__).resolve().parent.parent
REFUSAL_PATTERNS = ("yer almıyor", "bulunmuyor", "bilgi yok", "bilgiye sahip değil")


def is_refusal(text: str) -> bool:
    t = normalize(text)
    return any(p in t for p in REFUSAL_PATTERNS)


def cites(text: str, source: str) -> bool:
    return bool(re.search(rf"\[\s*{re.escape(source)}\s*,\s*s\.\s*\d+\s*\]", text))


@dataclass
class Score:
    n_qa: int = 0
    n_refusal: int = 0
    facts_ok: int = 0
    citation_ok: int = 0
    refusal_ok: int = 0
    false_refusal: int = 0
    failures: list[dict] = field(default_factory=list)

    def add(self, example: dict, answer: str) -> None:
        meta = example["meta"]
        if meta["kind"] == "refusal":
            self.n_refusal += 1
            ok = is_refusal(answer)
            self.refusal_ok += ok
        else:
            self.n_qa += 1
            facts = all(normalize(f) in normalize(answer) for f in meta["facts"])
            cite = cites(answer, meta["source"])
            self.facts_ok += facts
            self.citation_ok += cite
            self.false_refusal += is_refusal(answer)
            ok = facts and cite
        if not ok:
            self.failures.append({"question": meta["question"], "answer": answer})

    def as_row(self) -> dict:
        pct = lambda a, b: round(100 * a / b, 1) if b else None
        return {"bilgi_dogrulugu_%": pct(self.facts_ok, self.n_qa),
                "atif_%": pct(self.citation_ok, self.n_qa),
                "reddetme_%": pct(self.refusal_ok, self.n_refusal),
                "yanlis_reddetme_%": pct(self.false_refusal, self.n_qa)}


class HFChat:
    """Hugging Face modeliyle üretim; adaptörlü modelde use_adapter=False → temel model."""

    def __init__(self, model, tokenizer, use_adapter: bool = True, max_new_tokens: int = 256):
        self.model, self.tokenizer = model, tokenizer
        self.use_adapter, self.max_new_tokens = use_adapter, max_new_tokens

    def generate(self, system: str, user: str, json_mode: bool = False) -> str:
        import contextlib

        import torch

        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        ids = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                                 return_tensors="pt", return_dict=True)
        ids = {k: v.to(self.model.device) for k, v in ids.items()}
        ctx = (self.model.disable_adapter() if not self.use_adapter
               and hasattr(self.model, "disable_adapter") else contextlib.nullcontext())
        with torch.no_grad(), ctx:
            out = self.model.generate(**ids, max_new_tokens=self.max_new_tokens, do_sample=False,
                                      pad_token_id=self.tokenizer.pad_token_id
                                      or self.tokenizer.eos_token_id)
        return self.tokenizer.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


def load_hf(base: str, adapter: str | None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(adapter or base)
    model = AutoModelForCausalLM.from_pretrained(
        base, torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="auto" if torch.cuda.is_available() else None)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
    return model.eval(), tokenizer


def evaluate(chat, examples: list[dict]) -> Score:
    score = Score()
    for ex in examples:
        system, user = ex["messages"][0]["content"], ex["messages"][1]["content"]
        score.add(ex, chat.generate(system, user))
    return score


def to_markdown(results: dict[str, dict]) -> str:
    cols = ["bilgi_dogrulugu_%", "atif_%", "reddetme_%", "yanlis_reddetme_%"]
    head = "| Model | Bilgi doğruluğu | Atıf | Kapsam dışı reddetme | Yanlış reddetme ↓ |"
    lines = [head, "|---|---|---|---|---|"]
    for model, row in results.items():
        lines.append(f"| {model} | " + " | ".join(f"%{row[c]}" if row[c] is not None else "–"
                                                  for c in cols) + " |")
    return "\n".join(lines)


def main() -> None:
    from rag.llm import OllamaChat

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--models", nargs="*", default=[], help="Ollama model adları")
    p.add_argument("--hf", help="Hugging Face temel model adı (Colab/GPU)")
    p.add_argument("--adapter", help="--hf ile: LoRA adaptörü; temel ve ince ayarlı karşılaştırılır")
    p.add_argument("--limit", type=int, default=0, help="İlk N örnek (hızlı deneme)")
    p.add_argument("--val", default=str(ROOT / "data" / "finetune" / "val.jsonl"))
    p.add_argument("--out", default=str(ROOT / "outputs" / "eval.md"))
    args = p.parse_args()

    examples = load_jsonl(Path(args.val))
    if args.limit:
        examples = examples[:args.limit]
    chats = {m: OllamaChat(model=m, temperature=0.0) for m in args.models}
    if args.hf:
        model, tok = load_hf(args.hf, args.adapter)
        name = args.hf.split("/")[-1]
        chats[f"{name} (temel)"] = HFChat(model, tok, use_adapter=False)
        if args.adapter:
            chats[f"{name} + LoRA"] = HFChat(model, tok, use_adapter=True)
    if not chats:
        p.error("--models veya --hf verin")
    results, details = {}, {}
    for name, chat in chats.items():
        score = evaluate(chat, examples)
        results[name], details[name] = score.as_row(), score.failures
        print(name, results[name])
    report = to_markdown(results)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(report + "\n", encoding="utf-8")
    Path(args.out).with_suffix(".failures.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()
