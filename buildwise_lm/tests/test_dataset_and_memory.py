import json
from pathlib import Path

import numpy as np

from buildwise_lm.dataset.clean_dedup import clean_and_deduplicate
from buildwise_lm.dataset.collect_internal import collect_internal_corpus
from buildwise_lm.dataset.shard_dataset import create_token_shards
from buildwise_lm.tokenizer.train_bpe import train_tokenizer_from_jsonl
from buildwise_lm.training.memory_estimator import estimate_from_yaml


def test_internal_corpus_cleaning_tokenizer_and_sharding(tmp_path: Path):
    raw_jsonl = tmp_path / "raw.jsonl"
    manifest_json = tmp_path / "manifest.json"
    cleaned_jsonl = tmp_path / "cleaned.jsonl"
    tok_json = tmp_path / "tokenizer.json"
    shards_dir = tmp_path / "shards"

    manifest = collect_internal_corpus(raw_jsonl, manifest_json)
    assert manifest["total_documents"] >= 50
    assert manifest["external_llm_used"] is False

    # Append a duplicate and PII sample to verify cleaning + deduplication
    with raw_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "doc_id": "pii_test",
                    "text": "Contact engineer@example.com with api_key=SECRET123 about concrete curing principles across slabs and beams.",
                }
            )
            + "\n"
        )
        fh.write(
            json.dumps(
                {
                    "doc_id": "pii_dup",
                    "text": "Contact engineer@example.com with api_key=SECRET123 about concrete curing principles across slabs and beams.",
                }
            )
            + "\n"
        )

    clean_stats = clean_and_deduplicate(raw_jsonl, cleaned_jsonl)
    assert clean_stats["skipped_exact_dup"] >= 1
    assert clean_stats["train_docs"] >= 35
    assert clean_stats["val_docs"] >= 1
    assert clean_stats["test_docs"] >= 1

    cleaned_text = cleaned_jsonl.read_text(encoding="utf-8")
    assert "engineer@example.com" not in cleaned_text
    assert "SECRET123" not in cleaned_text

    tok = train_tokenizer_from_jsonl(cleaned_jsonl, tok_json, vocab_size=1024, min_pair_frequency=2)
    assert tok.vocab_size > 265

    shard_meta = create_token_shards(cleaned_jsonl, tok_json, shards_dir)
    assert shard_meta["token_counts"]["train"] > 500
    assert shard_meta["token_counts"]["val"] > 50
    arr = np.memmap(shards_dir / "train.bin", dtype=np.uint16, mode="r")
    assert len(arr) == shard_meta["token_counts"]["train"]


def test_memory_estimator_cpu_presets():
    base = Path(__file__).resolve().parents[1]
    nano = estimate_from_yaml(base / "configs" / "model_nano_smoke.yaml")
    micro = estimate_from_yaml(base / "configs" / "model_micro_cpu.yaml")
    gpu_small = estimate_from_yaml(base / "configs" / "model_small_gpu.yaml")

    assert nano.fits_8gb_laptop is True
    assert 2_000_000 < nano.parameter_count < 3_500_000

    assert micro.fits_8gb_laptop is True
    assert 6_000_000 < micro.parameter_count < 8_000_000
    assert micro.estimated_peak_mb < 1500.0

    assert gpu_small.parameter_count > 40_000_000
    assert gpu_small.fits_8gb_laptop is False
