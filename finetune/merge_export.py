"""LoRA adaptörünü temel modelle birleştirir ve Ollama'ya aktarım dosyalarını hazırlar.

    python -m finetune.merge_export --base Qwen/Qwen2.5-1.5B-Instruct \\
        --adapter outputs/lora/adapter --out outputs/merged

Ardından (llama.cpp ile GGUF + Ollama):
    python llama.cpp/convert_hf_to_gguf.py outputs/merged --outfile outputs/sirket-asistan.gguf --outtype q8_0
    ollama create sirket-asistan -f outputs/merged/Modelfile
    LLM_MODEL=sirket-asistan streamlit run app.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

from rag.pipeline import SYSTEM_PROMPT

MODELFILE = '''FROM ../sirket-asistan.gguf
PARAMETER temperature 0.1
PARAMETER num_ctx 4096
SYSTEM """{system}"""
'''


def write_modelfile(out: Path) -> Path:
    path = Path(out) / "Modelfile"
    path.write_text(MODELFILE.format(system=SYSTEM_PROMPT), encoding="utf-8")
    return path


def merge(base_model, adapter_dir: str | Path, out: str | Path, tokenizer=None) -> Path:
    """base_model: model adı (str) veya yüklenmiş model nesnesi (test için)."""
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if isinstance(base_model, str):
        base_model = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype="auto")
    merged = PeftModel.from_pretrained(base_model, str(adapter_dir)).merge_and_unload()
    out = Path(out)
    merged.save_pretrained(out, safe_serialization=True)
    (tokenizer or AutoTokenizer.from_pretrained(str(adapter_dir))).save_pretrained(out)
    write_modelfile(out)
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    p.add_argument("--adapter", default="outputs/lora/adapter")
    p.add_argument("--out", default="outputs/merged")
    args = p.parse_args()
    out = merge(args.base, args.adapter, args.out)
    print(f"Birleştirilmiş model: {out}\nModelfile: {out / 'Modelfile'}")


if __name__ == "__main__":
    main()
