import math
import numpy as np
import pandas as pd

from app.schemas.cost_estimate import CostEstimateCalculateRequest

# Indicative conceptual thumb-rule factors per sq ft of built-up area (require structural engineer verification)
TIER_QUANTITY_FACTORS = {
    "basic": {
        "cement_bags_per_sqft": 0.38,
        "steel_kg_per_sqft": 3.6,
        "sand_cft_per_sqft": 1.65,
        "aggregate_cft_per_sqft": 1.25,
        "bricks_per_sqft": 8.5,
        "finishing_inr_per_sqft": 310.0,
        "finishing_usd_per_sqft": 44.0,
    },
    "standard": {
        "cement_bags_per_sqft": 0.42,
        "steel_kg_per_sqft": 4.2,
        "sand_cft_per_sqft": 1.80,
        "aggregate_cft_per_sqft": 1.35,
        "bricks_per_sqft": 9.2,
        "finishing_inr_per_sqft": 455.0,
        "finishing_usd_per_sqft": 64.0,
    },
    "premium": {
        "cement_bags_per_sqft": 0.46,
        "steel_kg_per_sqft": 4.8,
        "sand_cft_per_sqft": 1.95,
        "aggregate_cft_per_sqft": 1.45,
        "bricks_per_sqft": 9.8,
        "finishing_inr_per_sqft": 695.0,
        "finishing_usd_per_sqft": 98.0,
    },
}

# Allocation weights splitting total materials & labour across the 10 residential construction phases
PHASE_WEIGHTS = [
    {"phase": "Excavation", "material_share": 0.015, "labour_share": 0.060, "unit": "cu.ft", "qty_factor": 0.65, "primary_materials": "Site marking lime, anti-termite chemical & gravel bed"},
    {"phase": "Foundation", "material_share": 0.125, "labour_share": 0.110, "unit": "cu.ft", "qty_factor": 0.85, "primary_materials": "PCC/RCC concrete (cement, sand, 20mm aggregate) & footing steel"},
    {"phase": "Structural Work", "material_share": 0.250, "labour_share": 0.210, "unit": "sq.ft", "qty_factor": 1.00, "primary_materials": "Columns, beams & G+1 roof slabs (cement, TMT steel, sand, aggregate)"},
    {"phase": "Masonry", "material_share": 0.135, "labour_share": 0.130, "unit": "sq.ft", "qty_factor": 1.00, "primary_materials": "Red clay / AAC blocks, cement & river/M-sand mortar"},
    {"phase": "Plastering", "material_share": 0.075, "labour_share": 0.110, "unit": "sq.ft", "qty_factor": 2.10, "primary_materials": "Internal & external cement plaster, fine plaster sand & waterproofing"},
    {"phase": "Flooring", "material_share": 0.115, "labour_share": 0.095, "unit": "sq.ft", "qty_factor": 0.95, "primary_materials": "Vitrified tiles, granite skirting, tile adhesive & grout"},
    {"phase": "Electrical", "material_share": 0.065, "labour_share": 0.065, "unit": "points", "qty_factor": 0.055, "primary_materials": "Conduits, FRLS copper wires, MCB distribution board & switches"},
    {"phase": "Plumbing", "material_share": 0.070, "labour_share": 0.065, "unit": "fixtures", "qty_factor": 0.018, "primary_materials": "CPVC/UPVC pipes, overhead tank, drainage lines & sanitary fixtures"},
    {"phase": "Painting", "material_share": 0.055, "labour_share": 0.070, "unit": "sq.ft", "qty_factor": 2.40, "primary_materials": "Wall putty, primer, interior emulsion & weather-coat exterior paint"},
    {"phase": "Finishing", "material_share": 0.095, "labour_share": 0.085, "unit": "sq.ft", "qty_factor": 1.00, "primary_materials": "Main teak/flush doors, UPVC/aluminium windows, railings & hardware"},
]


def calculate_cost_estimate(req: CostEstimateCalculateRequest) -> dict:
    area = float(req.built_up_area_sqft)
    factors = TIER_QUANTITY_FACTORS[req.quality_tier]
    rates = req.unit_rates
    q_ovr = req.quantity_overrides

    # Vectorized bulk quantity computation via NumPy
    coeff_vector = np.array(
        [
            factors["cement_bags_per_sqft"],
            factors["steel_kg_per_sqft"],
            factors["sand_cft_per_sqft"],
            factors["aggregate_cft_per_sqft"],
            factors["bricks_per_sqft"],
        ],
        dtype=float,
    )
    qty_vector = np.ceil(coeff_vector * area)
    cement_bags, steel_kg, sand_cft, aggregate_cft, bricks_count = [float(x) for x in qty_vector]

    if q_ovr:
        if q_ovr.cement_bags is not None:
            cement_bags = float(q_ovr.cement_bags)
        if q_ovr.steel_kg is not None:
            steel_kg = float(q_ovr.steel_kg)
        if q_ovr.sand_cft is not None:
            sand_cft = float(q_ovr.sand_cft)
        if q_ovr.aggregate_cft is not None:
            aggregate_cft = float(q_ovr.aggregate_cft)
        if q_ovr.bricks_count is not None:
            bricks_count = float(q_ovr.bricks_count)

    if rates.finishing_per_sqft is not None:
        finishing_unit_rate = round(float(rates.finishing_per_sqft) * rates.finishing_multiplier, 2)
    else:
        default_finishing = (
            factors["finishing_usd_per_sqft"]
            if req.currency.upper() == "USD"
            else factors["finishing_inr_per_sqft"]
        )
        finishing_unit_rate = round(default_finishing * rates.finishing_multiplier, 2)

    # Other materials indicative quantities (tiles, paint, electrical points, plumbing fixtures, putty)
    other_materials = {
        "flooring_tiles_sqft": round(area * 0.95, 1),
        "paint_liters": math.ceil(area * 0.11),
        "wall_putty_kg": math.ceil(area * 0.45),
        "electrical_points": math.ceil(area * 0.055),
        "plumbing_fixtures": math.ceil(area * 0.018),
        "waterproofing_kg": math.ceil(area * 0.08),
    }

    # Structured material & labour line items using Pandas
    base_rows = [
        {"item": "Cement (50kg Bags)", "category": "material", "quantity": cement_bags, "unit": "bags", "unit_rate": float(rates.cement_per_bag)},
        {"item": "Reinforcement Steel (TMT)", "category": "material", "quantity": steel_kg, "unit": "kg", "unit_rate": float(rates.steel_per_kg)},
        {"item": "River / Manufactured Sand", "category": "material", "quantity": sand_cft, "unit": "cft", "unit_rate": float(rates.sand_per_cft)},
        {"item": "Coarse Aggregate (20mm/12mm)", "category": "material", "quantity": aggregate_cft, "unit": "cft", "unit_rate": float(rates.aggregate_per_cft)},
        {"item": "Bricks / Masonry Blocks", "category": "material", "quantity": bricks_count, "unit": "nos", "unit_rate": float(rates.bricks_per_unit)},
        {"item": f"Other Materials (Tiles, Paint, MEP, Doors & Windows — {req.quality_tier.title()})", "category": "material", "quantity": area, "unit": "sq ft", "unit_rate": finishing_unit_rate},
        {"item": "Civil, MEP & Finishing Labour", "category": "labour", "quantity": area, "unit": "sq ft", "unit_rate": float(rates.labour_per_sqft)},
    ]

    df = pd.DataFrame(base_rows)
    df["amount"] = (df["quantity"] * df["unit_rate"]).round(2)

    raw_material_cost = float(df.loc[df["category"] == "material", "amount"].sum())
    raw_labour_cost = float(df.loc[df["category"] == "labour", "amount"].sum())

    # 10-Phase BOQ allocation with optional per-phase quantity/rate overrides
    override_map = {p.phase.lower(): p for p in (req.phase_overrides or [])}
    phase_boq: list[dict] = []
    for pw in PHASE_WEIGHTS:
        default_qty = round(area * pw["qty_factor"], 1)
        default_mat_amt = round(raw_material_cost * pw["material_share"], 2)
        default_lab_amt = round(raw_labour_cost * pw["labour_share"], 2)
        default_unit_rate = round(default_mat_amt / max(default_qty, 1.0), 2)

        ovr = override_map.get(pw["phase"].lower())
        qty = float(ovr.quantity) if (ovr and ovr.quantity is not None) else default_qty
        unit_rate = float(ovr.unit_rate) if (ovr and ovr.unit_rate is not None) else default_unit_rate
        mat_amt = round(qty * unit_rate, 2) if (ovr and (ovr.quantity is not None or ovr.unit_rate is not None)) else default_mat_amt
        lab_amt = round(float(ovr.labour_cost), 2) if (ovr and ovr.labour_cost is not None) else default_lab_amt
        phase_total = round(mat_amt + lab_amt, 2)

        phase_boq.append(
            {
                "phase": pw["phase"],
                "primary_materials": pw["primary_materials"],
                "quantity": qty,
                "unit": pw["unit"],
                "unit_rate": unit_rate,
                "material_cost": mat_amt,
                "labour_cost": lab_amt,
                "total_cost": phase_total,
            }
        )

    material_cost = round(sum(p["material_cost"] for p in phase_boq), 2)
    labour_cost = round(sum(p["labour_cost"] for p in phase_boq), 2)
    base_subtotal = round(material_cost + labour_cost, 2)

    add = req.additional_expenses
    additional_rows = [
        {"item": "Architectural & Structural Design", "category": "additional", "quantity": add.architectural_fees_pct, "unit": "%", "unit_rate": round(base_subtotal / 100.0, 2), "amount": round(base_subtotal * (add.architectural_fees_pct / 100.0), 2)},
        {"item": "Permits, Approvals & Site Setup", "category": "additional", "quantity": add.permits_and_approvals_pct, "unit": "%", "unit_rate": round(base_subtotal / 100.0, 2), "amount": round(base_subtotal * (add.permits_and_approvals_pct / 100.0), 2)},
        {"item": "MEP Fixtures & Utility Connections", "category": "additional", "quantity": add.mep_and_utilities_pct, "unit": "%", "unit_rate": round(base_subtotal / 100.0, 2), "amount": round(base_subtotal * (add.mep_and_utilities_pct / 100.0), 2)},
        {"item": "Price Escalation & Contingency Reserve", "category": "additional", "quantity": add.contingency_pct, "unit": "%", "unit_rate": round(base_subtotal / 100.0, 2), "amount": round(base_subtotal * (add.contingency_pct / 100.0), 2)},
    ]

    full_df = pd.concat([df, pd.DataFrame(additional_rows)], ignore_index=True)
    additional_cost = round(float(full_df.loc[full_df["category"] == "additional", "amount"].sum()), 2)
    total_cost = round(base_subtotal + additional_cost, 2)
    full_df["share_pct"] = ((full_df["amount"] / max(total_cost, 1.0)) * 100.0).round(2)

    for p in phase_boq:
        p["share_pct"] = round((p["total_cost"] / max(base_subtotal, 1.0)) * 100.0, 2)

    budget_comparison = None
    if req.target_budget is not None and req.target_budget > 0:
        target = float(req.target_budget)
        variance = round(total_cost - target, 2)
        utilization_pct = round((total_cost / target) * 100.0, 2)
        budget_comparison = {
            "target_budget": target,
            "estimated_total": total_cost,
            "variance": variance,
            "utilization_pct": utilization_pct,
            "status": "within_budget" if total_cost <= target else "over_budget",
        }

    return {
        "title": req.title,
        "plot_area_sqft": float(req.plot_area_sqft),
        "built_up_area_sqft": area,
        "quality_tier": req.quality_tier,
        "region_label": req.region_label,
        "currency": req.currency,
        "unit_rates_json": req.unit_rates.model_dump(),
        "assumptions_json": {
            "cement_bags_per_sqft": factors["cement_bags_per_sqft"],
            "steel_kg_per_sqft": factors["steel_kg_per_sqft"],
            "sand_cft_per_sqft": factors["sand_cft_per_sqft"],
            "aggregate_cft_per_sqft": factors["aggregate_cft_per_sqft"],
            "bricks_per_sqft": factors["bricks_per_sqft"],
            "finishing_rate_per_sqft": finishing_unit_rate,
            "structural_disclaimer": "Conceptual thumb-rule quantities only; reinforcement and structural design require licensed civil/structural engineer verification.",
            "pricing_disclaimer": "Indicative editable reference rates only—not verified local vendor quotations.",
        },
        "quantities_json": {
            "cement_bags": cement_bags,
            "steel_kg": steel_kg,
            "sand_cft": sand_cft,
            "aggregate_cft": aggregate_cft,
            "bricks_count": bricks_count,
            "other_materials": other_materials,
        },
        "material_cost": material_cost,
        "labour_cost": labour_cost,
        "additional_cost": additional_cost,
        "total_cost": total_cost,
        "breakdown_json": {
            "line_items": full_df.to_dict(orient="records"),
            "phase_boq": phase_boq,
            "construction_subtotal": base_subtotal,
            "budget_comparison": budget_comparison,
            "cost_per_sqft": round(total_cost / max(area, 1.0), 2),
        },
    }
