"""Workspace-isolated vector store backed by ChromaDB with in-memory fallback."""

import logging
import math
import re
from typing import Dict, List
from backend.config import CHROMA_PERSIST_DIR
from rag.embeddings import active_embedding_tag, embed_texts

logger = logging.getLogger(__name__)

# In-memory fallback store keyed by collection_name
_MEMORY_STORE: Dict[str, List[Dict]] = {}
_CHROMA_CLIENT = None


def _get_chroma_client():
    global _CHROMA_CLIENT
    if _CHROMA_CLIENT is not None:
        return _CHROMA_CLIENT
    try:
        import chromadb
        _CHROMA_CLIENT = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
        return _CHROMA_CLIENT
    except Exception:
        return None


def _collection_name(workspace_id: str, embedding_tag: str = "") -> str:
    safe_ws = re.sub(r"[^a-zA-Z0-9_-]", "_", workspace_id)
    tag = embedding_tag or active_embedding_tag()
    # Keep within Chroma's 63-char collection name limit while separating per embedding model
    return f"ws_{safe_ws[:24]}__{tag[:28]}"[:60]


def _cosine(a: List[float], b: List[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def upsert_chunks(workspace_id: str, chunks: List[Dict]) -> int:
    """Upsert chunks into the workspace's isolated vector collection."""
    if not chunks:
        return 0
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    col_name = _collection_name(workspace_id, f"{active_embedding_tag()}_{len(embeddings[0])}")

    client = _get_chroma_client()
    if client is not None:
        try:
            col = client.get_or_create_collection(name=col_name, metadata={"hnsw:space": "cosine"})
            col.upsert(
                ids=[c["chunk_id"] for c in chunks],
                documents=texts,
                embeddings=embeddings,
                metadatas=[c["metadata"] for c in chunks],
            )
            return len(chunks)
        except Exception as exc:
            logger.warning("ChromaDB upsert failed for collection %s, using memory store: %s", col_name, exc)

    # Fallback in-memory store
    bucket = _MEMORY_STORE.setdefault(col_name, [])
    existing_ids = {item["chunk_id"]: i for i, item in enumerate(bucket)}
    for chunk, emb in zip(chunks, embeddings):
        entry = {**chunk, "embedding": emb}
        if chunk["chunk_id"] in existing_ids:
            bucket[existing_ids[chunk["chunk_id"]]] = entry
        else:
            bucket.append(entry)
    return len(chunks)


def query_chunks(workspace_id: str, query_text: str, top_k: int = 6) -> List[Dict]:
    """Query top_k relevant chunks strictly within workspace_id."""
    q_emb = embed_texts([query_text])[0]
    col_name = _collection_name(workspace_id, f"{active_embedding_tag()}_{len(q_emb)}")

    client = _get_chroma_client()
    if client is not None:
        try:
            col = client.get_or_create_collection(name=col_name, metadata={"hnsw:space": "cosine"})
            count = col.count()
            if count == 0:
                return []
            res = col.query(
                query_embeddings=[q_emb],
                n_results=min(top_k, count),
                where={"workspace_id": workspace_id},
            )
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            dists = (res.get("distances") or [[]])[0]
            results = []
            for doc, meta, dist in zip(docs, metas, dists):
                results.append(
                    {
                        "text": doc,
                        "metadata": meta,
                        "score": round(max(0.0, 1.0 - float(dist)), 4),
                    }
                )
            return results
        except Exception as exc:
            logger.warning("ChromaDB upsert failed for collection %s, using memory store: %s", col_name, exc)

    bucket = _MEMORY_STORE.get(col_name, [])
    scored = []
    for item in bucket:
        if item["metadata"].get("workspace_id") != workspace_id:
            continue
        score = _cosine(q_emb, item["embedding"])
        scored.append({"text": item["text"], "metadata": item["metadata"], "score": round(score, 4)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
