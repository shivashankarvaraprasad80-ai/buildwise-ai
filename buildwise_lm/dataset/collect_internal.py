"""Collect internal 100%-owned BuildWise AI construction domain documents (Zero external LLMs).

Uses safe AST literal evaluation on backend data/engine constants so buildwise_lm stays
completely decoupled from backend runtime dependencies (FastAPI, Pandas, Pydantic, SQLAlchemy).
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"


def _eval_ast_node(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise ValueError(f"Unknown constant reference: {node.id}")
    if isinstance(node, ast.List):
        return [_eval_ast_node(el, env) for el in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_ast_node(el, env) for el in node.elts)
    if isinstance(node, ast.Dict):
        return {
            _eval_ast_node(k, env): _eval_ast_node(v, env)
            for k, v in zip(node.keys, node.values)
            if k is not None
        }
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_ast_node(node.operand, env)
    raise ValueError(f"Unsupported AST node in constant extraction: {type(node).__name__}")


def _extract_module_constants(rel_path: str, target_names: set[str]) -> dict[str, Any]:
    source = (BACKEND_ROOT / rel_path).read_text(encoding="utf-8")
    tree = ast.parse(source)
    env: dict[str, Any] = {}
    for stmt in tree.body:
        name: str | None = None
        value_node: ast.AST | None = None
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            value_node = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            name = stmt.target.id
            value_node = stmt.value

        if name and value_node is not None:
            if name in target_names or name.isupper():
                try:
                    env[name] = _eval_ast_node(value_node, env)
                except ValueError:
                    pass
    return env


def collect_internal_corpus(output_jsonl: Path, manifest_path: Path) -> dict[str, Any]:
    """Build raw JSONL corpus strictly from verified BuildWise AI Python assets."""
    kb_consts = _extract_module_constants(
        "app/data/construction_knowledge_seed.py", {"CONSTRUCTION_KNOWLEDGE_SEED"}
    )
    preset_consts = _extract_module_constants(
        "app/data/baseline_presets.py", {"BASELINE_REGIONAL_PRESETS"}
    )
    cost_consts = _extract_module_constants("app/services/cost_engine.py", {"PHASE_WEIGHTS"})
    mat_consts = _extract_module_constants("app/services/material_engine.py", {"MATERIAL_CATALOG"})

    docs: list[dict[str, Any]] = []

    # 1. Grounded Construction Knowledge Base Entries + Synthetic-Free Q&A Formatting
    for entry in kb_consts["CONSTRUCTION_KNOWLEDGE_SEED"]:
        checklist_block = "\n".join(f"- {c}" for c in entry.get("checklist_items_json", []))
        assumptions_block = " ".join(entry.get("assumptions_json", []))
        article_text = (
            f"Topic: {entry['topic']}\n"
            f"Category: {entry['category']} | Stage: {entry.get('stage_name') or 'General'} | "
            f"Region: {entry['applicable_region']}\n"
            f"Summary: {entry['summary']}\n"
            f"Engineering Guidance: {entry['detailed_guidance']}\n"
            f"Checklist:\n{checklist_block}\n"
            f"Assumptions: {assumptions_block}\n"
            f"Verification Status: {entry['verification_status']}\n"
            f"Disclaimer: {entry['engineering_disclaimer']}"
        )
        docs.append(
            {
                "doc_id": f"kb:{entry['slug']}",
                "domain_topic": entry["category"],
                "source_id": entry["source_reference"],
                "license": "BuildWise-AI-Internal-Domain-Assets",
                "text": article_text,
            }
        )

        conv_text = (
            f"<|user|>Explain {entry['topic']} for residential construction.<|eos|>\n"
            f"<|context|>{entry['summary']} Checklist: {'; '.join(entry.get('checklist_items_json', [])[:3])}<|eos|>\n"
            f"<|assistant|>{entry['detailed_guidance']} Disclaimer: {entry['engineering_disclaimer']}<|eos|>"
        )
        docs.append(
            {
                "doc_id": f"kb_qa:{entry['slug']}",
                "domain_topic": "technical_communication",
                "source_id": entry["source_reference"],
                "license": "BuildWise-AI-Internal-Domain-Assets",
                "text": conv_text,
            }
        )

    # 2. Cost Estimation Phases & Editable Regional Presets
    for phase in cost_consts["PHASE_WEIGHTS"]:
        phase_text = (
            f"Construction Phase BOQ Specification: {phase['phase']}\n"
            f"Primary Materials: {phase['primary_materials']}\n"
            f"Unit: {phase['unit']} | Conceptual Quantity Factor: {phase['qty_factor']} per sq ft\n"
            f"Material Allocation Share: {phase['material_share']*100:.1f}% | "
            f"Labour Allocation Share: {phase['labour_share']*100:.1f}%\n"
            "Note: Structural quantities require licensed civil/structural engineer drawings."
        )
        docs.append(
            {
                "doc_id": f"boq_phase:{phase['phase'].lower().replace(' ', '_')}",
                "domain_topic": "cost_estimation",
                "source_id": "backend/app/services/cost_engine.py",
                "license": "BuildWise-AI-Internal-Domain-Assets",
                "text": phase_text,
            }
        )

    for preset in preset_consts["BASELINE_REGIONAL_PRESETS"]:
        rates_str = ", ".join(f"{k}={v}" for k, v in preset["unit_rates"].items())
        preset_text = (
            f"Regional Indicative Rate Baseline: {preset['region_label']} ({preset['currency']})\n"
            f"Editable Baseline Rates: {rates_str}\n"
            f"Disclaimer: {preset['note']}"
        )
        docs.append(
            {
                "doc_id": f"preset:{preset['region_key']}",
                "domain_topic": "indian_construction_practices",
                "source_id": "backend/app/data/baseline_presets.py",
                "license": "BuildWise-AI-Internal-Domain-Assets",
                "text": preset_text,
            }
        )

    # 3. Deterministic Tool-Calling Traces (grounding BuildWiseGPT -> cost_engine)
    for area_val in (1000, 1200, 1500, 1800, 2200, 2500):
        for tier in ("basic", "standard", "premium"):
            tool_doc = (
                f"<|user|>Estimate construction cost and quantities for {area_val} sq ft {tier} residential home.<|eos|>\n"
                f'<|tool_call|>{{"engine": "cost_engine", "built_up_area_sqft": {area_val}, "quality_tier": "{tier}"}}<|eos|>\n'
                "<|assistant|>Use deterministic BOQ calculator outputs and confirm local vendor quotations plus licensed engineer structural review before execution.<|eos|>"
            )
            docs.append(
                {
                    "doc_id": f"tool_cost:{area_val}:{tier}",
                    "domain_topic": "tool_calling",
                    "source_id": "BuildWise-Deterministic-Tool-Schema",
                    "license": "BuildWise-AI-Internal-Domain-Assets",
                    "text": tool_doc,
                }
            )

    # 4. Material Catalog Trade-Offs
    for cat, tiers in mat_consts["MATERIAL_CATALOG"].items():
        for tier_name, spec in tiers.items():
            mat_text = (
                f"Construction Material Option: {spec['material_name']} (Category: {cat}, Tier: {tier_name})\n"
                f"Reference Specification: {spec['grade_or_spec']}\n"
                f"Conceptual Consumption: {spec['qty_per_sqft']} {spec['unit']} per sq ft | "
                f"Indicative Baseline Unit Cost: {spec['unit_cost']}\n"
                f"Advantages: {'; '.join(spec['pros'])}\n"
                f"Limitations: {'; '.join(spec['cons'])}\n"
                "Advisory: Verify compatibility and structural grades with a licensed engineer and obtain vendor test certificates."
            )
            docs.append(
                {
                    "doc_id": f"material:{cat}:{tier_name}",
                    "domain_topic": "construction_materials",
                    "source_id": "backend/app/services/material_engine.py",
                    "license": "BuildWise-AI-Internal-Domain-Assets",
                    "text": mat_text,
                }
            )

    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    with output_jsonl.open("w", encoding="utf-8") as fh:
        for row in docs:
            row["sha256"] = hashlib.sha256(row["text"].encode("utf-8")).hexdigest()
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "total_documents": len(docs),
        "external_llm_used": False,
        "licenses": ["BuildWise-AI-Internal-Domain-Assets"],
        "sources": sorted({d["source_id"] for d in docs}),
        "output_jsonl": str(output_jsonl),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1]
    res = collect_internal_corpus(
        base / "data" / "raw" / "internal_corpus.jsonl",
        base / "data" / "manifests" / "internal_manifest.json",
    )
    print(json.dumps(res, indent=2))
