"""From-scratch PyTorch training loop for BuildWiseGPT with AdamW, cosine LR, and checkpointing."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
import yaml

from buildwise_lm.model.config import TransformerConfig
from buildwise_lm.model.transformer import BuildWiseGPT
from buildwise_lm.training.memory_estimator import estimate_training_memory


def load_shard_batch(
    shard_path: Path,
    *,
    batch_size: int,
    context_length: int,
    device: torch.device,
    rng: np.random.Generator,
) -> tuple[torch.Tensor, torch.Tensor]:
    data = np.memmap(shard_path, dtype=np.uint16, mode="r")
    if len(data) <= context_length + 1:
        raise ValueError(
            f"Shard {shard_path} has only {len(data)} tokens; needs > context_length + 1 ({context_length + 1})."
        )
    max_start = len(data) - context_length - 1
    starts = rng.integers(0, max_start, size=batch_size)
    x_np = np.stack([data[s : s + context_length] for s in starts]).astype(np.int64)
    y_np = np.stack([data[s + 1 : s + 1 + context_length] for s in starts]).astype(np.int64)
    return (
        torch.from_numpy(x_np).to(device),
        torch.from_numpy(y_np).to(device),
    )


def get_cosine_lr(
    step: int,
    *,
    max_lr: float,
    min_lr: float,
    warmup_steps: int,
    max_steps: int,
) -> float:
    if step < warmup_steps:
        return max_lr * float(step + 1) / float(max(1, warmup_steps))
    if step >= max_steps:
        return min_lr
    progress = float(step - warmup_steps) / float(max(1, max_steps - warmup_steps))
    coeff = 0.5 * (1.0 + math.cos(math.pi * progress))
    return min_lr + coeff * (max_lr - min_lr)


def configure_adamw(model: BuildWiseGPT, *, lr: float, weight_decay: float) -> torch.optim.AdamW:
    decay_params = [p for n, p in model.named_parameters() if p.requires_grad and p.dim() >= 2]
    no_decay_params = [p for n, p in model.named_parameters() if p.requires_grad and p.dim() < 2]
    groups = [
        {"params": decay_params, "weight_decay": weight_decay},
        {"params": no_decay_params, "weight_decay": 0.0},
    ]
    return torch.optim.AdamW(groups, lr=lr, betas=(0.9, 0.95), eps=1e-8)


@torch.no_grad()
def evaluate_split(
    model: BuildWiseGPT,
    shard_path: Path,
    *,
    batch_size: int,
    context_length: int,
    eval_iters: int,
    device: torch.device,
    seed: int = 1234,
) -> dict[str, float]:
    model.eval()
    rng = np.random.default_rng(seed)
    losses: list[float] = []
    for _ in range(eval_iters):
        xb, yb = load_shard_batch(
            shard_path,
            batch_size=batch_size,
            context_length=context_length,
            device=device,
            rng=rng,
        )
        _, loss, _ = model(xb, targets=yb)
        if loss is not None:
            losses.append(float(loss.item()))
    model.train()
    avg_loss = float(np.mean(losses)) if losses else 0.0
    ppl = float(math.exp(min(avg_loss, 20.0)))
    return {"loss": round(avg_loss, 4), "perplexity": round(ppl, 2)}


def save_checkpoint(
    path: Path,
    *,
    model: BuildWiseGPT,
    optimizer: torch.optim.Optimizer,
    step: int,
    best_val_loss: float,
    metrics: list[dict[str, Any]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    torch.save(
        {
            "model_config": model.config.to_dict(),
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "step": step,
            "best_val_loss": best_val_loss,
            "metrics_history": metrics,
        },
        tmp_path,
    )
    tmp_path.replace(path)


def train_model(
    *,
    config_path: Path,
    data_dir: Path,
    checkpoint_dir: Path,
    resume_from: Path | None = None,
    enforce_ram_limit: bool = True,
) -> dict[str, Any]:
    raw_cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    seed = int(raw_cfg.get("seed", 42))
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)

    model_cfg = TransformerConfig(**raw_cfg["model"])
    tr_cfg = raw_cfg["training"]

    mem = estimate_training_memory(
        model_cfg=model_cfg.to_dict(),
        micro_batch_size=int(tr_cfg.get("micro_batch_size", 4)),
        dtype=str(tr_cfg.get("dtype", "float32")),
    )
    if enforce_ram_limit and not mem.fits_8gb_laptop:
        raise MemoryError(mem.advisory)

    device = torch.device(str(tr_cfg.get("device", "cpu")))
    model = BuildWiseGPT(model_cfg).to(device)
    optimizer = configure_adamw(
        model,
        lr=float(tr_cfg["learning_rate"]),
        weight_decay=float(tr_cfg.get("weight_decay", 0.1)),
    )

    start_step = 0
    best_val_loss = float("inf")
    metrics_history: list[dict[str, Any]] = []

    if resume_from and resume_from.exists():
        ckpt = torch.load(resume_from, map_location=device, weights_only=True)
        model.load_state_dict(ckpt["model_state_dict"])
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
        start_step = int(ckpt["step"]) + 1
        best_val_loss = float(ckpt.get("best_val_loss", float("inf")))
        metrics_history = list(ckpt.get("metrics_history", []))

    train_bin = data_dir / "train.bin"
    val_bin = data_dir / "val.bin"
    micro_batch = int(tr_cfg["micro_batch_size"])
    grad_accum = int(tr_cfg["grad_accum_steps"])
    max_steps = int(tr_cfg["max_steps"])
    eval_interval = int(tr_cfg["eval_interval"])
    eval_iters = int(tr_cfg["eval_iters"])
    grad_clip = float(tr_cfg.get("grad_clip", 1.0))

    model.train()
    for step in range(start_step, max_steps):
        lr = get_cosine_lr(
            step,
            max_lr=float(tr_cfg["learning_rate"]),
            min_lr=float(tr_cfg["min_learning_rate"]),
            warmup_steps=int(tr_cfg["warmup_steps"]),
            max_steps=max_steps,
        )
        for group in optimizer.param_groups:
            group["lr"] = lr

        optimizer.zero_grad(set_to_none=True)
        accum_loss = 0.0
        for _ in range(grad_accum):
            xb, yb = load_shard_batch(
                train_bin,
                batch_size=micro_batch,
                context_length=model_cfg.context_length,
                device=device,
                rng=rng,
            )
            _, loss, _ = model(xb, targets=yb)
            assert loss is not None
            scaled = loss / float(grad_accum)
            scaled.backward()
            accum_loss += float(scaled.item())

        if grad_clip > 0:
            torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        optimizer.step()

        if step % eval_interval == 0 or step == max_steps - 1:
            val_metrics = evaluate_split(
                model,
                val_bin,
                batch_size=micro_batch,
                context_length=model_cfg.context_length,
                eval_iters=eval_iters,
                device=device,
            )
            record = {
                "step": step,
                "lr": round(lr, 6),
                "train_loss": round(accum_loss, 4),
                "val_loss": val_metrics["loss"],
                "val_perplexity": val_metrics["perplexity"],
            }
            metrics_history.append(record)
            save_checkpoint(
                checkpoint_dir / "latest_checkpoint.pt",
                model=model,
                optimizer=optimizer,
                step=step,
                best_val_loss=min(best_val_loss, val_metrics["loss"]),
                metrics=metrics_history,
            )
            if val_metrics["loss"] < best_val_loss:
                best_val_loss = val_metrics["loss"]
                save_checkpoint(
                    checkpoint_dir / "best_model.pt",
                    model=model,
                    optimizer=optimizer,
                    step=step,
                    best_val_loss=best_val_loss,
                    metrics=metrics_history,
                )

    summary = {
        "preset": raw_cfg.get("preset", "custom"),
        "parameter_count": model.parameter_count(),
        "memory_estimate": mem.__dict__,
        "best_val_loss": best_val_loss,
        "metrics_history": metrics_history,
    }
    (checkpoint_dir / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Train BuildWiseGPT from random weights.")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--checkpoint-dir", type=Path, required=True)
    parser.add_argument("--resume", type=Path, default=None)
    args = parser.parse_args()
    out = train_model(
        config_path=args.config,
        data_dir=args.data_dir,
        checkpoint_dir=args.checkpoint_dir,
        resume_from=args.resume,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
