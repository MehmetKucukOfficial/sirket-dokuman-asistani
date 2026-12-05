"""Chroma vektör veritabanı sarmalayıcısı."""
from __future__ import annotations

from dataclasses import dataclass

import chromadb

from .llm import Embedder
from .loader import Chunk


@dataclass
class Hit:
    text: str
    source: str
    page: int
    score: float  # 1 = birebir benzer, 0 = alakasız (kosinüs benzerliği)


class VectorStore:
    def __init__(self, embedder: Embedder, persist_dir: str | None = None,
                 collection: str = "sirket_dokumanlari"):
        self.embedder = embedder
        self.client = (chromadb.PersistentClient(path=persist_dir) if persist_dir
                       else chromadb.EphemeralClient())
        self.collection_name = collection
        self.collection = self.client.get_or_create_collection(
            name=collection, metadata={"hnsw:space": "cosine"})

    def add(self, chunks: list[Chunk], batch_size: int = 64) -> int:
        """Parçaları ekler; aynı id'ye sahip parçalar güncellenir (tekrar indeksleme güvenli)."""
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            self.collection.upsert(
                ids=[c.id for c in batch],
                documents=[c.text for c in batch],
                metadatas=[c.metadata for c in batch],
                embeddings=self.embedder.embed([c.text for c in batch]),
            )
        return len(chunks)

    def delete_source(self, source: str) -> None:
        self.collection.delete(where={"source": source})

    def search(self, query: str, k: int = 4) -> list[Hit]:
        if self.count() == 0:
            return []
        res = self.collection.query(
            query_embeddings=self.embedder.embed([query]),
            n_results=min(k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        return [
            Hit(text=doc, source=meta["source"], page=int(meta["page"]), score=1.0 - float(dist))
            for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]

    def sources(self) -> list[str]:
        metas = self.collection.get(include=["metadatas"])["metadatas"] or []
        return sorted({m["source"] for m in metas})

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"})
