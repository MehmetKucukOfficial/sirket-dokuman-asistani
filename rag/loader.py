"""PDF okuma ve metni örtüşen parçalara (chunk) bölme."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader


@dataclass
class Chunk:
    text: str
    source: str
    page: int
    chunk_index: int
    id: str = field(default="")

    def __post_init__(self) -> None:
        if not self.id:
            raw = f"{self.source}:{self.page}:{self.chunk_index}:{self.text}"
            self.id = hashlib.sha1(raw.encode("utf-8")).hexdigest()

    @property
    def metadata(self) -> dict:
        return {"source": self.source, "page": self.page, "chunk_index": self.chunk_index}


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(\w)", r"\1", text)  # satır sonu tirelemesini birleştir
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Metni ~chunk_size karakterlik, overlap kadar örtüşen parçalara böler.

    Kesim noktası mümkünse paragraf / cümle / kelime sınırına çekilir.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size pozitif olmalı")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap 0 ile chunk_size arasında olmalı")

    text = text.strip()
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            window = text[start:end]
            min_cut = int(chunk_size * 0.5)
            for sep in ("\n\n", ". ", "\n", " "):
                cut = window.rfind(sep)
                if cut >= min_cut:
                    end = start + cut + len(sep)
                    break
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks


def load_pdf(path: str | Path, chunk_size: int = 800, overlap: int = 150) -> list[Chunk]:
    path = Path(path)
    reader = PdfReader(str(path))
    chunks: list[Chunk] = []
    for page_no, page in enumerate(reader.pages, start=1):
        text = clean_text(page.extract_text() or "")
        for i, piece in enumerate(split_text(text, chunk_size, overlap)):
            chunks.append(Chunk(text=piece, source=path.name, page=page_no, chunk_index=i))
    return chunks


def load_directory(directory: str | Path, chunk_size: int = 800, overlap: int = 150) -> list[Chunk]:
    directory = Path(directory)
    chunks: list[Chunk] = []
    for pdf in sorted(directory.glob("**/*.pdf")):
        chunks.extend(load_pdf(pdf, chunk_size, overlap))
    return chunks
