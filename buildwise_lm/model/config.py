"""Configuration dataclass for BuildWiseGPT decoder-only Transformer."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass
class TransformerConfig:
    vocab_size: int = 8192
    context_length: int = 256
    n_layers: int = 6
    n_heads: int = 4
    d_model: int = 256
    d_ff: int = 1024
    dropout: float = 0.1
    bias: bool = False
    tie_weights: bool = True
    pad_token_id: int = 0

    def __post_init__(self) -> None:
        if self.d_model % self.n_heads != 0:
            raise ValueError(
                f"d_model ({self.d_model}) must be divisible by n_heads ({self.n_heads})"
            )
        if self.vocab_size < 265:
            raise ValueError("vocab_size must be at least 265 (special tokens + 256 byte tokens)")

    @property
    def head_dim(self) -> int:
        return self.d_model // self.n_heads

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "TransformerConfig":
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        model_cfg = raw.get("model", raw)
        return cls(**model_cfg)
