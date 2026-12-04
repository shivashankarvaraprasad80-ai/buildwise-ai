import numpy as np

from app.schemas.material import MaterialCompareRequest, MaterialRecommendRequest

MATERIAL_CATALOG = {
    "cement": {
        "basic": {
            "material_name": "PPC Blended Cement",
            "grade_or_spec": "IS 1489 Fly-Ash Blended PPC",
            "unit": "bags",
            "qty_per_sqft": 0.38,
            "unit_cost": 375.0,
            "scores": {"durability": 82, "cost": 94, "eco": 92},
            "pros": ["Lower heat of hydration reduces shrinkage cracks", "Economical and eco-friendly fly-ash blend"],
            "cons": ["Slightly slower early strength gain (needs 10-14 day curing)"],
        },
        "standard": {
            "material_name": "OPC 43 Grade / Premium PPC",
            "grade_or_spec": "IS 8112 OPC 43 or High-Fineness PPC",
            "unit": "bags",
            "qty_per_sqft": 0.42,
            "unit_cost": 410.0,
            "scores": {"durability": 90, "cost": 84, "eco": 78},
            "pros": ["Balanced setting time for residential slabs and columns", "Widely supported by standard mix designs"],
            "cons": ["Higher cost than economy PPC blends"],
        },
        "premium": {
            "material_name": "OPC 53 Grade + PSC (Coastal/High-Load)",
            "grade_or_spec": "IS 12269 OPC 53 / IS 455 Slag Cement",
            "unit": "bags",
            "qty_per_sqft": 0.46,
            "unit_cost": 455.0,
            "scores": {"durability": 96, "cost": 72, "eco": 80},
            "pros": ["Rapid early strength for multi-storey shuttering cycles", "Superior sulfate/chloride resistance when using PSC"],
            "cons": ["Requires strict water-curing discipline to avoid thermal cracking"],
        },
    },
    "steel": {
        "basic": {
            "material_name": "Fe 500 TMT Rebar",
            "grade_or_spec": "IS 1786 Fe 500 Thermo-Mechanically Treated",
            "unit": "kg",
            "qty_per_sqft": 3.6,
            "unit_cost": 66.0,
            "scores": {"durability": 84, "cost": 92, "eco": 76},
            "pros": ["Cost-effective for low-rise G+1 homes", "Good weldability and standard tensile strength"],
            "cons": ["Lower ductility margin in high seismic zones compared to Fe 500D/550D"],
        },
        "standard": {
            "material_name": "Fe 500D Ductile TMT Rebar",
            "grade_or_spec": "IS 1786 Fe 500D (High Elongation)",
            "unit": "kg",
            "qty_per_sqft": 4.2,
            "unit_cost": 72.0,
            "scores": {"durability": 94, "cost": 82, "eco": 78},
            "pros": ["High seismic energy absorption (ductility)", "Recommended benchmark for modern residential RCC"],
            "cons": ["Moderate cost premium over standard Fe 500"],
        },
        "premium": {
            "material_name": "Fe 550D Epoxy / CRS TMT Rebar",
            "grade_or_spec": "IS 1786 Fe 550D Corrosion-Resistant",
            "unit": "kg",
            "qty_per_sqft": 4.8,
            "unit_cost": 82.0,
            "scores": {"durability": 98, "cost": 70, "eco": 82},
            "pros": ["Superior corrosion resistance for coastal/humid zones", "Higher yield strength enables cleaner rebar detailing"],
            "cons": ["Higher unit cost and specialized bending care"],
        },
    },
    "walling": {
        "basic": {
            "material_name": "Solid Concrete Blocks",
            "grade_or_spec": "4-inch / 6-inch IS 2185 Concrete Masonry",
            "unit": "nos",
            "qty_per_sqft": 4.2,
            "unit_cost": 38.0,
            "scores": {"durability": 84, "cost": 92, "eco": 72},
            "pros": ["Faster laying than clay bricks", "Lower mortar consumption"],
            "cons": ["Heavier dead load on beams and higher thermal conductivity"],
        },
        "standard": {
            "material_name": "Autoclaved Aerated Concrete (AAC) Blocks",
            "grade_or_spec": "600x200x150mm IS 2185 Part 3 AAC",
            "unit": "nos",
            "qty_per_sqft": 3.1,
            "unit_cost": 58.0,
            "scores": {"durability": 91, "cost": 86, "eco": 95},
            "pros": ["3x lighter than clay brick (reduces structural steel)", "Excellent thermal & acoustic insulation"],
            "cons": ["Needs polymer-modified adhesive mortar and wall anchors for heavy loads"],
        },
        "premium": {
            "material_name": "Wire-Cut Kiln Bricks / Insulated AAC System",
            "grade_or_spec": "Machine-Pressed Wire-Cut / High-Density AAC",
            "unit": "nos",
            "qty_per_sqft": 9.5,
            "unit_cost": 14.0,
            "scores": {"durability": 95, "cost": 70, "eco": 82},
            "pros": ["High compressive strength and exposed-masonry aesthetic option", "Excellent screw/anchor holding capacity"],
            "cons": ["Higher labour cost and dead weight on frame"],
        },
    },
    "flooring": {
        "basic": {
            "material_name": "Ceramic Glazed Tiles",
            "grade_or_spec": "600x600mm PEI-3 Ceramic Tile",
            "unit": "sq ft",
            "qty_per_sqft": 1.08,
            "unit_cost": 45.0,
            "scores": {"durability": 78, "cost": 96, "eco": 74},
            "pros": ["Budget-friendly and easy to install", "Wide range of light residential finishes"],
            "cons": ["More prone to chipping and stain absorption than vitrified tiles"],
        },
        "standard": {
            "material_name": "Double-Charge Vitrified Tiles (GVT)",
            "grade_or_spec": "800x800mm Rectified Vitrified",
            "unit": "sq ft",
            "qty_per_sqft": 1.08,
            "unit_cost": 85.0,
            "scores": {"durability": 92, "cost": 85, "eco": 78},
            "pros": ["Low water absorption (<0.5%) and high abrasion resistance", "Minimal grout lines with rectified edges"],
            "cons": ["Can feel cold underfoot; requires skilled leveling"],
        },
        "premium": {
            "material_name": "Natural Granite / Engineered Hardwood & Large-Format Slab",
            "grade_or_spec": "18mm Flamed/Polished Granite & Engineered Oak",
            "unit": "sq ft",
            "qty_per_sqft": 1.1,
            "unit_cost": 210.0,
            "scores": {"durability": 96, "cost": 65, "eco": 84},
            "pros": ["Decades-long lifespan and timeless resale value", "Re-polishable surface"],
            "cons": ["Significantly higher material and skilled laying cost"],
        },
    },
    "roofing": {
        "basic": {
            "material_name": "Cementitious Waterproofing Coat",
            "grade_or_spec": "2-Coat Acrylic Polymer Modified Cement Slurry",
            "unit": "sq ft",
            "qty_per_sqft": 0.55,
            "unit_cost": 35.0,
            "scores": {"durability": 80, "cost": 94, "eco": 78},
            "pros": ["Easy application over clean RCC slabs", "Economical moisture barrier"],
            "cons": ["Needs protective screed and periodic re-coating under UV exposure"],
        },
        "standard": {
            "material_name": "Elastomeric Polyurethane + Brick-Bat Coba / Cool Tiles",
            "grade_or_spec": "UV-Resistant Elastomeric Membrane + Heat-Reflective Top",
            "unit": "sq ft",
            "qty_per_sqft": 0.55,
            "unit_cost": 72.0,
            "scores": {"durability": 92, "cost": 84, "eco": 86},
            "pros": ["Bridges hairline thermal slab cracks", "Reduces top-floor indoor heat gain by 3-5°C"],
            "cons": ["Surface preparation must be dry and dust-free"],
        },
        "premium": {
            "material_name": "APP/SBS Multi-Layer Membrane + Thermal XPS Insulation",
            "grade_or_spec": "4mm APP Torch-On Membrane + Extruded Polystyrene",
            "unit": "sq ft",
            "qty_per_sqft": 0.55,
            "unit_cost": 125.0,
            "scores": {"durability": 97, "cost": 70, "eco": 88},
            "pros": ["Superior standing-water protection for heavy monsoon regions", "High energy efficiency for HVAC savings"],
            "cons": ["Requires certified applicator for seam welding"],
        },
    },
    "plumbing_electrical": {
        "basic": {
            "material_name": "PVC/uPVC Pipes + Standard FR PVC Wiring",
            "grade_or_spec": "IS 4985 uPVC + IS 694 Flame-Retardant Copper",
            "unit": "sq ft",
            "qty_per_sqft": 1.0,
            "unit_cost": 115.0,
            "scores": {"durability": 80, "cost": 95, "eco": 70},
            "pros": ["Meets core safety codes at lowest cost", "Easy spare-part availability"],
            "cons": ["Standard FR emits more smoke than FRLS/ZHFR in fires"],
        },
        "standard": {
            "material_name": "CPVC Hot/Cold Plumbing + FRLS Copper Wiring",
            "grade_or_spec": "ASTM D2846 CPVC + FRLS Multi-Strand Copper + RCCB",
            "unit": "sq ft",
            "qty_per_sqft": 1.0,
            "unit_cost": 165.0,
            "scores": {"durability": 93, "cost": 84, "eco": 80},
            "pros": ["Handles hot water up to 82°C without scaling", "Low-smoke FRLS insulation improves residential fire safety"],
            "cons": ["Requires proper solvent-cement curing before pressure testing"],
        },
        "premium": {
            "material_name": "PEX/Composite Manifold Plumbing + ZHFR Wiring & Surge Protection",
            "grade_or_spec": "Cross-Linked PEX / Concealed Cisterns + Zero-Halogen Cable",
            "unit": "sq ft",
            "qty_per_sqft": 1.0,
            "unit_cost": 245.0,
            "scores": {"durability": 97, "cost": 68, "eco": 88},
            "pros": ["Minimal concealed joints reduce leak risk", "Zero-halogen toxic-fume-free electrical safety"],
            "cons": ["Higher upfront cost and specialized crimping tools"],
        },
    },
}


def _score_option(scores: dict[str, int], priority: str, climate_zone: str, category: str) -> float:
    weights = {
        "durability": np.array([0.55, 0.25, 0.20]),
        "cost": np.array([0.25, 0.55, 0.20]),
        "eco": np.array([0.30, 0.20, 0.50]),
    }[priority]
    vec = np.array([scores["durability"], scores["cost"], scores["eco"]], dtype=float)
    score = float(np.dot(weights, vec))

    # Climate-aware bonus
    if climate_zone in ("coastal_humid", "heavy_rain") and category in ("steel", "roofing", "cement"):
        score = min(99.0, score + (2.5 if scores["durability"] >= 90 else -2.0))
    if climate_zone == "hot_dry" and category in ("walling", "roofing") and scores["eco"] >= 85:
        score = min(99.0, score + 2.0)

    return round(score, 2)


def recommend_materials(req: MaterialRecommendRequest) -> dict:
    selected_categories = req.categories or list(MATERIAL_CATALOG.keys())
    items: list[dict] = []

    for cat in selected_categories:
        if cat not in MATERIAL_CATALOG:
            continue
        spec = MATERIAL_CATALOG[cat][req.budget_tier]
        qty = round(spec["qty_per_sqft"] * req.built_up_area_sqft, 2)
        score = _score_option(spec["scores"], req.priority, req.climate_zone, cat)

        reason = (
            f"Selected for {req.budget_tier.title()} budget prioritizing {req.priority} "
            f"under {req.climate_zone.replace('_', ' ')} conditions."
        )
        items.append(
            {
                "budget_tier": req.budget_tier,
                "category": cat,
                "material_name": spec["material_name"],
                "grade_or_spec": spec["grade_or_spec"],
                "estimated_quantity": qty,
                "unit": spec["unit"],
                "estimated_unit_cost": spec["unit_cost"],
                "suitability_score": score,
                "pros_json": spec["pros"],
                "cons_json": spec["cons"],
                "recommendation_reason": reason,
                "is_selected": False,
            }
        )

    total_est_material_spend = round(
        sum(i["estimated_quantity"] * i["estimated_unit_cost"] for i in items), 2
    )
    return {
        "items": items,
        "comparison_summary": {
            "budget_tier": req.budget_tier,
            "climate_zone": req.climate_zone,
            "priority": req.priority,
            "estimated_package_cost": total_est_material_spend,
        },
    }


def compare_category_tiers(req: MaterialCompareRequest) -> dict:
    cat_data = MATERIAL_CATALOG[req.category]
    tiers: list[dict] = []
    for tier in ("basic", "standard", "premium"):
        spec = cat_data[tier]
        qty = round(spec["qty_per_sqft"] * req.built_up_area_sqft, 2)
        tiers.append(
            {
                "budget_tier": tier,
                "category": req.category,
                "material_name": spec["material_name"],
                "grade_or_spec": spec["grade_or_spec"],
                "estimated_quantity": qty,
                "unit": spec["unit"],
                "estimated_unit_cost": spec["unit_cost"],
                "suitability_score": round(float(np.mean(list(spec["scores"].values()))), 2),
                "pros_json": spec["pros"],
                "cons_json": spec["cons"],
                "recommendation_reason": f"{tier.title()} tier specification for {req.category}.",
                "is_selected": False,
            }
        )
    return {"category": req.category, "tiers": tiers}
