# BuildWise LM — Isolated Construction-Specialized Autoregressive Transformer

Strictly isolated research & training workspace for BuildWise AI's custom decoder-only Transformer (`BuildWiseGPT`).

## Strict Principles
- **Zero External or Pretrained LLMs:** Trained strictly from randomly initialized weights (`N(0, 0.02)`).
- **Isolated Environment:** Kept completely separate from `backend/.venv` and `render.yaml` deployment bundles.
- **Hardware Aware:** Configured for an 8 GB RAM Intel Core i5 CPU laptop (`nano` 2.6M & `micro` 6.9M presets) with a separate `small` (46.7M) preset staged for future GPU training.

## PyTorch Environment Requirement (Must Be Installed in Isolated Venv)
- Recommended Python: **3.11 or 3.12** (host currently has Python 3.14.3; verify official `torch` CPU wheel availability for your Python version before creating `.venv-ml`).
- CPU-only PyTorch wheel size: ~200–300 MB download, ~600–850 MB installed on disk (`pip install torch --index-url https://download.pytorch.org/whl/cpu`).
- Runtime dependencies: `torch`, `numpy`, `pyyaml`, `pytest`.
