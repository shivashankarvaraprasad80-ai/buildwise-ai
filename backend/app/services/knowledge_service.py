"""Independent Construction Knowledge Search and Retrieval Engine.

Operates strictly over the PostgreSQL Knowledge Base (with SQLite-compatible keyword fallback
for automated tests) without any external LLM dependency.
"""

from __future__ import annotations

import re
from typing import Any
import uuid

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.data.construction_knowledge_seed import (
    CONSTRUCTION_KNOWLEDGE_SEED,
    DEFAULT_KNOWLEDGE_DISCLAIMER,
)
from app.models.knowledge import ConstructionKnowledgeEntry, KnowledgeRetrievalLog

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "give",
    "how",
    "i",
    "in",
    "into",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "our",
    "please",
    "tell",
    "that",
    "the",
    "their",
    "this",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "will",
    "with",
    "would",
    "you",
    "your",
}

MIN_SUFFICIENT_SCORE = 2.2


def ensure_knowledge_seeded(db: Session) -> None:
    """Idempotently ensure grounded knowledge entries exist without touching existing rows."""
    existing_slugs = set(db.scalars(select(ConstructionKnowledgeEntry.slug)).all())
    missing = [entry for entry in CONSTRUCTION_KNOWLEDGE_SEED if entry["slug"] not in existing_slugs]
    if not missing:
        return

    for entry in missing:
        db.add(
            ConstructionKnowledgeEntry(
                slug=entry["slug"],
                category=entry["category"],
                topic=entry["topic"],
                stage_name=entry.get("stage_name", ""),
                applicable_region=entry.get("applicable_region", "General Residential (Conceptual)"),
                summary=entry["summary"],
                detailed_guidance=entry["detailed_guidance"],
                checklist_items_json=entry.get("checklist_items_json", []),
                keywords_json=entry.get("keywords_json", []),
                assumptions_json=entry.get("assumptions_json", []),
                source_reference=entry["source_reference"],
                verification_status=entry.get("verification_status", "conceptual_guidance"),
                engineering_disclaimer=entry["engineering_disclaimer"],
                requires_professional_verification=entry.get("requires_professional_verification", True),
                is_active=True,
            )
        )
    db.commit()


def _tokenize_query(query: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", query.lower())
    meaningful: list[str] = []
    seen: set[str] = set()
    for tok in raw_tokens:
        if len(tok) < 2 or tok in STOP_WORDS:
            continue
        if tok not in seen:
            seen.add(tok)
            meaningful.append(tok)
    return meaningful


def _score_entry(
    entry: ConstructionKnowledgeEntry,
    *,
    query_lower: str,
    tokens: list[str],
    fts_rank: float = 0.0,
) -> float:
    score = fts_rank * 12.0
    topic_l = entry.topic.lower()
    summary_l = entry.summary.lower()
    detail_l = entry.detailed_guidance.lower()
    stage_l = (entry.stage_name or "").lower()
    cat_l = entry.category.lower()
    region_l = (entry.applicable_region or "").lower()
    keywords_l = [str(k).lower() for k in (entry.keywords_json or [])]
    checklist_l = " ".join(str(c).lower() for c in (entry.checklist_items_json or []))

    if query_lower and len(query_lower) >= 4:
        if query_lower in topic_l:
            score += 5.0
        if query_lower in summary_l:
            score += 3.0
        if any(query_lower == kw or query_lower in kw for kw in keywords_l):
            score += 4.5

    for tok in tokens:
        matched_here = False
        if any(tok == kw for kw in keywords_l):
            score += 3.5
            matched_here = True
        elif any(tok in kw for kw in keywords_l):
            score += 2.2
            matched_here = True

        if tok in topic_l:
            score += 2.8
            matched_here = True
        if stage_l and tok in stage_l:
            score += 2.2
            matched_here = True
        if tok in cat_l:
            score += 1.6
            matched_here = True
        if tok in region_l:
            score += 1.5
            matched_here = True
        if tok in summary_l:
            score += 1.4
            matched_here = True
        if tok in detail_l:
            score += 1.0
            matched_here = True
        if tok in checklist_l:
            score += 0.8
            matched_here = True

        if not matched_here and len(tok) >= 5:
            stem = tok[:4]
            if stem in topic_l or any(stem in kw for kw in keywords_l):
                score += 0.9

    return round(score, 3)


def _get_dialect_name(db: Session) -> str:
    bind = db.get_bind()
    return bind.dialect.name if bind is not None else "unknown"


def _fetch_postgresql_fts_ranks(
    db: Session,
    *,
    query: str,
    category: str | None,
    stage_name: str | None,
    region: str | None,
) -> dict[uuid.UUID, float]:
    fts_expr = (
        func.coalesce(ConstructionKnowledgeEntry.category, "")
        + " "
        + func.coalesce(ConstructionKnowledgeEntry.topic, "")
        + " "
        + func.coalesce(ConstructionKnowledgeEntry.stage_name, "")
        + " "
        + func.coalesce(ConstructionKnowledgeEntry.applicable_region, "")
        + " "
        + func.coalesce(ConstructionKnowledgeEntry.summary, "")
        + " "
        + func.coalesce(ConstructionKnowledgeEntry.detailed_guidance, "")
    )
    fts_vec = func.to_tsvector(literal_column("'english'"), fts_expr)
    ts_query = func.websearch_to_tsquery(literal_column("'english'"), query)
    rank_col = func.ts_rank_cd(fts_vec, ts_query).label("rank")
    stmt = (
        select(ConstructionKnowledgeEntry.id, rank_col)
        .where(ConstructionKnowledgeEntry.is_active.is_(True))
        .where(fts_vec.op("@@")(ts_query))
    )
    if category:
        stmt = stmt.where(ConstructionKnowledgeEntry.category == category.strip())
    if stage_name:
        stmt = stmt.where(ConstructionKnowledgeEntry.stage_name.ilike(f"%{stage_name.strip()}%"))
    if region:
        stmt = stmt.where(ConstructionKnowledgeEntry.applicable_region.ilike(f"%{region.strip()}%"))

    rows = db.execute(stmt.order_by(rank_col.desc()).limit(15)).all()
    return {row[0]: float(row[1] or 0.0) for row in rows}


def serialize_knowledge_entry(
    entry: ConstructionKnowledgeEntry,
    *,
    relevance_score: float = 0.0,
) -> dict[str, Any]:
    return {
        "id": entry.id,
        "slug": entry.slug,
        "category": entry.category,
        "topic": entry.topic,
        "stage_name": entry.stage_name,
        "applicable_region": entry.applicable_region,
        "summary": entry.summary,
        "detailed_guidance": entry.detailed_guidance,
        "checklist_items_json": list(entry.checklist_items_json or []),
        "keywords_json": list(entry.keywords_json or []),
        "assumptions_json": list(entry.assumptions_json or []),
        "source_reference": entry.source_reference,
        "verification_status": entry.verification_status,
        "engineering_disclaimer": entry.engineering_disclaimer,
        "requires_professional_verification": entry.requires_professional_verification,
        "relevance_score": relevance_score,
    }


def search_construction_knowledge(
    db: Session,
    *,
    query: str,
    category: str | None = None,
    stage_name: str | None = None,
    region: str | None = None,
    limit: int = 5,
    user_id: uuid.UUID | None = None,
    project_id: uuid.UUID | None = None,
    record_log: bool = True,
) -> dict[str, Any]:
    """Search PostgreSQL construction knowledge using FTS + deterministic tag/keyword ranking."""
    ensure_knowledge_seeded(db)

    clean_query = query.strip()
    tokens = _tokenize_query(clean_query)
    dialect = _get_dialect_name(db)
    retrieval_mode = "postgresql_fts" if dialect == "postgresql" else "keyword_scoring"

    fts_ranks: dict[uuid.UUID, float] = {}
    if dialect == "postgresql" and clean_query:
        try:
            fts_ranks = _fetch_postgresql_fts_ranks(
                db,
                query=clean_query,
                category=category,
                stage_name=stage_name,
                region=region,
            )
        except Exception:
            db.rollback()
            fts_ranks = {}
            retrieval_mode = "keyword_scoring"

    stmt = select(ConstructionKnowledgeEntry).where(ConstructionKnowledgeEntry.is_active.is_(True))
    if category:
        stmt = stmt.where(ConstructionKnowledgeEntry.category == category.strip())
    if stage_name:
        stmt = stmt.where(ConstructionKnowledgeEntry.stage_name.ilike(f"%{stage_name.strip()}%"))
    if region:
        stmt = stmt.where(ConstructionKnowledgeEntry.applicable_region.ilike(f"%{region.strip()}%"))

    candidates = db.scalars(stmt).all()
    scored: list[tuple[float, ConstructionKnowledgeEntry]] = []
    q_lower = clean_query.lower()

    has_structured_filter = bool(category or stage_name or region)
    for entry in candidates:
        fts_rank = fts_ranks.get(entry.id, 0.0)
        if not tokens and not q_lower and has_structured_filter:
            score = 3.0
        else:
            score = _score_entry(entry, query_lower=q_lower, tokens=tokens, fts_rank=fts_rank)
            if has_structured_filter and score > 0:
                score = round(score + 1.5, 3)

        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda pair: (-pair[0], pair[1].topic))
    top_pairs = scored[: max(1, min(limit, 20))]

    top_score = top_pairs[0][0] if top_pairs else 0.0
    sufficient = bool(top_pairs) and top_score >= MIN_SUFFICIENT_SCORE

    if not sufficient:
        filtered_pairs = [(s, e) for s, e in top_pairs if s >= 1.5]
        top_pairs = filtered_pairs
        missing_note = (
            "No strongly matching verified entry was found in the BuildWise Construction Knowledge Base for this "
            "query. Try searching specific construction stages (excavation, foundation, superstructure, masonry, "
            "mep, plastering, painting), curing, material trade-offs, house setbacks, or cost/BOQ assumptions, "
            "or consult a licensed civil/structural engineer for site-specific technical questions."
        )
    else:
        missing_note = None

    serialized = [serialize_knowledge_entry(entry, relevance_score=score) for score, entry in top_pairs]

    if record_log and user_id is not None and clean_query:
        log_row = KnowledgeRetrievalLog(
            user_id=user_id,
            project_id=project_id,
            query_text=clean_query[:1000],
            category_filter=category.strip() if category else None,
            stage_filter=stage_name.strip() if stage_name else None,
            matched_count=len(serialized),
            top_entry_slug=serialized[0]["slug"] if serialized else None,
            retrieval_mode=retrieval_mode,
        )
        db.add(log_row)
        db.commit()

    return {
        "query": clean_query,
        "retrieval_mode": retrieval_mode,
        "sufficient": sufficient,
        "total_matches": len(serialized),
        "missing_information_note": missing_note,
        "disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "results": serialized,
    }


def list_knowledge_categories(db: Session) -> dict[str, Any]:
    ensure_knowledge_seeded(db)
    entries = db.scalars(
        select(ConstructionKnowledgeEntry)
        .where(ConstructionKnowledgeEntry.is_active.is_(True))
        .order_by(ConstructionKnowledgeEntry.category, ConstructionKnowledgeEntry.topic)
    ).all()

    by_cat: dict[str, list[str]] = {}
    stages: set[str] = set()
    regions: set[str] = set()
    for e in entries:
        by_cat.setdefault(e.category, []).append(e.topic)
        if e.stage_name:
            stages.add(e.stage_name)
        if e.applicable_region:
            regions.add(e.applicable_region)

    return {
        "categories": [
            {
                "category": cat,
                "entry_count": len(topics),
                "sample_topics": topics[:4],
            }
            for cat, topics in sorted(by_cat.items())
        ],
        "stages": sorted(stages),
        "regions": sorted(regions),
    }


def get_knowledge_entry(db: Session, slug_or_id: str) -> ConstructionKnowledgeEntry | None:
    ensure_knowledge_seeded(db)
    cleaned = slug_or_id.strip()
    try:
        uid = uuid.UUID(cleaned)
        entry = db.get(ConstructionKnowledgeEntry, uid)
        if entry and entry.is_active:
            return entry
    except ValueError:
        pass
    return db.scalar(
        select(ConstructionKnowledgeEntry).where(
            ConstructionKnowledgeEntry.slug == cleaned,
            ConstructionKnowledgeEntry.is_active.is_(True),
        )
    )
