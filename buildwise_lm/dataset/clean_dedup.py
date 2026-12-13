"""Dataset cleaning, PII/secret scrubbing, exact + near deduplication, and deterministic splits."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import re
import unicodedata
from typing import Any

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_RE = re.compile(r"(?i)(api[_-]?key|password|secret|token)\s*[:=]\s*\S+")
MULTISPACE_RE = re.compile(r"[ \t]+")
MULTINEWLINE_RE = re.compile(r"\n{3,}")


def clean_text(raw: str) -> str:
    normalized = unicodedata.normalize("NFKC", raw).replace("\r\n", "\n").replace("\r", "\n")
    normalized = EMAIL_RE.sub("[redacted-email]", normalized)
    normalized = SECRET_RE.sub(r"\1=[redacted]", normalized)
    lines = [MULTISPACE_RE.sub(" ", ln).strip() for ln in normalized.split("\n")]
    joined = "\n".join(lines).strip()
    return MULTINEWLINE_RE.sub("\n\n", joined)


def _shingles(text: str, k: int = 5) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / max(union, 1)


def clean_and_deduplicate(
    input_jsonl: Path,
    output_jsonl: Path,
    *,
    min_chars: int = 40,
    near_dup_threshold: float = 0.92,
    seed: int = 42,
) -> dict[str, Any]:
    """Clean texts, remove exact & near duplicates, and assign reproducible train/val/test splits."""
    seen_hashes: set[str] = set()
    accepted_shingles: list[set[str]] = []
    cleaned_rows: list[dict[str, Any]] = []
    skipped_short = 0
    skipped_exact_dup = 0
    skipped_near_dup = 0

    with input_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            cleaned = clean_text(str(row.get("text", "")))
            if len(cleaned) < min_chars:
                skipped_short += 1
                continue

            digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
            if digest in seen_hashes:
                skipped_exact_dup += 1
                continue

            shingles = _shingles(cleaned)
            if near_dup_threshold < 1.0 and any(
                _jaccard(shingles, prev) >= near_dup_threshold for prev in accepted_shingles[-500:]
            ):
                skipped_near_dup += 1
                continue

            seen_hashes.add(digest)
            accepted_shingles.append(shingles)
            cleaned_rows.append(
                {
                    "doc_id": row.get("doc_id", digest[:12]),
                    "domain_topic": row.get("domain_topic", "construction"),
                    "source_id": row.get("source_id", "internal"),
                    "license": row.get("license", "BuildWise-AI-Internal"),
                    "sha256": digest,
                    "text": cleaned,
                }
            )

    rng = random.Random(seed)
    rng.shuffle(cleaned_rows)

    n = len(cleaned_rows)
    n_val = max(1 if n >= 10 else 0, int(round(n * 0.08)))
    n_test = max(1 if n >= 15 else 0, int(round(n * 0.08)))
    n_train = max(0, n - n_val - n_test)

    for idx, item in enumerate(cleaned_rows):
        if idx < n_train:
            item["split"] = "train"
        elif idx < n_train + n_val:
            item["split"] = "val"
        else:
            item["split"] = "test"

    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl.open("w", encoding="utf-8") as out:
        for item in cleaned_rows:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")

    return {
        "total_kept": n,
        "train_docs": n_train,
        "val_docs": n_val,
        "test_docs": n_test,
        "skipped_short": skipped_short,
        "skipped_exact_dup": skipped_exact_dup,
        "skipped_near_dup": skipped_near_dup,
    }
