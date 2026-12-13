"""Pre-flight parameter count and RAM/VRAM estimator for 8 GB RAM laptops and future GPUs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass
class MemoryEstimate:
    parameter_count: int
    weights_mb: float
    gradients_mb: float
    optimizer_states_mb: float
    activations_mb: float
    estimated_peak_mb: float
    fits_8gb_laptop: bool
    advisory: str


def estimate_transformer_parameters(model_cfg: dict[str, Any]) -> int:
    vocab_size = int(model_cfg["vocab_size"])
    ctx = int(model_cfg["context_length"])
    n_layers = int(model_cfg["n_layers"])
    d_model = int(model_cfg["d_model"])
    d_ff = int(model_cfg["d_ff"])
    bias = bool(model_cfg.get("bias", False))
    tie_weights = bool(model_cfg.get("tie_weights", True))

    tok_emb = vocab_size * d_model
    pos_emb = ctx * d_model
    lm_head = 0 if tie_weights else vocab_size * d_model

    # Per decoder block: qkv (3*d*d), out (d*d), ffn (2*d*d_ff), 2x LayerNorm (4*d)
    per_block = 4 * d_model * d_model + 2 * d_model * d_ff + 4 * d_model
    if bias:
        per_block += 4 * d_model + d_ff + d_model
    ln_final = 2 * d_model if bias else 2 * d_model

    return tok_emb + pos_emb + lm_head + n_layers * per_block + ln_final


def estimate_training_memory(
    *,
    model_cfg: dict[str, Any],
    micro_batch_size: int = 4,
    dtype: str = "float32",
    system_ram_budget_mb: float = 3500.0,
) -> MemoryEstimate:
    """Estimate static and activation memory in MB prior to launching PyTorch training."""
    params = estimate_transformer_parameters(model_cfg)
    bytes_per_param = 4 if dtype in ("float32", "fp32") else 2

    weights_mb = (params * bytes_per_param) / (1024**2)
    gradients_mb = (params * bytes_per_param) / (1024**2)
    # AdamW keeps m and v in FP32 (8 bytes per parameter)
    optimizer_mb = (params * 8) / (1024**2)

    b = int(micro_batch_size)
    t = int(model_cfg["context_length"])
    l = int(model_cfg["n_layers"])
    h = int(model_cfg["n_heads"])
    d = int(model_cfg["d_model"])
    dff = int(model_cfg["d_ff"])
    v = int(model_cfg["vocab_size"])

    # Activation tensors across layers (attn scores B*H*T*T + QKV + FFN hidden + residual + logits)
    attn_scores_bytes = b * h * t * t * bytes_per_param * 2
    layer_acts_bytes = b * t * (5 * d + 2 * dff) * bytes_per_param + attn_scores_bytes
    logits_bytes = b * t * v * bytes_per_param * 2  # logits + cross-entropy buffer
    runtime_overhead_mb = 280.0
    activations_mb = (l * layer_acts_bytes + logits_bytes) / (1024**2)

    peak_mb = weights_mb + gradients_mb + optimizer_mb + activations_mb + runtime_overhead_mb
    fits = peak_mb <= system_ram_budget_mb
    advisory = (
        f"Safe for 8 GB laptop (est. peak {peak_mb:.1f} MB vs {system_ram_budget_mb:.0f} MB budget)."
        if fits
        else f"Exceeds 8 GB laptop budget ({peak_mb:.1f} MB > {system_ram_budget_mb:.0f} MB); reduce micro_batch_size, context_length, or use a GPU."
    )
    return MemoryEstimate(
        parameter_count=params,
        weights_mb=round(weights_mb, 2),
        gradients_mb=round(gradients_mb, 2),
        optimizer_states_mb=round(optimizer_mb, 2),
        activations_mb=round(activations_mb, 2),
        estimated_peak_mb=round(peak_mb, 2),
        fits_8gb_laptop=fits,
        advisory=advisory,
    )


def estimate_from_yaml(config_path: str | Path) -> MemoryEstimate:
    raw = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    tr = raw.get("training", {})
    return estimate_training_memory(
        model_cfg=raw["model"],
        micro_batch_size=int(tr.get("micro_batch_size", 4)),
        dtype=str(tr.get("dtype", "float32")),
    )


if __name__ == "__main__":
    import json
    import sys

    cfg_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "configs" / "model_micro_cpu.yaml"
    est = estimate_from_yaml(cfg_file)
    print(json.dumps(est.__dict__, indent=2))
