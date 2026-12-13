"""From-scratch Byte-Level BPE Tokenizer for Construction-Domain Text & Tool Payloads.

Design properties:
- Zero external tokenizer packages or pretrained vocabularies.
- Lossless UTF-8 round-trip via 256 base byte tokens (supports ₹, ×, dimensions, JSON, code).
- Word-frequency-indexed BPE merge learning for fast CPU training on 8 GB RAM laptops.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
from typing import Iterable

SPECIAL_TOKENS: tuple[str, ...] = (
    "<|pad|>",
    "<|bos|>",
    "<|eos|>",
    "<|system|>",
    "<|user|>",
    "<|context|>",
    "<|assistant|>",
    "<|tool_call|>",
    "<|tool_result|>",
)

PRETOKEN_PATTERN = re.compile(r" ?[A-Za-z]+| ?[0-9]+| ?[^\sA-Za-z0-9]+|\s+")


def _split_with_specials(text: str, special_tokens: tuple[str, ...]) -> list[tuple[bool, str]]:
    if not text:
        return []
    escaped = sorted((re.escape(tok) for tok in special_tokens), key=len, reverse=True)
    pattern = re.compile("(" + "|".join(escaped) + ")")
    parts: list[tuple[bool, str]] = []
    special_set = set(special_tokens)
    for chunk in pattern.split(text):
        if not chunk:
            continue
        parts.append((chunk in special_set, chunk))
    return parts


class BuildWiseBPETokenizer:
    """Custom Byte-Level Byte-Pair Encoding tokenizer with special chat/tool tokens."""

    def __init__(
        self,
        *,
        special_tokens: tuple[str, ...] = SPECIAL_TOKENS,
        merges: list[tuple[int, int, int]] | None = None,
    ) -> None:
        self.special_tokens: tuple[str, ...] = tuple(special_tokens)
        self.special_to_id: dict[str, int] = {
            tok: idx for idx, tok in enumerate(self.special_tokens)
        }
        self.id_to_special: dict[int, str] = {
            idx: tok for idx, tok in enumerate(self.special_tokens)
        }

        self.byte_offset: int = len(self.special_tokens)
        self.id_to_bytes: dict[int, bytes] = {
            self.byte_offset + b: bytes([b]) for b in range(256)
        }
        self.merges: list[tuple[int, int, int]] = []
        self.merge_ranks: dict[tuple[int, int], int] = {}

        if merges:
            for a, b, new_id in merges:
                self._register_merge(int(a), int(b), int(new_id))

    @property
    def pad_id(self) -> int:
        return self.special_to_id["<|pad|>"]

    @property
    def bos_id(self) -> int:
        return self.special_to_id["<|bos|>"]

    @property
    def eos_id(self) -> int:
        return self.special_to_id["<|eos|>"]

    @property
    def vocab_size(self) -> int:
        return self.byte_offset + 256 + len(self.merges)

    def _register_merge(self, a: int, b: int, new_id: int) -> None:
        self.merges.append((a, b, new_id))
        self.merge_ranks[(a, b)] = new_id
        self.id_to_bytes[new_id] = self.id_to_bytes[a] + self.id_to_bytes[b]

    @classmethod
    def train_from_texts(
        cls,
        texts: Iterable[str],
        *,
        vocab_size: int = 4096,
        min_pair_frequency: int = 2,
        special_tokens: tuple[str, ...] = SPECIAL_TOKENS,
    ) -> "BuildWiseBPETokenizer":
        """Learn BPE merge rules from raw domain texts using word-frequency counting."""
        tok = cls(special_tokens=special_tokens)
        min_vocab = tok.byte_offset + 256
        if vocab_size < min_vocab:
            raise ValueError(f"vocab_size must be at least {min_vocab} (specials + 256 bytes)")

        word_counts: Counter[tuple[int, ...]] = Counter()
        for text in texts:
            for is_special, segment in _split_with_specials(text, tok.special_tokens):
                if is_special:
                    continue
                for pretok in PRETOKEN_PATTERN.findall(segment):
                    raw_bytes = pretok.encode("utf-8")
                    if len(raw_bytes) == 0:
                        continue
                    token_seq = tuple(tok.byte_offset + b for b in raw_bytes)
                    word_counts[token_seq] += 1

        next_id = min_vocab
        max_merges = vocab_size - min_vocab

        for _ in range(max_merges):
            pair_freqs: Counter[tuple[int, int]] = Counter()
            for seq, freq in word_counts.items():
                if len(seq) < 2:
                    continue
                for i in range(len(seq) - 1):
                    pair_freqs[(seq[i], seq[i + 1])] += freq

            if not pair_freqs:
                break

            best_pair, best_freq = pair_freqs.most_common(1)[0]
            if best_freq < min_pair_frequency:
                break

            a, b = best_pair
            tok._register_merge(a, b, next_id)

            updated_counts: Counter[tuple[int, ...]] = Counter()
            for seq, freq in word_counts.items():
                if len(seq) < 2:
                    updated_counts[seq] += freq
                    continue
                merged: list[int] = []
                i = 0
                n = len(seq)
                while i < n:
                    if i + 1 < n and seq[i] == a and seq[i + 1] == b:
                        merged.append(next_id)
                        i += 2
                    else:
                        merged.append(seq[i])
                        i += 1
                updated_counts[tuple(merged)] += freq

            word_counts = updated_counts
            next_id += 1

        return tok

    def _encode_chunk(self, chunk: str) -> list[int]:
        ids: list[int] = []
        for pretok in PRETOKEN_PATTERN.findall(chunk):
            seq = [self.byte_offset + b for b in pretok.encode("utf-8")]
            while len(seq) >= 2:
                best_idx = -1
                best_rank = None
                for i in range(len(seq) - 1):
                    pair = (seq[i], seq[i + 1])
                    rank = self.merge_ranks.get(pair)
                    if rank is not None and (best_rank is None or rank < best_rank):
                        best_rank = rank
                        best_idx = i
                if best_idx == -1 or best_rank is None:
                    break
                seq = seq[:best_idx] + [best_rank] + seq[best_idx + 2 :]
            ids.extend(seq)
        return ids

    def encode(
        self,
        text: str,
        *,
        add_bos: bool = False,
        add_eos: bool = False,
    ) -> list[int]:
        tokens: list[int] = [self.bos_id] if add_bos else []
        for is_special, segment in _split_with_specials(text, self.special_tokens):
            if is_special:
                tokens.append(self.special_to_id[segment])
            else:
                tokens.extend(self._encode_chunk(segment))
        if add_eos:
            tokens.append(self.eos_id)
        return tokens

    def decode(self, token_ids: Iterable[int], *, skip_special_tokens: bool = False) -> str:
        byte_parts: list[bytes] = []
        out_chunks: list[str] = []

        def flush_bytes() -> None:
            if byte_parts:
                out_chunks.append(b"".join(byte_parts).decode("utf-8", errors="replace"))
                byte_parts.clear()

        for tid in token_ids:
            tid_int = int(tid)
            if tid_int in self.id_to_special:
                if skip_special_tokens:
                    continue
                flush_bytes()
                out_chunks.append(self.id_to_special[tid_int])
            elif tid_int in self.id_to_bytes:
                byte_parts.append(self.id_to_bytes[tid_int])
        flush_bytes()
        return "".join(out_chunks)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format": "buildwise_byte_bpe_v1",
            "special_tokens": list(self.special_tokens),
            "vocab_size": self.vocab_size,
            "merges": [[a, b, new_id] for a, b, new_id in self.merges],
        }
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "BuildWiseBPETokenizer":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        specials = tuple(payload["special_tokens"])
        merges = [(int(a), int(b), int(new_id)) for a, b, new_id in payload["merges"]]
        return cls(special_tokens=specials, merges=merges)
