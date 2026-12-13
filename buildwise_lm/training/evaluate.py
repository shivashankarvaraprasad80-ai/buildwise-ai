"""Checkpoint evaluation: held-out loss, perplexity, and domain generation probes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import torch

from buildwise_lm.inference.engine import BuildWiseInferenceEngine
from buildwise_lm.training.train import evaluate_split


def evaluate_checkpoint(
    *,
    checkpoint_path: Path,
    tokenizer_path: Path,
    test_shard: Path,
    eval_iters: int = 20,
    batch_size: int = 4,
) -> dict[str, Any]:
    engine = BuildWiseInferenceEngine.from_checkpoint(checkpoint_path, tokenizer_path)
    metrics = evaluate_split(
        engine.model,
        test_shard,
        batch_size=batch_size,
        context_length=engine.model.config.context_length,
        eval_iters=eval_iters,
        device=engine.device,
    )
    sample_prompts = [
        "<|user|>Explain concrete curing for residential construction.<|eos|>\n<|assistant|>",
        "Construction Phase BOQ Specification: Foundation",
    ]
    generations = [
        {
            "prompt": p,
            "generated_text": engine.generate_text(p, max_new_tokens=48, temperature=0.7),
        }
        for p in sample_prompts
    ]
    return {
        "checkpoint": str(checkpoint_path),
        "parameter_count": engine.model.parameter_count(),
        "test_loss": metrics["loss"],
        "test_perplexity": metrics["perplexity"],
        "sample_generations": generations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate saved BuildWiseGPT checkpoint.")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--test-shard", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate_checkpoint(
        checkpoint_path=args.checkpoint,
        tokenizer_path=args.tokenizer,
        test_shard=args.test_shard,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
