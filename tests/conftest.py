import hashlib
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.loader import load_directory  # noqa: E402
from rag.store import VectorStore  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "data" / "docs"


class FakeEmbedder:
    """Kelime-hash tabanlı deterministik embedding: Ollama olmadan test için."""
    dim = 256

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"\w+", t.lower()):
                if len(w) < 3:
                    continue
                stem = w[:5]  # Türkçe ekleri kabaca yok say
                v[int(hashlib.md5(stem.encode()).hexdigest(), 16) % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


class FakeChat:
    def __init__(self):
        self.last_user = None

    def generate(self, system, user, json_mode=False):
        self.last_user = user
        return "sahte cevap"

    def stream(self, system, user):
        self.last_user = user
        yield from ["sahte ", "cevap"]


@pytest.fixture
def store():
    s = VectorStore(FakeEmbedder(), persist_dir=None, collection="test")
    s.reset()
    s.add(load_directory(DOCS, chunk_size=400, overlap=80))
    return s


@pytest.fixture
def chat():
    return FakeChat()
