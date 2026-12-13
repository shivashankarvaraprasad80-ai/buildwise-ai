"""Encode cleaned JSONL corpus into memory-mapped uint16 token shards."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from buildwise_lm.tokenizer.bpe_tokenizer import BuildWiseBPETokenizer


def create_token_shards(
    cleaned_jsonl: Path,
    tokenizer_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Encode train/val/test documents into uint16 .bin files for low-RAM batch streaming."""
    tokenizer = BuildWiseBPETokenizer.load(tokenizer_path)
    if tokenizer.vocab_size > 65535:
        raise ValueError("uint16 sharding requires vocab_size <= 65535")

    splits: dict[str, list[int]] = {"train": [], "val": [], "test": []}
    with cleaned_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            split = row.get("split", "train")
            if split not in splits:
                split = "train"
            ids = tokenizer.encode(str(row["text"]), add_bos=True, add_eos=True)
            splits[split].extend(ids)

    output_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for split_name, token_list in splits.items():
        arr = np.array(token_list, dtype=np.uint16)
        bin_path = output_dir / f"{split_name}.bin"
        arr.tofile(bin_path)
        counts[split_name] = int(arr.size)

    meta = {
        "vocab_size": tokenizer.vocab_size,
        "dtype": "uint16",
        "token_counts": counts,
    }
    (output_dir / "shard_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
