from pathlib import Path

import pytest
import yaml

torch = pytest.importorskip("torch")

from buildwise_lm.dataset.clean_dedup import clean_and_deduplicate
from buildwise_lm.dataset.collect_internal import collect_internal_corpus
from buildwise_lm.dataset.shard_dataset import create_token_shards
from buildwise_lm.inference.engine import BuildWiseInferenceEngine
from buildwise_lm.model.config import TransformerConfig
from buildwise_lm.model.transformer import BuildWiseGPT
from buildwise_lm.tokenizer.train_bpe import train_tokenizer_from_jsonl
from buildwise_lm.training.evaluate import evaluate_checkpoint
from buildwise_lm.training.train import train_model


def test_transformer_forward_kv_cache_and_generation():
    cfg = TransformerConfig(
        vocab_size=512,
        context_length=64,
        n_layers=2,
        n_heads=4,
        d_model=64,
        d_ff=256,
        dropout=0.0,
    )
    model = BuildWiseGPT(cfg)
    model.eval()

    x = torch.randint(0, cfg.vocab_size, (2, 10))
    targets = torch.randint(0, cfg.vocab_size, (2, 10))
    logits, loss, _ = model(x, targets=targets)
    assert logits.shape == (2, 10, cfg.vocab_size)
    assert loss is not None and float(loss.item()) > 0.0

    # KV-cache parity check
    logits_full, _, _ = model(x)
    _, _, kvs = model(x[:, :-1], use_cache=True)
    logits_cached, _, _ = model(x[:, [-1]], past_kvs=kvs, use_cache=True)
    assert torch.allclose(logits_full[:, -1, :], logits_cached[:, -1, :], atol=1e-4)

    out = model.generate(x[:, :4], max_new_tokens=6, temperature=0.8, top_k=20)
    assert out.shape == (2, 10)


def test_end_to_end_training_checkpoint_reload_eval_and_inference(tmp_path: Path):
    raw_jsonl = tmp_path / "raw.jsonl"
    manifest_json = tmp_path / "manifest.json"
    cleaned_jsonl = tmp_path / "cleaned.jsonl"
    tok_json = tmp_path / "tokenizer.json"
    shards_dir = tmp_path / "shards"
    ckpt_dir = tmp_path / "checkpoints"
    cfg_yaml = tmp_path / "nano_test.yaml"

    collect_internal_corpus(raw_jsonl, manifest_json)
    clean_and_deduplicate(raw_jsonl, cleaned_jsonl)
    tok = train_tokenizer_from_jsonl(cleaned_jsonl, tok_json, vocab_size=1024, min_pair_frequency=2)
    create_token_shards(cleaned_jsonl, tok_json, shards_dir)

    cfg_yaml.write_text(
        yaml.safe_dump(
            {
                "preset": "nano_test",
                "seed": 7,
                "model": {
                    "vocab_size": tok.vocab_size,
                    "context_length": 64,
                    "n_layers": 2,
                    "n_heads": 4,
                    "d_model": 64,
                    "d_ff": 256,
                    "dropout": 0.0,
                    "bias": False,
                    "tie_weights": True,
                },
                "training": {
                    "micro_batch_size": 2,
                    "grad_accum_steps": 2,
                    "learning_rate": 0.001,
                    "min_learning_rate": 0.0002,
                    "weight_decay": 0.05,
                    "warmup_steps": 2,
                    "max_steps": 12,
                    "eval_interval": 6,
                    "eval_iters": 2,
                    "grad_clip": 1.0,
                    "device": "cpu",
                    "dtype": "float32",
                },
            }
        ),
        encoding="utf-8",
    )

    summary = train_model(config_path=cfg_yaml, data_dir=shards_dir, checkpoint_dir=ckpt_dir)
    assert len(summary["metrics_history"]) >= 2
    assert (ckpt_dir / "best_model.pt").is_file()

    eval_report = evaluate_checkpoint(
        checkpoint_path=ckpt_dir / "best_model.pt",
        tokenizer_path=tok_json,
        test_shard=shards_dir / "test.bin",
        eval_iters=2,
        batch_size=2,
    )
    assert eval_report["test_loss"] > 0.0
    assert eval_report["test_perplexity"] > 1.0

    engine = BuildWiseInferenceEngine.from_checkpoint(ckpt_dir / "best_model.pt", tok_json)
    text = engine.generate_text("Construction Phase BOQ", max_new_tokens=16, temperature=0.8)
    assert isinstance(text, str)
