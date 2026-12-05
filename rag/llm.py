"""Ollama üzerinden embedding ve sohbet modeli istemcileri."""
from __future__ import annotations

from typing import Iterator, Protocol

import ollama

from .config import settings


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class ChatModel(Protocol):
    def generate(self, system: str, user: str, json_mode: bool = False) -> str: ...
    def stream(self, system: str, user: str) -> Iterator[str]: ...


class OllamaEmbedder:
    def __init__(self, model: str = settings.embed_model, host: str = settings.ollama_host):
        self.model = model
        self.client = ollama.Client(host=host)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self.client.embed(model=self.model, input=texts)
        return [list(v) for v in resp["embeddings"]]


class OllamaChat:
    def __init__(self, model: str = settings.llm_model, host: str = settings.ollama_host,
                 temperature: float = 0.1):
        self.model = model
        self.client = ollama.Client(host=host)
        self.options = {"temperature": temperature}

    def _messages(self, system: str, user: str) -> list[dict]:
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def generate(self, system: str, user: str, json_mode: bool = False) -> str:
        resp = self.client.chat(model=self.model, messages=self._messages(system, user),
                                options=self.options, format="json" if json_mode else None)
        return resp["message"]["content"]

    def stream(self, system: str, user: str) -> Iterator[str]:
        for part in self.client.chat(model=self.model, messages=self._messages(system, user),
                                     options=self.options, stream=True):
            yield part["message"]["content"]
