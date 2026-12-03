"""Embeddings for semantic search.

EMBEDDING_PROVIDER=local uses a deterministic hashing bag-of-words vector
(no external API, works offline). EMBEDDING_PROVIDER=openai uses the OpenAI
embeddings API when configured. Semantic search always degrades gracefully to
keyword search.
"""
from __future__ import annotations

import hashlib
import math
import re

from app.core.config import settings

DIM = 256


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def local_embedding(text: str, dim: int = DIM) -> list[float]:
    vec = [0.0] * dim
    for tok in _tokens(text):
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def embed(text: str) -> list[float]:
    if settings.EMBEDDING_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        try:
            import httpx

            resp = httpx.post(
                settings.OPENAI_BASE_URL.rstrip("/") + "/embeddings",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={"model": "text-embedding-3-small", "input": text},
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json()["data"][0]["embedding"]
        except Exception:
            return local_embedding(text)
    return local_embedding(text)
