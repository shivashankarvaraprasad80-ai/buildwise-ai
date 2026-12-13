"""Inference engine loading BuildWiseBPETokenizer + trained BuildWiseGPT checkpoint."""

from __future__ import annotations

from pathlib import Path

import torch

from buildwise_lm.model.config import TransformerConfig
from buildwise_lm.model.transformer import BuildWiseGPT
from buildwise_lm.tokenizer.bpe_tokenizer import BuildWiseBPETokenizer


class BuildWiseInferenceEngine:
    """Self-contained autoregressive text generation wrapper (zero external LLMs)."""

    def __init__(
        self,
        *,
        model: BuildWiseGPT,
        tokenizer: BuildWiseBPETokenizer,
        device: torch.device | None = None,
    ) -> None:
        self.device = device or torch.device("cpu")
        self.model = model.to(self.device)
        self.model.eval()
        self.tokenizer = tokenizer

    @classmethod
    def from_checkpoint(
        cls,
        checkpoint_path: str | Path,
        tokenizer_path: str | Path,
        *,
        device: str = "cpu",
    ) -> "BuildWiseInferenceEngine":
        target_device = torch.device(device)
        payload = torch.load(checkpoint_path, map_location=target_device, weights_only=True)
        cfg = TransformerConfig(**payload["model_config"])
        model = BuildWiseGPT(cfg)
        model.load_state_dict(payload["model_state_dict"])
        tokenizer = BuildWiseBPETokenizer.load(tokenizer_path)
        return cls(model=model, tokenizer=tokenizer, device=target_device)

    def generate_text(
        self,
        prompt: str,
        *,
        max_new_tokens: int = 64,
        temperature: float = 0.8,
        top_k: int | None = 40,
        top_p: float | None = 0.9,
        skip_special_tokens: bool = True,
    ) -> str:
        prompt_ids = self.tokenizer.encode(prompt, add_bos=True, add_eos=False)
        max_prompt = max(1, self.model.config.context_length - 1)
        if len(prompt_ids) > max_prompt:
            prompt_ids = prompt_ids[-max_prompt:]

        input_tensor = torch.tensor([prompt_ids], dtype=torch.long, device=self.device)
        out_tensor = self.model.generate(
            input_tensor,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p,
            eos_token_id=self.tokenizer.eos_id,
        )
        new_tokens = out_tensor[0, len(prompt_ids) :].tolist()
        return self.tokenizer.decode(new_tokens, skip_special_tokens=skip_special_tokens)
