"""CLI script to train and save BuildWiseBPETokenizer on cleaned domain texts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from buildwise_lm.tokenizer.bpe_tokenizer import BuildWiseBPETokenizer


def train_tokenizer_from_jsonl(
    input_jsonl: Path,
    output_path: Path,
    *,
    vocab_size: int = 4096,
    min_pair_frequency: int = 2,
) -> BuildWiseBPETokenizer:
    texts: list[str] = []
    with input_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("split", "train") == "train" and row.get("text"):
                texts.append(str(row["text"]))

    tokenizer = BuildWiseBPETokenizer.train_from_texts(
        texts,
        vocab_size=vocab_size,
        min_pair_frequency=min_pair_frequency,
    )
    tokenizer.save(output_path)
    return tokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description="Train BuildWise custom Byte-Level BPE tokenizer.")
    parser.add_argument("--input", type=Path, required=True, help="Cleaned corpus JSONL path.")
    parser.add_argument("--output", type=Path, required=True, help="Destination tokenizer JSON path.")
    parser.add_argument("--vocab-size", type=int, default=4096)
    parser.add_argument("--min-freq", type=int, default=2)
    args = parser.parse_args()

    tok = train_tokenizer_from_jsonl(
        args.input,
        args.output,
        vocab_size=args.vocab_size,
        min_pair_frequency=args.min_freq,
    )
    print(f"Saved BPE tokenizer to {args.output} (vocab_size={tok.vocab_size}, merges={len(tok.merges)})")


if __name__ == "__main__":
    main()
