"""Milestone 1 Runner: End-to-End Custom BPE + BuildWiseGPT Training, Reload, Eval & Generation.

Monitors live Windows process WorkingSet / PeakWorkingSet RAM and disk consumption.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import time

import yaml

from buildwise_lm.dataset.clean_dedup import clean_and_deduplicate
from buildwise_lm.dataset.collect_internal import collect_internal_corpus
from buildwise_lm.dataset.shard_dataset import create_token_shards
from buildwise_lm.inference.engine import BuildWiseInferenceEngine
from buildwise_lm.tokenizer.train_bpe import train_tokenizer_from_jsonl
from buildwise_lm.training.evaluate import evaluate_checkpoint
from buildwise_lm.training.train import train_model


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _get_process_memory_mb() -> dict[str, float]:
    counters = _PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_PROCESS_MEMORY_COUNTERS),
        wintypes.DWORD,
    ]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    handle = kernel32.GetCurrentProcess()
    ok = psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
    if not ok:
        return {"working_set_mb": 0.0, "peak_working_set_mb": 0.0}
    return {
        "working_set_mb": round(counters.WorkingSetSize / (1024**2), 2),
        "peak_working_set_mb": round(counters.PeakWorkingSetSize / (1024**2), 2),
    }


def main() -> None:
    t0 = time.perf_counter()
    base = Path(__file__).resolve().parents[1]
    raw_jsonl = base / "data" / "raw" / "internal_corpus.jsonl"
    manifest_json = base / "data" / "manifests" / "internal_manifest.json"
    cleaned_jsonl = base / "data" / "cleaned" / "corpus_cleaned.jsonl"
    shards_dir = base / "data" / "tokenized" / "milestone1"
    ckpt_dir = base / "checkpoints" / "milestone1_nano"
    tok_json = ckpt_dir / "tokenizer.json"
    run_cfg = ckpt_dir / "run_config.yaml"

    manifest = collect_internal_corpus(raw_jsonl, manifest_json)
    clean_stats = clean_and_deduplicate(raw_jsonl, cleaned_jsonl, seed=42)
    tokenizer = train_tokenizer_from_jsonl(cleaned_jsonl, tok_json, vocab_size=1024, min_pair_frequency=2)
    shard_meta = create_token_shards(cleaned_jsonl, tok_json, shards_dir)

    # Select context_length safely below val/test shard size while demonstrating multi-layer causal attention
    min_eval_tokens = min(shard_meta["token_counts"]["val"], shard_meta["token_counts"]["test"])
    ctx_len = 128 if min_eval_tokens > 130 else max(32, min_eval_tokens - 4)

    ckpt_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "preset": "milestone1_nano_cpu",
        "seed": 42,
        "model": {
            "vocab_size": tokenizer.vocab_size,
            "context_length": ctx_len,
            "n_layers": 4,
            "n_heads": 4,
            "d_model": 192,
            "d_ff": 768,
            "dropout": 0.1,
            "bias": False,
            "tie_weights": True,
        },
        "training": {
            "micro_batch_size": 4,
            "grad_accum_steps": 4,
            "learning_rate": 0.0008,
            "min_learning_rate": 0.0001,
            "weight_decay": 0.05,
            "warmup_steps": 10,
            "max_steps": 80,
            "eval_interval": 20,
            "eval_iters": 6,
            "grad_clip": 1.0,
            "device": "cpu",
            "dtype": "float32",
        },
    }
    run_cfg.write_text(yaml.safe_dump(cfg), encoding="utf-8")

    train_summary = train_model(config_path=run_cfg, data_dir=shards_dir, checkpoint_dir=ckpt_dir)
    eval_report = evaluate_checkpoint(
        checkpoint_path=ckpt_dir / "best_model.pt",
        tokenizer_path=tok_json,
        test_shard=shards_dir / "test.bin",
        eval_iters=6,
        batch_size=4,
    )

    reloaded = BuildWiseInferenceEngine.from_checkpoint(ckpt_dir / "best_model.pt", tok_json)
    demo_prompt = "<|user|>Explain concrete curing"
    demo_output = reloaded.generate_text(demo_prompt, max_new_tokens=36, temperature=0.7, top_k=25)

    mem_usage = _get_process_memory_mb()
    ckpt_mb = round(sum(f.stat().st_size for f in ckpt_dir.rglob("*") if f.is_file()) / (1024**2), 2)
    shards_mb = round(sum(f.stat().st_size for f in shards_dir.rglob("*") if f.is_file()) / (1024**2), 3)

    report = {
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "manifest": manifest,
        "cleaning": clean_stats,
        "tokenizer_vocab_size": tokenizer.vocab_size,
        "tokenizer_merges": len(tokenizer.merges),
        "shards": shard_meta,
        "model_config": cfg["model"],
        "training_summary": train_summary,
        "evaluation": eval_report,
        "reload_demo": {"prompt": demo_prompt, "completion": demo_output},
        "resource_usage": {
            **mem_usage,
            "checkpoint_dir_mb": ckpt_mb,
            "shards_dir_mb": shards_mb,
        },
    }
    (ckpt_dir / "milestone1_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
