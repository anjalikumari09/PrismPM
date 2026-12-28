"""Embedding provider with Gemini, OpenAI, batching, error logging, and local fallback."""

import hashlib
import logging
import math
import re
from typing import List, Optional
from backend.config import (
    GEMINI_API_KEY,
    GEMINI_EMBEDDING_MODEL,
    OPENAI_API_KEY,
    OPENAI_EMBEDDING_MODEL,
)

logger = logging.getLogger(__name__)

LOCAL_DIM = 256
EMBED_BATCH_SIZE = 50
TOKEN_RE = re.compile(r"[a-z0-9]+")

_LAST_EMBEDDING_ERROR: Optional[str] = None


def get_last_embedding_error() -> Optional[str]:
    return _LAST_EMBEDDING_ERROR


def active_embedding_tag() -> str:
    """Return a collection-safe identifier for the active embedding model."""
    if GEMINI_API_KEY:
        raw = f"gemini_{GEMINI_EMBEDDING_MODEL}"
    elif OPENAI_API_KEY:
        raw = f"openai_{OPENAI_EMBEDDING_MODEL}"
    else:
        raw = f"local_{LOCAL_DIM}"
    return re.sub(r"[^a-zA-Z0-9_-]", "_", raw)[:32]


def _local_hash_embedding(text: str, dim: int = LOCAL_DIM) -> List[float]:
    """Deterministic bag-of-words + bigram hashed embedding (normalized L2)."""
    vec = [0.0] * dim
    tokens = TOKEN_RE.findall((text or "").lower())
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        vec[h % dim] += 1.0
    for i in range(len(tokens) - 1):
        bg = f"{tokens[i]}_{tokens[i+1]}"
        h = int(hashlib.md5(bg.encode("utf-8")).hexdigest(), 16)
        vec[h % dim] += 0.7
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _gemini_model_path(name: str) -> str:
    return name if name.startswith("models/") else f"models/{name}"


def embed_texts(texts: List[str], batch_size: int = EMBED_BATCH_SIZE) -> List[List[float]]:
    """Generate embeddings in batches using Gemini API, OpenAI API, or local fallback."""
    global _LAST_EMBEDDING_ERROR
    _LAST_EMBEDDING_ERROR = None
    if not texts:
        return []

    if GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            model_path = _gemini_model_path(GEMINI_EMBEDDING_MODEL)
            all_embeddings: List[List[float]] = []
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                res = genai.embed_content(model=model_path, content=batch)
                emb = res.get("embedding")
                if not emb:
                    raise ValueError("Empty embedding response from Gemini API")
                if isinstance(emb[0], list):
                    all_embeddings.extend(emb)
                else:
                    all_embeddings.append(emb)
            if len(all_embeddings) == len(texts):
                return all_embeddings
            raise ValueError(f"Expected {len(texts)} embeddings, got {len(all_embeddings)}")
        except Exception as exc:
            _LAST_EMBEDDING_ERROR = f"Gemini embedding failed ({GEMINI_EMBEDDING_MODEL}): {exc}"
            logger.warning(_LAST_EMBEDDING_ERROR)

    if OPENAI_API_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)
            all_embeddings = []
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                resp = client.embeddings.create(model=OPENAI_EMBEDDING_MODEL, input=batch)
                all_embeddings.extend([item.embedding for item in resp.data])
            if len(all_embeddings) == len(texts):
                return all_embeddings
            raise ValueError(f"Expected {len(texts)} embeddings, got {len(all_embeddings)}")
        except Exception as exc:
            _LAST_EMBEDDING_ERROR = f"OpenAI embedding failed ({OPENAI_EMBEDDING_MODEL}): {exc}"
            logger.warning(_LAST_EMBEDDING_ERROR)

    return [_local_hash_embedding(t) for t in texts]
