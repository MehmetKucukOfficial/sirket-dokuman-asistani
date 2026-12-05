"""LoRA ile denetimli ince ayar (SFT).

- Sohbet şablonu (chat template) modelin kendi şablonudur → Ollama'daki kullanım ile birebir.
- Kayıp (loss) YALNIZCA asistan cevabı üzerinden hesaplanır; prompt/bağlam maskelenir.
- GPU varsa fp16/bf16, istenirse 4-bit (QLoRA) yükleme.

Kullanım (Colab T4 GPU önerilir):
    python -m finetune.train_lora --base Qwen/Qwen2.5-1.5B-Instruct --out outputs/lora
    python -m finetune.train_lora --smoke-test      # indirme yok: minik rastgele modelle CPU testi
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer,
                          TrainingArguments)

from .build_dataset import load_jsonl

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "finetune"


def tokenize_example(example: dict, tokenizer, max_len: int) -> dict:
    """input_ids + labels; labels'ta prompt kısmı -100 (kayba katılmaz)."""
    messages = example["messages"]
    prompt_ids = tokenizer.apply_chat_template(messages[:-1], tokenize=True,
                                               add_generation_prompt=True)
    full_ids = tokenizer.apply_chat_template(messages, tokenize=True)
    if hasattr(prompt_ids, "input_ids"):  # bazı sürümler BatchEncoding döndürür
        prompt_ids, full_ids = prompt_ids["input_ids"], full_ids["input_ids"]
    prompt_ids, full_ids = list(prompt_ids), list(full_ids)
    if full_ids[:len(prompt_ids)] != prompt_ids:
        raise ValueError("Sohbet şablonu prompt'u önek olarak üretmiyor; maskeleme yapılamaz")
    if tokenizer.eos_token_id is not None and full_ids[-1] != tokenizer.eos_token_id:
        full_ids.append(tokenizer.eos_token_id)
    if len(full_ids) > max_len:
        # Bağlam soldan kırpılır; cevap her zaman korunur
        cut = len(full_ids) - max_len
        if cut >= len(prompt_ids):
            raise ValueError("max_len cevabı bile sığdırmıyor")
        full_ids, prompt_len = full_ids[cut:], len(prompt_ids) - cut
    else:
        prompt_len = len(prompt_ids)
    labels = [-100] * prompt_len + full_ids[prompt_len:]
    return {"input_ids": full_ids, "attention_mask": [1] * len(full_ids), "labels": labels}


class ListDataset(torch.utils.data.Dataset):
    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


def make_smoke_model_and_tokenizer(texts: list[str]):
    """İnternetsiz test için: veriden eğitilen BPE tokenizer + minik rastgele Llama."""
    from tokenizers import Tokenizer, models, pre_tokenizers, trainers
    from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

    specials = ["<pad>", "<s>", "</s>", "<|im_start|>", "<|im_end|>"]
    tok = Tokenizer(models.BPE(unk_token=None))
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.train_from_iterator(texts, trainers.BpeTrainer(vocab_size=600, special_tokens=specials,
                            initial_alphabet=pre_tokenizers.ByteLevel.alphabet()))
    from tokenizers import decoders
    tok.decoder = decoders.ByteLevel()
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<pad>", bos_token="<s>",
                                        eos_token="<|im_end|>")
    tokenizer.chat_template = (
        "{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n"
        "{% endfor %}{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}")
    config = LlamaConfig(vocab_size=len(tokenizer), hidden_size=64, intermediate_size=128,
                         num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=4,
                         max_position_embeddings=4096, pad_token_id=tokenizer.pad_token_id,
                         eos_token_id=tokenizer.eos_token_id)
    return LlamaForCausalLM(config), tokenizer


def load_model_and_tokenizer(base: str, load_4bit: bool):
    tokenizer = AutoTokenizer.from_pretrained(base)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    kwargs = {}
    if torch.cuda.is_available():
        kwargs["torch_dtype"] = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        kwargs["device_map"] = "auto"
    if load_4bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=kwargs.get("torch_dtype", torch.float16))
    model = AutoModelForCausalLM.from_pretrained(base, **kwargs)
    if load_4bit:
        from peft import prepare_model_for_kbit_training
        model = prepare_model_for_kbit_training(model)
    return model, tokenizer


def train(args) -> Path:
    train_rows, val_rows = load_jsonl(args.train), load_jsonl(args.val)
    if args.smoke_test:
        texts = [m["content"] for r in train_rows for m in r["messages"]]
        model, tokenizer = make_smoke_model_and_tokenizer(texts)
        target_modules = ["q_proj", "v_proj"]
    else:
        model, tokenizer = load_model_and_tokenizer(args.base, args.load_4bit)
        target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                          "gate_proj", "up_proj", "down_proj"]

    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=target_modules))
    # fp16 temel model + AMP: eğitilen LoRA ağırlıkları fp32 olmalı (aksi halde GradScaler hatası)
    for param in model.parameters():
        if param.requires_grad:
            param.data = param.data.float()
    model.print_trainable_parameters()

    tok = lambda rows: ListDataset([tokenize_example(r, tokenizer, args.max_len) for r in rows])
    train_ds, val_ds = tok(train_rows), tok(val_rows)

    out = Path(args.out)
    # transformers 5.x'te warmup_ratio kaldırıldı; warmup_steps < 1 oran olarak yorumlanır
    import inspect
    warmup = ({"warmup_ratio": 0.05} if "warmup_ratio" in
              inspect.signature(TrainingArguments.__init__).parameters else {"warmup_steps": 0.05})
    targs = TrainingArguments(
        **warmup,
        output_dir=str(out / "checkpoints"),
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        logging_steps=1 if args.smoke_test else 5,
        eval_strategy="epoch" if args.max_steps < 0 else "no",
        save_strategy="no",
        report_to=[],
        fp16=torch.cuda.is_available() and not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_available() and torch.cuda.is_bf16_supported(),
        use_cpu=not torch.cuda.is_available(),
        seed=args.seed,
    )
    trainer = Trainer(model=model, args=targs, train_dataset=train_ds, eval_dataset=val_ds,
                      data_collator=DataCollatorForSeq2Seq(tokenizer, padding=True,
                                                           label_pad_token_id=-100))
    result = trainer.train()
    metrics = {"train_loss": result.training_loss, **trainer.evaluate()}
    model.save_pretrained(out / "adapter")
    tokenizer.save_pretrained(out / "adapter")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return out / "adapter"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    p.add_argument("--train", default=str(DATA / "train.jsonl"))
    p.add_argument("--val", default=str(DATA / "val.jsonl"))
    p.add_argument("--out", default=str(ROOT / "outputs" / "lora"))
    p.add_argument("--epochs", type=float, default=3)
    p.add_argument("--max-steps", type=int, default=-1)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--grad-accum", type=int, default=4)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--max-len", type=int, default=2048)
    p.add_argument("--load-4bit", action="store_true", help="QLoRA (bitsandbytes, CUDA gerekir)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--smoke-test", action="store_true",
                   help="İndirme yapmadan minik rastgele modelle uçtan uca kod testi")
    args = p.parse_args(argv)
    if args.smoke_test:
        args.max_steps = 3 if args.max_steps < 0 else args.max_steps
        args.batch_size, args.grad_accum, args.max_len = 2, 1, 1024
    return args


if __name__ == "__main__":
    train(parse_args())
