"""Embedding & Retrieval-Augmented Generation (RAG) service with pgvector + SQLite fallback."""

import hashlib
import math
import re
from typing import List, Optional

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.knowledge_base import AGRICULTURAL_KNOWLEDGE_CHUNKS
from app.models.models import KnowledgeChunk

EMBEDDING_DIM = 384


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


def compute_embedding(text: str) -> List[float]:
    """Use Gemini/OpenAI embeddings when configured, cleanly falling back to local 384-d hashing."""
    settings = get_settings()
    if settings.AI_PROVIDER in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            res = client.models.embed_content(
                model=settings.GEMINI_EMBEDDING_MODEL,
                contents=text,
                config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
            )
            vals = list(res.embeddings[0].values)
            arr = np.asarray(vals[:EMBEDDING_DIM], dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0:
                arr /= norm
            return arr.tolist()
        except Exception:
            pass

    if settings.AI_PROVIDER in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            res = client.embeddings.create(
                model=settings.OPENAI_EMBEDDING_MODEL,
                input=text,
                dimensions=EMBEDDING_DIM,
            )
            arr = np.asarray(res.data[0].embedding[:EMBEDDING_DIM], dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0:
                arr /= norm
            return arr.tolist()
        except Exception:
            pass

    return compute_local_embedding(text)


def seed_knowledge_base(db: Session) -> int:
    """Ensure curated grounded agricultural knowledge chunks exist in the database."""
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
                    scored_rpc.append((vec_score * 0.55 + overlap * 0.45 + crop_bonus, r))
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
        crop_bonus = 0.35 if (crop_hint and chunk.crop and crop_hint.lower() in chunk.crop.lower()) else 0.0
        total = vec_score * 0.55 + overlap * 0.45 + crop_bonus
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
