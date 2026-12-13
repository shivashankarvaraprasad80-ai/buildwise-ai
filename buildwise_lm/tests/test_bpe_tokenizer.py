from pathlib import Path

from buildwise_lm.tokenizer.bpe_tokenizer import BuildWiseBPETokenizer


def test_bpe_training_roundtrip_compression_and_persistence(tmp_path: Path):
    corpus = [
        "Foundation concrete pouring requires clean excavation, PCC leveling bed, and moisture curing for cement hydration.",
        "Estimated cost for 1800 sq ft G+1 house in Hyderabad is ₹25,00,000 using Fe 500D steel and AAC blocks.",
        "<|user|>Compare cement tiers for 30×40 ft plot.<|eos|>\n<|assistant|>PPC reduces heat of hydration; OPC 53 offers early strength.<|eos|>",
    ] * 8

    tok = BuildWiseBPETokenizer.train_from_texts(corpus, vocab_size=600, min_pair_frequency=2)
    assert tok.vocab_size > 265
    assert tok.vocab_size <= 600

    sample = "<|user|>Cost for 1800 sq ft in Hyderabad: ₹25,00,000 (30×40 ft)?<|eos|>"
    encoded = tok.encode(sample, add_bos=True, add_eos=True)
    assert encoded[0] == tok.bos_id
    assert encoded[-1] == tok.eos_id
    assert tok.special_to_id["<|user|>"] in encoded

    # Compression ratio check vs raw UTF-8 bytes
    raw_len = len(sample.encode("utf-8"))
    assert len(encoded) < raw_len

    decoded = tok.decode(encoded, skip_special_tokens=False)
    assert decoded == f"<|bos|>{sample}<|eos|>"

    clean_decoded = tok.decode(encoded, skip_special_tokens=True)
    assert clean_decoded == "Cost for 1800 sq ft in Hyderabad: ₹25,00,000 (30×40 ft)?"

    save_path = tmp_path / "tokenizer.json"
    tok.save(save_path)
    reloaded = BuildWiseBPETokenizer.load(save_path)
    assert reloaded.vocab_size == tok.vocab_size
    assert reloaded.encode(sample) == tok.encode(sample)
