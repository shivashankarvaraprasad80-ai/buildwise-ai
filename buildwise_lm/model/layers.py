"""Feed-Forward Network and Pre-LN Transformer Decoder Block."""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from buildwise_lm.model.attention import CausalSelfAttention
from buildwise_lm.model.config import TransformerConfig


class FeedForward(nn.Module):
    """Two-layer GELU position-wise feed-forward network."""

    def __init__(self, config: TransformerConfig) -> None:
        super().__init__()
        self.fc_in = nn.Linear(config.d_model, config.d_ff, bias=config.bias)
        self.fc_out = nn.Linear(config.d_ff, config.d_model, bias=config.bias)
        self.dropout = nn.Dropout(config.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        hidden = F.gelu(self.fc_in(x), approximate="tanh")
        return self.dropout(self.fc_out(hidden))


class DecoderBlock(nn.Module):
    """Pre-LayerNorm Transformer decoder block with residual connections."""

    def __init__(self, config: TransformerConfig) -> None:
        super().__init__()
        self.ln_1 = nn.LayerNorm(config.d_model, bias=config.bias)
        self.attn = CausalSelfAttention(config)
        self.ln_2 = nn.LayerNorm(config.d_model, bias=config.bias)
        self.mlp = FeedForward(config)

    def forward(
        self,
        x: torch.Tensor,
        *,
        past_kv: tuple[torch.Tensor, torch.Tensor] | None = None,
        use_cache: bool = False,
    ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor] | None]:
        attn_out, present_kv = self.attn(
            self.ln_1(x), past_kv=past_kv, use_cache=use_cache
        )
        x = x + attn_out
        x = x + self.mlp(self.ln_2(x))
        return x, present_kv
