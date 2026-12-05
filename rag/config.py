"""Ortam değişkenleriyle değiştirilebilen ayarlar."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    llm_model: str = os.getenv("LLM_MODEL", "llama3.1:8b")
    embed_model: str = os.getenv("EMBED_MODEL", "nomic-embed-text")
    chroma_dir: str = os.getenv("CHROMA_DIR", "./chroma_db")
    collection: str = os.getenv("COLLECTION", "sirket_dokumanlari")
    docs_dir: str = os.getenv("DOCS_DIR", "./data/docs")
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "800"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "150"))
    db_path: str = os.getenv("DB_PATH", "./data/sirket.db")
    top_k: int = int(os.getenv("TOP_K", "4"))


settings = Settings()
