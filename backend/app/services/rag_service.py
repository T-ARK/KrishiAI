"""Embedding & Retrieval-Augmented Generation (RAG) service with pgvector + SQLite fallback."""

import hashlib
import math
import re
import threading
from typing import List, Optional
import weakref

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.knowledge_base import AGRICULTURAL_KNOWLEDGE_CHUNKS
from app.models.models import KnowledgeChunk

EMBEDDING_DIM = 384
_SEEDED_ENGINES: weakref.WeakSet = weakref.WeakSet()
_SEED_LOCK = threading.Lock()


def compute_local_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """Deterministic L2-normalized 384-d n-gram + token feature hashing embedding."""
    vec = np.zeros(dim, dtype=np.float32)
    cleaned = re.sub(r"[^a-z0-9\u0900-\u0d7f\s]", " ", text.lower())
    tokens = cleaned.split()
    if not tokens:
        return vec.tolist()

    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign * 1.5
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                gram = tok[i : i + 3]
                gd = hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest()
                gidx = int.from_bytes(gd, "little") % dim
                vec[gidx] += 0.5

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return [round(float(x), 6) for x in vec]


def seed_knowledge_base(db: Session) -> int:
    """Ensure curated grounded agricultural knowledge chunks exist in the database."""
    bind = db.get_bind()
    if bind is not None:
        with _SEED_LOCK:
            if bind in _SEEDED_ENGINES:
                return 0

    existing_slugs = {row[0] for row in db.query(KnowledgeChunk.slug).all()}
    inserted = 0
    for item in AGRICULTURAL_KNOWLEDGE_CHUNKS:
        if item["slug"] in existing_slugs:
            continue
        full_text = f"{item['title']} {item.get('crop', '')} {item['content']}"
        chunk = KnowledgeChunk(
            slug=item["slug"],
            title=item["title"],
            category=item["category"],
            crop=item.get("crop"),
            region=item.get("region"),
            source_name=item["source_name"],
            source_url=item.get("source_url"),
            content=item["content"],
            embedding=compute_local_embedding(full_text),
        )
        db.add(chunk)
        inserted += 1
    if inserted:
        db.commit()
    if bind is not None and (len(existing_slugs) + inserted) >= len(AGRICULTURAL_KNOWLEDGE_CHUNKS):
        with _SEED_LOCK:
            _SEEDED_ENGINES.add(bind)
    return inserted


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def retrieve_relevant_knowledge(
    db: Session,
    query: str,
    crop_hint: Optional[str] = None,
    limit: int = 3,
    supabase_token: Optional[str] = None,
) -> list[dict]:
    """Retrieve relevant agricultural chunks via Supabase pgvector RPC, direct pgvector, or SQLite fallback."""
    settings = get_settings()
    query_text = f"{crop_hint or ''} {query}".strip()
    query_vec = compute_local_embedding(query_text)

    if supabase_token and settings.is_supabase_enabled:
        try:
            from app.services.supabase_rest import sb_rpc

            vec_literal = "[" + ",".join(f"{x:.6f}" for x in query_vec) + "]"
            rpc_rows = sb_rpc(
                "match_knowledge_chunks",
                supabase_token,
                {"query_embedding": vec_literal, "match_count": max(limit, 5)},
            )
            if isinstance(rpc_rows, list) and rpc_rows:
                q_tokens = set(re.findall(r"[a-z0-9]+", query_text.lower()))
                scored_rpc = []
                for r in rpc_rows:
                    vec_score = float(r.get("similarity") or 0.0)
                    c_tokens = set(
                        re.findall(
                            r"[a-z0-9]+",
                            f"{r.get('title', '')} {r.get('crop') or ''} {r.get('content', '')}".lower(),
                        )
                    )
                    overlap = len(q_tokens & c_tokens) / max(len(q_tokens), 1)
                    crop_val = (r.get("crop") or "").lower()
                    crop_bonus = 0.35 if (crop_hint and crop_val and (crop_hint.lower() in crop_val or crop_val in crop_hint.lower())) else 0.0
                    crop_penalty = 0.25 if (
                        crop_hint
                        and crop_hint.lower() not in ("", "general / multiple crops")
                        and crop_val
                        and crop_val not in ("general", "general / multiple crops")
                        and crop_bonus == 0.0
                    ) else 0.0
                    scored_rpc.append((vec_score * 0.55 + overlap * 0.45 + crop_bonus - crop_penalty, r))
                scored_rpc.sort(key=lambda pair: pair[0], reverse=True)
                return [
                    {
                        "title": r["title"],
                        "crop": r.get("crop"),
                        "source_name": r["source_name"],
                        "source_url": r.get("source_url"),
                        "content": r["content"],
                    }
                    for _, r in scored_rpc[:limit]
                ]
        except Exception:
            pass

    seed_knowledge_base(db)

    if settings.is_postgres:
        try:
            chunks = (
                db.query(KnowledgeChunk)
                .filter(KnowledgeChunk.embedding.isnot(None))
                .order_by(KnowledgeChunk.embedding.cosine_distance(query_vec))
                .limit(limit)
                .all()
            )
            return [
                {
                    "title": c.title,
                    "crop": c.crop,
                    "source_name": c.source_name,
                    "source_url": c.source_url,
                    "content": c.content,
                }
                for c in chunks
            ]
        except Exception:
            pass

    all_chunks = db.query(KnowledgeChunk).all()
    q_tokens = set(re.findall(r"[a-z0-9]+", query_text.lower()))
    scored = []
    for chunk in all_chunks:
        vec_score = _cosine_similarity(query_vec, chunk.embedding or [])
        chunk_tokens = set(re.findall(r"[a-z0-9]+", f"{chunk.title} {chunk.crop or ''} {chunk.content}".lower()))
        overlap = len(q_tokens & chunk_tokens) / max(len(q_tokens), 1)
        crop_hint_lower = crop_hint.lower() if crop_hint else ""
        chunk_crop_lower = (chunk.crop or "").lower()
        crop_match = bool(crop_hint_lower and chunk_crop_lower and (
            crop_hint_lower in chunk_crop_lower or chunk_crop_lower in crop_hint_lower
        ))
        crop_penalty = 0.0
        if crop_hint_lower not in ("", "general / multiple crops") and chunk_crop_lower not in ("", "general"):
            if not crop_match:
                crop_penalty = 0.25
        crop_bonus = 0.35 if crop_match else 0.0
        total = vec_score * 0.55 + overlap * 0.45 + crop_bonus - crop_penalty
        scored.append((total, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [
        {
            "title": c.title,
            "crop": c.crop,
            "source_name": c.source_name,
            "source_url": c.source_url,
            "content": c.content,
        }
        for _, c in scored[:limit]
    ]
