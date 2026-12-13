"""Deterministic Assistant Adapters (LLM-Free Construction Intelligence).

Connects BuildWise AI Assistant directly to:
- PostgreSQL Construction Knowledge Retrieval Engine (knowledge_service)
- Cost Estimation & 10-Phase BOQ Engine (cost_engine)
- Smart House Planner Engine (planning_engine)
- Material Advisor Engine (material_engine)
- User-owned Project Monitoring & Financial records (PostgreSQL)

Guarantees provenance tagging and refuses to fabricate missing numbers or unverified specs.
"""

from __future__ import annotations

from decimal import Decimal
import re
from typing import Any
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.data.baseline_presets import BASELINE_REGIONAL_PRESETS
from app.models.cost_estimate import CostEstimate
from app.models.monitoring import ConstructionStage, ConstructionTask, Expense
from app.models.project import Project
from app.schemas.cost_estimate import CostEstimateCalculateRequest, UnitRatesInput
from app.schemas.house_plan import HousePlanGenerateRequest
from app.schemas.material import MaterialCompareRequest, MaterialRecommendRequest
from app.services.cost_engine import calculate_cost_estimate
from app.services.knowledge_service import search_construction_knowledge
from app.services.material_engine import MATERIAL_CATALOG, compare_category_tiers, recommend_materials
from app.services.planning_engine import generate_house_plan

SUPPORTED_CAPABILITIES_HINT = (
    "Supported independent queries include:\n"
    "- **Cost & BOQ Estimates:** e.g. *'Estimate cost for 1800 sq ft standard home in Hyderabad with 25 lakh budget'*\n"
    "- **Material Advisor:** e.g. *'Compare cement options for 1500 sq ft'* or *'Recommend coastal durability materials'*\n"
    "- **Smart House Plan:** e.g. *'Plan a 3 BHK 2 floor house on a 30x40 plot facing north'*\n"
    "- **Active Project Status:** Select a project and ask *'Show project budget and stage progress'*\n"
    "- **Construction Knowledge:** Ask about excavation, foundation/plinth, RCC superstructure, curing, masonry/AAC, MEP rough-ins, waterproofing/flooring, painting/handover, or site photo verification."
)


def _extract_plot_dimensions(text: str) -> tuple[float, float] | None:
    match = re.search(r"(\d{2,3}(?:\.\d+)?)\s*(?:ft|feet|')?\s*[x×*]\s*(\d{2,3}(?:\.\d+)?)\s*(?:ft|feet|')?", text, re.I)
    if not match:
        return None
    w, l = float(match.group(1)), float(match.group(2))
    if 15 <= w <= 300 and 20 <= l <= 300:
        return w, l
    return None


def _extract_built_up_area(text: str) -> float | None:
    match = re.search(
        r"(\d[\d,]*(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sft|square\s*feet)\b",
        text,
        re.I,
    )
    if not match:
        return None
    val = float(match.group(1).replace(",", ""))
    if 200 <= val <= 500000:
        return val
    return None


def _extract_floors(text: str) -> int | None:
    g_plus = re.search(r"\bg\s*\+\s*(\d)\b", text, re.I)
    if g_plus:
        return max(1, min(5, int(g_plus.group(1)) + 1))
    explicit = re.search(r"\b(\d)\s*(?:floors?|storeys?|stories)\b", text, re.I)
    if explicit:
        return max(1, min(5, int(explicit.group(1))))
    if re.search(r"\bduplex\b", text, re.I):
        return 2
    if re.search(r"\bground\s*(?:floor|only)\b", text, re.I):
        return 1
    return None


def _extract_target_budget(text: str) -> float | None:
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs|lacs)\b", text, re.I)
    if lakh_match:
        return round(float(lakh_match.group(1)) * 100_000, 2)
    crore_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|cr)\b", text, re.I)
    if crore_match:
        return round(float(crore_match.group(1)) * 10_000_000, 2)
    cur_match = re.search(r"(?:rs\.?|inr|₹|\$)\s*(\d[\d,]{4,})", text, re.I)
    if cur_match:
        return float(cur_match.group(1).replace(",", ""))
    return None


def _extract_quality_tier(text: str, project: Project | None) -> str:
    lower = text.lower()
    if "premium" in lower or "luxury" in lower:
        return "premium"
    if "basic" in lower or "economy" in lower or "low cost" in lower or "budget tier" in lower:
        return "basic"
    if "standard" in lower:
        return "standard"
    if project and project.quality_tier in ("basic", "standard", "premium"):
        return project.quality_tier
    return "standard"


def _select_region_preset(text: str, project: Project | None) -> dict[str, Any]:
    haystack = f"{text} {project.location if project else ''}".lower()
    if "hyderabad" in haystack or "telangana" in haystack or "greenvise" in haystack:
        return BASELINE_REGIONAL_PRESETS[0]
    if "us " in haystack or "usa" in haystack or "usd" in haystack or "austin" in haystack or "$" in text:
        return BASELINE_REGIONAL_PRESETS[3]
    if "tier 2" in haystack or "tier-2" in haystack or "pune" in haystack or "jaipur" in haystack:
        return BASELINE_REGIONAL_PRESETS[2]
    return BASELINE_REGIONAL_PRESETS[1]


def _build_project_status_reply(db: Session, project: Project | None) -> tuple[str, dict[str, Any]]:
    if not project:
        return (
            "I don't see a project linked to this conversation yet. Please select a construction project "
            "from the Project Context selector so I can summarize your exact budget, expenses, and stage progress.",
            {
                "source_mode": "insufficient_data",
                "provider": "internal",
                "model": "buildwise-project-analytics-v1",
                "missing_inputs": ["project_id"],
                "knowledge_sources": [],
            },
        )

    total_expenses = float(
        db.scalar(
            select(func.coalesce(func.sum(Expense.amount), Decimal("0.00"))).where(
                Expense.project_id == project.id
            )
        )
        or 0
    )
    stages = db.scalars(
        select(ConstructionStage)
        .where(ConstructionStage.project_id == project.id)
        .order_by(ConstructionStage.order_index.asc())
    ).all()
    tasks = db.scalars(select(ConstructionTask).where(ConstructionTask.project_id == project.id)).all()
    latest_est = db.scalar(
        select(CostEstimate)
        .where(CostEstimate.project_id == project.id)
        .order_by(CostEstimate.created_at.desc())
        .limit(1)
    )

    avg_completion = round(sum(float(s.completion_pct) for s in stages) / len(stages), 1) if stages else 0.0
    budget = float(project.estimated_budget or 0)
    remaining = budget - total_expenses
    util_pct = round((total_expenses / budget) * 100.0, 1) if budget > 0 else 0.0
    completed_tasks = sum(1 for t in tasks if t.status == "completed")

    lines = [
        f"### Project Overview: {project.name}",
        f"- **Location & Status:** {project.location or 'Unspecified'} | `{project.status}` | Quality tier: `{project.quality_tier}`",
        f"- **Dimensions:** Plot `{float(project.plot_area_sqft):,.0f}` sq ft | Built-up `{float(project.built_up_area_sqft):,.0f}` sq ft",
        f"- **Budget & Expenses:** Estimated budget `{budget:,.0f}` | Recorded expenses `{total_expenses:,.0f}` ({util_pct:.1f}% utilized; remaining `{remaining:,.0f}`)",
        f"- **Overall Stage Progress:** `{avg_completion:.1f}%` across `{len(stages)}` stage(s) | Completed tasks: `{completed_tasks}/{len(tasks)}`",
    ]
    if latest_est:
        lines.append(
            f"- **Latest Saved BOQ Estimate:** `{latest_est.title}` — `{latest_est.currency} {float(latest_est.total_cost):,.0f}` ({latest_est.quality_tier})"
        )
    if stages:
        lines.append("\n**Stage Breakdown:**")
        for st in stages:
            lines.append(f"- {st.order_index}. {st.name}: **{float(st.completion_pct):.0f}%** ({st.status.replace('_', ' ')})")

    return (
        "\n".join(lines),
        {
            "source_mode": "deterministic_calculation",
            "provider": "internal",
            "model": "buildwise-project-analytics-v1",
            "project_id": str(project.id),
            "engine": "monitoring_service",
            "knowledge_sources": [],
        },
    )


def _handle_cost_intent(text: str, project: Project | None) -> tuple[str, dict[str, Any]]:
    built_up = _extract_built_up_area(text)
    plot_dims = _extract_plot_dimensions(text)
    floors = _extract_floors(text)

    if built_up is None and project and float(project.built_up_area_sqft or 0) >= 200:
        built_up = float(project.built_up_area_sqft)

    if built_up is None:
        missing = ["built_up_area_sqft"]
        extra_note = ""
        if plot_dims:
            plot_area = plot_dims[0] * plot_dims[1]
            extra_note = f" I detected a {plot_dims[0]:.0f}x{plot_dims[1]:.0f} ft plot ({plot_area:,.0f} sq ft), "
            if floors is None:
                missing.append("num_floors_or_built_up_area")
            extra_note += "but building footprint and total built-up area depend on setbacks and floor count."
        return (
            "I cannot compute a reliable BOQ cost estimate without a **total built-up area (sq ft)**."
            f"{extra_note}\n\n"
            "Please share:\n"
            "1. Total built-up area in `sq ft` (for example, `1800 sq ft`)\n"
            "2. Preferred quality tier (`basic`, `standard`, or `premium`)\n"
            "3. Region (`Hyderabad`, `Tier-1 India`, `Tier-2 India`, or `US`)\n"
            "4. Optional target budget.",
            {
                "source_mode": "insufficient_data",
                "provider": "internal",
                "model": "buildwise-cost-engine-v1",
                "missing_inputs": missing,
                "knowledge_sources": [],
            },
        )

    plot_area = (
        round(plot_dims[0] * plot_dims[1], 2)
        if plot_dims
        else (float(project.plot_area_sqft) if project and float(project.plot_area_sqft or 0) >= 200 else built_up)
    )
    tier = _extract_quality_tier(text, project)
    preset = _select_region_preset(text, project)
    target_budget = _extract_target_budget(text) or (
        float(project.estimated_budget) if project and float(project.estimated_budget or 0) > 0 else None
    )

    req = CostEstimateCalculateRequest(
        title="Assistant Conceptual Estimate",
        project_id=project.id if project else None,
        plot_area_sqft=max(200.0, plot_area),
        built_up_area_sqft=built_up,
        quality_tier=tier,
        region_label=preset["region_label"],
        currency=preset["currency"],
        target_budget=target_budget,
        unit_rates=UnitRatesInput(**preset["unit_rates"]),
        save=False,
    )
    res = calculate_cost_estimate(req)
    qty = res["quantities_json"]
    cur = res["currency"]
    budget_cmp = res["breakdown_json"].get("budget_comparison")

    lines = [
        f"### Conceptual Construction Cost & Quantity Estimate ({tier.title()} Tier)",
        f"- **Assumed Built-up Area:** `{built_up:,.0f}` sq ft | **Reference Preset:** {preset['region_label']}",
        f"- **Estimated Material Cost:** `{cur} {res['material_cost']:,.0f}`",
        f"- **Estimated Labour Cost:** `{cur} {res['labour_cost']:,.0f}`",
        f"- **Design, Permits, MEP & 5% Contingency:** `{cur} {res['additional_cost']:,.0f}`",
        f"- **Total Indicative Estimate:** **`{cur} {res['total_cost']:,.0f}`** (`{cur} {res['breakdown_json']['cost_per_sqft']:,.0f}/sq ft`)",
        "",
        "**Conceptual Material Quantities:**",
        f"- Cement: `{qty['cement_bags']:,.0f}` bags (50 kg) | TMT Steel: `{qty['steel_kg']:,.0f}` kg",
        f"- Sand: `{qty['sand_cft']:,.0f}` cft | Aggregate: `{qty['aggregate_cft']:,.0f}` cft | Bricks/Blocks: `{qty['bricks_count']:,.0f}` nos",
    ]
    if budget_cmp:
        status_label = "Within Target Budget" if budget_cmp["status"] == "within_budget" else "Above Target Budget"
        lines.append(
            f"\n**Budget Comparison:** vs `{cur} {budget_cmp['target_budget']:,.0f}` -> **{status_label}** "
            f"(`{budget_cmp['utilization_pct']:.1f}%` utilization, variance `{cur} {budget_cmp['variance']:+,.0f}`)"
        )
    lines.extend(
        [
            "",
            f"*Assumptions & Disclaimer:* {res['assumptions_json']['pricing_disclaimer']} "
            f"{res['assumptions_json']['structural_disclaimer']}",
        ]
    )

    return (
        "\n".join(lines),
        {
            "source_mode": "deterministic_calculation",
            "provider": "internal",
            "model": "buildwise-cost-engine-v1",
            "engine": "cost_engine",
            "project_id": str(project.id) if project else None,
            "inputs_used": {
                "built_up_area_sqft": built_up,
                "plot_area_sqft": plot_area,
                "quality_tier": tier,
                "region_key": preset["region_key"],
            },
            "knowledge_sources": [],
        },
    )


def _handle_material_intent(text: str, project: Project | None) -> tuple[str, dict[str, Any]]:
    lower = text.lower()
    matched_cats = [
        cat
        for cat in MATERIAL_CATALOG.keys()
        if cat in lower or (cat == "walling" and any(k in lower for k in ("brick", "aac", "block", "wall")))
        or (cat == "plumbing_electrical" and any(k in lower for k in ("plumbing", "electrical", "wiring", "pipe")))
    ]
    built_up = _extract_built_up_area(text) or (
        float(project.built_up_area_sqft) if project and float(project.built_up_area_sqft or 0) >= 200 else 1500.0
    )

    if any(w in lower for w in ("compare", "vs", "versus", "difference")) and len(matched_cats) == 1:
        cat = matched_cats[0]
        comp = compare_category_tiers(MaterialCompareRequest(category=cat, built_up_area_sqft=built_up))
        lines = [f"### Material Tier Comparison: {cat.replace('_', ' & ').title()} (for `{built_up:,.0f}` sq ft)"]
        for t in comp["tiers"]:
            lines.append(
                f"- **{t['budget_tier'].title()} — {t['material_name']}** (`{t['grade_or_spec']}`): "
                f"Est. qty `{t['estimated_quantity']:,.1f} {t['unit']}` | Score `{t['suitability_score']}/100` | "
                f"Pros: {'; '.join(t['pros_json'])}"
            )
        lines.append("\n*Note: Catalog unit costs and specifications are indicative planning baselines; verify structural grade compatibility and vendor test certificates with your engineer.*")
        return (
            "\n".join(lines),
            {
                "source_mode": "deterministic_calculation",
                "provider": "internal",
                "model": "buildwise-material-engine-v1",
                "engine": "material_engine",
                "knowledge_sources": [],
            },
        )

    tier = _extract_quality_tier(text, project)
    climate = "moderate"
    if any(k in lower for k in ("coastal", "humid", "sea", "marine")):
        climate = "coastal_humid"
    elif any(k in lower for k in ("rain", "monsoon")):
        climate = "heavy_rain"
    elif any(k in lower for k in ("hot", "dry", "heat", "hyderabad")):
        climate = "hot_dry"

    priority = "durability"
    if any(k in lower for k in ("cheap", "low cost", "economical", "budget", "save money")):
        priority = "cost"
    elif any(k in lower for k in ("eco", "green", "thermal", "sustainable")):
        priority = "eco"

    rec = recommend_materials(
        MaterialRecommendRequest(
            project_id=project.id if project else None,
            budget_tier=tier,
            built_up_area_sqft=built_up,
            climate_zone=climate,
            priority=priority,
            categories=matched_cats or None,
            save=False,
        )
    )
    lines = [
        f"### Material Recommendations ({tier.title()} Tier | Climate: {climate.replace('_', ' ').title()} | Priority: {priority.title()})",
        f"- **Assumed Area:** `{built_up:,.0f}` sq ft",
    ]
    for item in rec["items"]:
        lines.append(
            f"- **{item['category'].replace('_', ' & ').title()}:** {item['material_name']} (`{item['grade_or_spec']}`) — "
            f"Est. `{item['estimated_quantity']:,.1f} {item['unit']}`, Score `{item['suitability_score']}/100`"
        )
    lines.append("\n*Note: Recommendations come from BuildWise's deterministic material scoring catalog. Confirm final material specifications with your structural engineer and local suppliers.*")
    return (
        "\n".join(lines),
        {
            "source_mode": "deterministic_calculation",
            "provider": "internal",
            "model": "buildwise-material-engine-v1",
            "engine": "material_engine",
            "knowledge_sources": [],
        },
    )


def _handle_planning_intent(text: str, project: Project | None) -> tuple[str, dict[str, Any]]:
    dims = _extract_plot_dimensions(text)
    if not dims:
        return (
            "I can generate a conceptual house plan layout, room areas, and setback summary once I know your **plot dimensions**.\n\n"
            "Please share:\n"
            "1. Plot width × length in feet (e.g., `30x40 ft`)\n"
            "2. Number of floors (e.g., `1 floor` or `G+1`)\n"
            "3. Required bedrooms & bathrooms (e.g., `3 BHK`, `3 bathrooms`)\n"
            "4. Plot facing orientation (`north`, `south`, `east`, or `west`).",
            {
                "source_mode": "insufficient_data",
                "provider": "internal",
                "model": "buildwise-planning-engine-v1",
                "missing_inputs": ["plot_width_ft", "plot_length_ft"],
                "knowledge_sources": [],
            },
        )

    width_ft, length_ft = dims
    floors = _extract_floors(text) or 1
    bhk_match = re.search(r"(\d)\s*bhk\b", text, re.I)
    bed_match = re.search(r"(\d)\s*bedrooms?\b", text, re.I)
    bath_match = re.search(r"(\d)\s*bathrooms?\b", text, re.I)
    bedrooms = int(bhk_match.group(1)) if bhk_match else (int(bed_match.group(1)) if bed_match else 3)
    bathrooms = int(bath_match.group(1)) if bath_match else max(1, bedrooms)

    orient = "north"
    for d in ("north", "south", "east", "west"):
        if re.search(rf"\b{d}\b", text, re.I):
            orient = d
            break

    plan = generate_house_plan(
        HousePlanGenerateRequest(
            title="Assistant Conceptual Layout",
            project_id=project.id if project else None,
            plot_width_ft=width_ft,
            plot_length_ft=length_ft,
            num_floors=floors,
            bedrooms=max(1, min(16, bedrooms)),
            bathrooms=max(1, min(16, bathrooms)),
            kitchens=1,
            living_areas=1 if floors == 1 else 2,
            orientation=orient,
            save=False,
        )
    )
    layout = plan["layout_json"]
    sb = layout["setbacks_ft"]
    lines = [
        f"### Conceptual House Plan Summary ({width_ft:.0f}×{length_ft:.0f} ft | {floors} Floor(s) | {bedrooms} BHK | Facing {orient.title()})",
        f"- **Buildable Footprint:** `{layout['buildable_width_ft']:.1f} × {layout['buildable_length_ft']:.1f} ft` (Ground coverage: `{layout['ground_coverage_pct']}%`, Gross built-up: `{plan['total_built_up_sqft']:,.0f}` sq ft)",
        f"- **Conceptual Setbacks:** Front `{sb['front']} ft`, Rear `{sb['rear']} ft`, Left/Right `{sb['left']} ft`",
    ]
    for fl in layout["floors"]:
        room_summary = ", ".join(f"{r['name']} ({r['width_ft']}×{r['length_ft']} ft)" for r in fl["rooms"])
        lines.append(f"- **{fl['label']}:** {room_summary}")
    if layout.get("warnings"):
        lines.append("\n**Layout Notes:** " + " ".join(layout["warnings"]))
    lines.append(f"\n*{plan['disclaimer']}*")
    return (
        "\n".join(lines),
        {
            "source_mode": "deterministic_calculation",
            "provider": "internal",
            "model": "buildwise-planning-engine-v1",
            "engine": "planning_engine",
            "knowledge_sources": [],
        },
    )


def compose_knowledge_rag_reply(
    *,
    search_result: dict[str, Any],
    project: Project | None,
) -> tuple[str, dict[str, Any]]:
    """Build a transparent internal reply strictly grounded in PostgreSQL retrieval results."""
    results = search_result.get("results", [])
    sufficient = bool(search_result.get("sufficient"))
    if not sufficient or not results:
        return (
            "I could not find sufficiently specific verified guidance in the internal BuildWise Knowledge Base for that request.\n\n"
            f"{search_result.get('missing_information_note') or ''}\n\n"
            f"{SUPPORTED_CAPABILITIES_HINT}",
            {
                "source_mode": "insufficient_data",
                "provider": "internal",
                "model": "postgresql-fts-v1",
                "retrieval_mode": search_result.get("retrieval_mode"),
                "knowledge_sources": [],
                "missing_inputs": ["specific_construction_topic_or_parameters"],
            },
        )

    primary = results[0]
    related = results[1:3]
    is_project_rag = project is not None

    lines = [
        f"### {primary['topic']}",
    ]
    if is_project_rag:
        lines.append(
            f"*Context Applied: Project **{project.name}** ({project.location or 'location unspecified'}, "
            f"{float(project.built_up_area_sqft):,.0f} sq ft built-up, `{project.quality_tier}` tier)*"
        )
    lines.extend(["", primary["detailed_guidance"]])

    checklist = primary.get("checklist_items_json") or []
    if checklist:
        lines.append("\n**Key Verification Checklist:**")
        for item in checklist[:5]:
            lines.append(f"- {item}")

    assumptions = primary.get("assumptions_json") or []
    if assumptions:
        lines.append("\n**Assumptions & Scope:** " + " ".join(assumptions[:2]))

    if related:
        lines.append("\n**Related Knowledge Base Entries:**")
        for rel in related:
            lines.append(f"- **{rel['topic']}** (`{rel['verification_status']}`) — {rel['summary']}")

    lines.extend(
        [
            "",
            f"*Source:* `{primary['source_reference']}` | *Region:* `{primary['applicable_region']}` | "
            f"*Verification Status:* `{primary['verification_status']}`",
            f"*Disclaimer:* {primary['engineering_disclaimer']}",
        ]
    )

    citations = [
        {
            "slug": r["slug"],
            "topic": r["topic"],
            "category": r["category"],
            "source_reference": r["source_reference"],
            "verification_status": r["verification_status"],
            "relevance_score": r.get("relevance_score", 0.0),
        }
        for r in results[:3]
    ]

    return (
        "\n".join(lines),
        {
            "source_mode": "rag_internal" if is_project_rag else "database_retrieval",
            "provider": "internal",
            "model": "postgresql-fts-v1",
            "retrieval_mode": search_result.get("retrieval_mode"),
            "project_id": str(project.id) if project else None,
            "knowledge_sources": citations,
        },
    )


def route_deterministic_intent(
    db: Session,
    *,
    user_id: uuid.UUID,
    user_message: str,
    project: Project | None,
) -> tuple[str | None, dict[str, Any]]:
    """Attempt deterministic handling before any external LLM is ever considered.

    Returns (reply_text_or_None, context_metadata). If reply_text_or_None is not None,
    the question was completely handled offline via deterministic engines or project analytics.
    """
    text = user_message.strip()
    lower = text.lower()

    # 0. Greeting / Capability Guide (template-based response using live Knowledge Base topics)
    if re.fullmatch(r"(?:hi|hello|hey|help|menu|capabilities|what can you do\??|how do you work\??)", lower):
        return (
            "Hello! I am the **BuildWise AI Engineering Advisor** running independently on PostgreSQL "
            "Full-Text Knowledge Retrieval, rule-based NLP, and deterministic construction engines "
            "(zero external LLMs required).\n\n"
            f"{SUPPORTED_CAPABILITIES_HINT}",
            {
                "source_mode": "rag_internal",
                "provider": "internal_rule_engine",
                "model": "pg-fts-deterministic-v1",
                "knowledge_sources": [],
            },
        )

    # 1. Explicit Active Project Status / Budget / Expense / Stage Query
    is_project_query = bool(
        re.search(
            r"\b(project status|project progress|spent so far|recorded expenses|"
            r"stage status|current stage|budget utilization|how much spent|remaining budget)\b",
            lower,
        )
        or (
            re.search(r"\b(my project|this project|project)\b", lower)
            and re.search(
                r"\b(summarize|summary|status|progress|budget|expense|spent|stage|completion|task|utilization|remaining|overview)\b",
                lower,
            )
        )
    )
    if is_project_query:
        return _build_project_status_reply(db, project)

    # 2. Material Comparison / Recommendation Calculation
    is_material_calc = bool(
        re.search(r"\b(recommend|compare|comparison|best|suggest)\b", lower)
        and re.search(r"\b(materials?|cement|steel|tmt|brick|bricks|aac|block|blocks|flooring|tile|tiles|roofing|waterproofing|plumbing|electrical)\b", lower)
    )
    if is_material_calc:
        return _handle_material_intent(text, project)

    # 3. Cost / BOQ / Quantity Estimation Calculation
    has_cost_trigger = bool(
        re.search(
            r"\b(estimate cost|cost estimate|calculate (?:the )?cost|calculate boq|boq for|"
            r"how much (?:does|will|would) .*?(?:cost|build)|"
            r"total cost for|cement required|steel required|calculate quantities|construction cost for)\b",
            lower,
        )
    )
    has_numeric_build_hint = _extract_built_up_area(text) is not None or _extract_target_budget(text) is not None
    if has_cost_trigger or (
        re.search(r"\b(cost|budget|boq|cement|steel)\b", lower) and has_numeric_build_hint
    ):
        return _handle_cost_intent(text, project)

    # 4. House Planning Layout / Setbacks Calculation
    has_plan_trigger = bool(
        re.search(
            r"\b(house plan|floor plan|room layout|design a house|plan a .*house|plan a \d\s*bhk|setbacks? for)\b",
            lower,
        )
    )
    if has_plan_trigger or (_extract_plot_dimensions(text) is not None and re.search(r"\b(plan|layout|bhk|bedroom|floor)\b", lower)):
        return _handle_planning_intent(text, project)

    # 5. Otherwise fetch PostgreSQL Construction Knowledge (caller decides direct DB/RAG vs optional LLM)
    search_result = search_construction_knowledge(
        db,
        query=text,
        user_id=user_id,
        project_id=project.id if project else None,
        limit=4,
    )
    return None, {"knowledge_search": search_result}
