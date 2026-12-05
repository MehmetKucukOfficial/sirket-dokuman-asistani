import json
import re


def parse_json(text: str) -> dict:
    """LLM çıktısından ilk JSON nesnesini çıkarır (kod bloğu / ön-son metin toleranslı)."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"JSON bulunamadı: {text[:200]}")
    return json.loads(match.group(0))
