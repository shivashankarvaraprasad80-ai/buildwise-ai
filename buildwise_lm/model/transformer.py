"""BuildWiseGPT: Decoder-only Autoregressive Transformer Language Model."""

from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

from buildwise_lm.model.config import TransformerConfig
from buildwise_lm.model.layers import DecoderBlock


class BuildWiseGPT(nn.Module):
    """Decoder-only Transformer initialized strictly from random weights."""

    def __init__(self, config: TransformerConfig) -> None:
        super().__init__()
        self.config = config

        self.token_embedding = nn.Embedding(config.vocab_size, config.d_model)
        self.position_embedding = nn.Embedding(config.context_length, config.d_model)
        self.emb_dropout = nn.Dropout(config.dropout)

        self.blocks = nn.ModuleList([DecoderBlock(config) for _ in range(config.n_layers)])
        self.ln_final = nn.LayerNorm(config.d_model, bias=config.bias)
        self.lm_head = nn.Linear(config.d_model, config.vocab_size, bias=False)

        if config.tie_weights:
            self.lm_head.weight = self.token_embedding.weight

        self.apply(self._init_weights)
        # Scale residual output projections by 1/sqrt(2 * n_layers) for stable deep training
        proj_std = 0.02 / math.sqrt(2.0 * config.n_layers)
        for name, param in self.named_parameters():
            if name.endswith("out_proj.weight") or name.endswith("fc_out.weight"):
                nn.init.normal_(param, mean=0.0, std=proj_std)

    @staticmethod
    def _init_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def parameter_count(self, *, unique_only: bool = True) -> int:
        if not unique_only:
            return sum(p.numel() for p in self.parameters())
        seen: set[int] = set()
        total = 0
        for p in self.parameters():
            pid = id(p)
            if pid not in seen:
                seen.add(pid)
                total += p.numel()
        return total

    def forward(
        self,
        input_ids: torch.Tensor,
        *,
        targets: torch.Tensor | None = None,
        past_kvs: list[tuple[torch.Tensor, torch.Tensor]] | None = None,
        use_cache: bool = False,
    ) -> tuple[torch.Tensor, torch.Tensor | None, list[tuple[torch.Tensor, torch.Tensor]] | None]:
        bsz, seq_len = input_ids.shape
        past_len = past_kvs[0][0].size(2) if past_kvs else 0
        if past_len + seq_len > self.config.context_length:
            raise ValueError(
                f"Sequence length ({past_len + seq_len}) exceeds context_length ({self.config.context_length})."
            )

        positions = torch.arange(
            past_len, past_len + seq_len, dtype=torch.long, device=input_ids.device
        )
        x = self.token_embedding(input_ids) + self.position_embedding(positions)
        x = self.emb_dropout(x)

        new_kvs: list[tuple[torch.Tensor, torch.Tensor]] | None = [] if use_cache else None
        for idx, block in enumerate(self.blocks):
            layer_past = past_kvs[idx] if past_kvs is not None else None
            x, present = block(x, past_kv=layer_past, use_cache=use_cache)
            if use_cache and new_kvs is not None and present is not None:
                new_kvs.append(present)

        x = self.ln_final(x)

        if targets is not None:
            logits = self.lm_head(x)
            loss = F.cross_entropy(
                logits.view(-1, logits.size(-1)),
                targets.reshape(-1),
                ignore_index=self.config.pad_token_id,
            )
            return logits, loss, new_kvs

        # During inference without targets, projecting only the last step saves compute
        logits = self.lm_head(x[:, [-1], :])
        return logits, None, new_kvs

    @torch.no_grad()
    def generate(
        self,
        prompt_ids: torch.Tensor,
        *,
        max_new_tokens: int = 64,
        temperature: float = 0.8,
        top_k: int | None = 40,
        top_p: float | None = 0.9,
        eos_token_id: int | None = None,
    ) -> torch.Tensor:
        """Autoregressively generate continuation tokens from a batched prompt tensor (B, T)."""
        was_training = self.training
        self.eval()
        generated = prompt_ids
        past_kvs: list[tuple[torch.Tensor, torch.Tensor]] | None = None

        try:
            for _ in range(max_new_tokens):
                if generated.size(1) >= self.config.context_length:
                    # Slide window when hitting context_length and clear KV cache
                    generated_cond = generated[:, -self.config.context_length + 1 :]
                    past_kvs = None
                    step_input = generated_cond
                elif past_kvs is None:
                    step_input = generated
                else:
                    step_input = generated[:, [-1]]

                logits, _, past_kvs = self(step_input, past_kvs=past_kvs, use_cache=True)
                next_logits = logits[:, -1, :]

                if temperature <= 0.0:
                    next_token = torch.argmax(next_logits, dim=-1, keepdim=True)
                else:
                    next_logits = next_logits / temperature
                    if top_k is not None and top_k > 0:
                        k = min(top_k, next_logits.size(-1))
                        thresh = torch.topk(next_logits, k, dim=-1).values[:, [-1]]
                        next_logits = next_logits.masked_fill(next_logits < thresh, float("-inf"))

                    if top_p is not None and 0.0 < top_p < 1.0:
                        sorted_logits, sorted_indices = torch.sort(next_logits, descending=True, dim=-1)
                        cum_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
                        remove_mask = cum_probs > top_p
                        remove_mask[:, 1:] = remove_mask[:, :-1].clone()
                        remove_mask[:, 0] = False
                        sorted_logits = sorted_logits.masked_fill(remove_mask, float("-inf"))
                        next_logits = torch.zeros_like(next_logits).scatter(-1, sorted_indices, sorted_logits)

                    probs = F.softmax(next_logits, dim=-1)
                    next_token = torch.multinomial(probs, num_samples=1)

                generated = torch.cat([generated, next_token], dim=1)
                if eos_token_id is not None and bool((next_token == eos_token_id).all()):
                    break
        finally:
            if was_training:
                self.train()

        return generated
