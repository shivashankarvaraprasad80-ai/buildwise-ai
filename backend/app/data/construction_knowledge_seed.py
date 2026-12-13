"""Grounded construction knowledge entries for BuildWise AI's PostgreSQL Knowledge Base.

IMPORTANT ENGINEERING & HONESTY POLICY:
- Entries reflect BuildWise AI's documented deterministic baseline assumptions (from cost_engine.py,
  planning_engine.py, material_engine.py, baseline_presets.py, and studio_3d_engine.py) plus general,
  non-fabricated residential construction workflow practices.
- Structural member sizing, soil bearing assumptions, rebar schedules, and live vendor pricing MUST NOT
  be treated as certified engineering specifications without licensed professional verification.
"""

from __future__ import annotations

DEFAULT_KNOWLEDGE_DISCLAIMER = (
    "Educational & conceptual planning guidance only. Obtain site-specific geotechnical testing, "
    "certified structural drawings, municipal approvals, and live local supplier quotations before construction."
)

CONSTRUCTION_KNOWLEDGE_SEED: list[dict] = [
    {
        "slug": "stage-01-site-prep-excavation",
        "category": "construction_stages",
        "topic": "Site Preparation, Survey Layout & Excavation Prerequisites",
        "stage_name": "Site Preparation & Excavation",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Site clearing, plot boundary staking, setback marking, and geotechnical soil verification "
            "precede any footing excavation."
        ),
        "detailed_guidance": (
            "Before excavating foundation trenches, confirm surveyed plot boundaries and setback lines "
            "against the approved municipal plan. Perform soil investigation to establish safe bearing "
            "capacity and groundwater depth so a licensed structural engineer can specify foundation type "
            "and depth. Keep excavated spoil away from trench edges, plan dewatering/shoring where needed, "
            "and inspect soil stratum at trench bottom before pouring plain cement concrete (PCC) bedding."
        ),
        "checklist_items_json": [
            "Verify survey pegs, road frontage alignment, and permitted setback margins",
            "Confirm soil investigation / bearing capacity report before foundation work",
            "Check utilities (water lines, cables, septic clearances) prior to excavation",
            "Maintain safe trench side clearance and arrange dewatering if water table is high",
            "Obtain engineer sign-off on excavated trench bottom and bedding preparation",
        ],
        "keywords_json": [
            "excavation",
            "site preparation",
            "soil",
            "bearing capacity",
            "layout marking",
            "setback",
            "anti-termite",
            "trench",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates ~1.5% of base materials and ~6.0% of base labour to Excavation (cost_engine.py PHASE_WEIGHTS).",
            "Excavation depth and shoring geometry depend strictly on local geotechnical report and engineer design.",
        ],
        "source_reference": "BuildWise AI Stage Sequence (baseline_presets.py & cost_engine.py) + Site Safety Checklist",
        "verification_status": "requires_engineer_verification",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-02-foundation-plinth",
        "category": "construction_stages",
        "topic": "Foundation Footings, Plinth Beam & Moisture Protection",
        "stage_name": "Foundation & Plinth Beam",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Footing geometry, reinforcement placement, concrete cover blocks, and plinth-level "
            "damp-proofing require pre-pour structural engineer inspection."
        ),
        "detailed_guidance": (
            "A clean leveling bed (PCC) provides an even base prior to placing footing reinforcement cages. "
            "Verify column starter alignment, clear cover blocks, bar diameters, lap lengths, and form bracing "
            "directly against certified structural drawings before concreting. Once footings reach required "
            "strength per engineer schedule, backfill in compacted layers and construct the plinth beam "
            "with a continuous damp-proof barrier where detailed to limit rising soil moisture."
        ),
        "checklist_items_json": [
            "Inspect PCC leveling bed cleanliness and center-line grid accuracy",
            "Check footing/column reinforcement sizes, spacing, lap zones, and cover blocks with engineer",
            "Verify watertight formwork and vertical plumb of column starters before pour",
            "Backfill trenches in compacted layers without disturbing green concrete",
            "Include damp-proof treatment at plinth level as specified by architect/engineer",
        ],
        "keywords_json": [
            "foundation",
            "footing",
            "plinth",
            "plinth beam",
            "pcc",
            "backfill",
            "damp proof",
            "rebar",
            "cover block",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates ~12.5% of base materials and ~11.0% of base labour to Foundation work (cost_engine.py PHASE_WEIGHTS).",
            "BuildWise 3D Studio foundation pads are schematic placeholders and never substitute for engineered footing designs.",
        ],
        "source_reference": "BuildWise AI Stage Sequence & Cost Engine Phase Weights (cost_engine.py)",
        "verification_status": "requires_engineer_verification",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-03-superstructure-rcc",
        "category": "construction_stages",
        "topic": "Columns, Beams & Slab Superstructure Execution",
        "stage_name": "Superstructure (Columns, Beams & Slabs)",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Superstructure concreting relies on rigid shuttering, engineer-verified steel detailing, "
            "mechanical vibration during pours, and uninterrupted moisture curing."
        ),
        "detailed_guidance": (
            "Before pouring columns, beams, or floor slabs, confirm prop spacing, shuttering level/plumb, "
            "sealed joints to prevent cement slurry leakage, electrical conduit/fan-box sleeves embedded "
            "in slabs, and engineer approval of reinforcement cages. During concreting, compact concrete "
            "with mechanical vibrators without segregating the mix, finish slab top slopes cleanly, and "
            "follow the structural engineer's curing and shuttering-stripping schedule strictly."
        ),
        "checklist_items_json": [
            "Confirm shuttering prop stability, bracing, and sealed joints prior to slab pour",
            "Obtain structural engineer pre-pour sign-off on beam/slab reinforcement and crank bars",
            "Verify slab electrical conduits, sleeves, and plumbing cutouts before concrete placement",
            "Avoid water addition at site beyond specified mix design tolerances",
            "Follow engineer guidance on moisture curing duration and minimum stripping times",
        ],
        "keywords_json": [
            "superstructure",
            "column",
            "beam",
            "slab",
            "rcc",
            "shuttering",
            "formwork",
            "vibrator",
            "structural",
            "deshuttering",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates ~25.0% of base materials and ~21.0% of base labour to Structural Work (cost_engine.py PHASE_WEIGHTS).",
            "All column sizes, beam spans, concrete grades, and steel ratios must come from licensed structural drawings.",
        ],
        "source_reference": "BuildWise AI Structural Stage Guidance & Cost Engine (cost_engine.py)",
        "verification_status": "requires_engineer_verification",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-04-brickwork-masonry",
        "category": "construction_stages",
        "topic": "Brickwork, Concrete Block & AAC Block Masonry Execution",
        "stage_name": "Brickwork & Masonry",
        "applicable_region": "General Residential (India Baseline)",
        "summary": (
            "Masonry execution differs between clay bricks, solid concrete blocks, and lightweight "
            "AAC blocks—each requires specific bedding mortar, alignment checks, and sill/lintel bands."
        ),
        "detailed_guidance": (
            "Clay bricks should be pre-soaked before laying so dry bricks do not pull mixing water from "
            "cement-sand mortar, whereas AAC blocks generally use thin-bed polymer-modified adhesive mortar "
            "and specialized anchors for heavy wall-mounted fixtures. Maintain staggered vertical joints, "
            "check wall plumb with spirit level and line-dori, provide sill and lintel reinforcement/concrete "
            "bands around window and door openings as specified, and cure cement-mortar masonry walls evenly."
        ),
        "checklist_items_json": [
            "Use cement-sand mortar for clay/solid blocks or thin-bed adhesive mortar for AAC blocks",
            "Check wall vertical plumb, horizontal courses, and staggered vertical mortar joints",
            "Provide lintel/sill support over door and window openings as detailed",
            "Allow freshly built walls to set before cutting shallow utility chases",
            "Cure cement-mortar brickwork thoroughly before applying plaster",
        ],
        "keywords_json": [
            "brickwork",
            "masonry",
            "aac",
            "aac blocks",
            "clay bricks",
            "concrete blocks",
            "mortar",
            "lintel",
            "sill",
            "partition wall",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates ~13.5% of base materials and ~13.0% of base labour to Masonry (cost_engine.py PHASE_WEIGHTS).",
            "Conceptual thumb-rules estimate ~8.5 to 9.8 bricks/sq ft across quality tiers, or ~3.1 AAC blocks/sq ft (material_engine.py).",
        ],
        "source_reference": "BuildWise AI Material Catalog (material_engine.py) & Cost Engine (cost_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-05-mep-rough-ins",
        "category": "construction_stages",
        "topic": "MEP Rough-Ins: Concealed Plumbing & Electrical Pressure/Safety Checks",
        "stage_name": "MEP Rough-Ins (Plumbing & Electrical)",
        "applicable_region": "General Residential (India Baseline)",
        "summary": (
            "Pressure-test concealed plumbing joints and verify electrical conduits, earthing, and RCCB "
            "provisions before walls are plastered or closed."
        ),
        "detailed_guidance": (
            "Concealed plumbing leaks or undersized electrical conduits are costly to fix after plastering "
            "and tiling. Allow solvent-cement CPVC/uPVC joints adequate setting time before conducting a "
            "hydrostatic pressure test. Keep plumbing and electrical chases separate, avoid cutting into "
            "structural RCC columns/beams when routing pipes or conduits, verify hot/cold line spacing for "
            "mixers, and ensure dedicated earthing and residual current protection are planned with licensed trades."
        ),
        "checklist_items_json": [
            "Pressure-test concealed water supply and drainage lines before closing wall chases",
            "Verify floor trap slopes and sanitary outlet levels prior to sunken slab filling",
            "Keep electrical conduits free of sharp bends and avoid cutting structural columns/beams",
            "Label circuit runs (lighting, AC, kitchen power, geysers) at distribution board",
            "Verify solvent-cement curing and joint cleanliness per manufacturer guidelines",
        ],
        "keywords_json": [
            "mep",
            "plumbing",
            "electrical",
            "cpvc",
            "upvc",
            "wiring",
            "conduit",
            "pressure test",
            "earthing",
            "rccb",
            "rough-in",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates ~6.5% material / ~6.5% labour to Electrical and ~7.0% material / ~6.5% labour to Plumbing (cost_engine.py).",
            "Indicative counts use ~0.055 electrical points/sq ft and ~0.018 plumbing fixtures/sq ft as early estimates.",
        ],
        "source_reference": "BuildWise AI Material Catalog (material_engine.py) & Cost Engine (cost_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-06-plastering-flooring-waterproofing",
        "category": "construction_stages",
        "topic": "Plastering, Wet-Area Waterproofing & Flooring Tile Installation",
        "stage_name": "Plastering, Flooring & Finishes",
        "applicable_region": "General Residential (India Baseline)",
        "summary": (
            "Clean substrate preparation, curing of cement plaster, bathroom/terrace waterproofing leak "
            "tests, and proper tile bedding prevent dampness and debonding."
        ),
        "detailed_guidance": (
            "Hack/roughen smooth RCC faces and pre-wet masonry joints lightly before cement plastering so "
            "plaster adheres evenly without hairline shrinkage cracks; cure freshly plastered surfaces. "
            "For bathrooms, balconies, and terraces, complete multi-coat waterproofing on clean dust-free "
            "substrates and run a standing-water leak test before screeding or tiling. During flooring, "
            "maintain continuous mortar/adhesive coverage under tile corners and verify positive slope to drains."
        ),
        "checklist_items_json": [
            "Ensure plaster thickness uniformity using level bull-marks and chicken-mesh at masonry-RCC junctions",
            "Water-cure fresh cement plaster consistently to limit shrinkage cracking",
            "Conduct standing-water leak check on wet areas and roof waterproofing before screed/tiling",
            "Check tile surface levelness, spacer grout joints, and absence of hollow backing sounds",
            "Verify bathroom floor slope directs water smoothly toward floor traps",
        ],
        "keywords_json": [
            "plaster",
            "plastering",
            "flooring",
            "tiles",
            "vitrified",
            "waterproofing",
            "terrace",
            "bathroom",
            "screed",
            "grout",
            "dampness",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates Plastering (~7.5% mat / ~11.0% lab) and Flooring (~11.5% mat / ~9.5% lab).",
            "Conceptual flooring material quantity uses ~0.95x to ~1.08x built-up area accounting for skirting and cutting wastage.",
        ],
        "source_reference": "BuildWise AI Material Catalog (material_engine.py) & Cost Engine (cost_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "stage-07-painting-fixtures-handover",
        "category": "construction_stages",
        "topic": "Painting Preparation, Doors/Windows & Final Handover Snag Checks",
        "stage_name": "Painting, Fixtures & Handover",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Verify low wall moisture before wall putty and primer, seal exterior window frames, and test "
            "every tap, drain, lock, and circuit during final snag inspection."
        ),
        "detailed_guidance": (
            "Applying primer or emulsion paint over damp freshly plastered walls leads to blistering and "
            "efflorescence; verify plaster walls are adequately dry before putty, sanding, primer, and finish coats. "
            "Check smooth operation and perimeter weather-sealing on doors and windows, test electrical outlets "
            "and MCB trip switches under load, run plumbing fixtures simultaneously to verify drainage flow, "
            "and document any defects in a final snag checklist prior to handover."
        ),
        "checklist_items_json": [
            "Check plaster dryness before applying wall putty, primer, and finish paint coats",
            "Inspect exterior weather-sealant around window frames and balcony railings",
            "Test all plumbing traps, flush valves, pressure balance, and slope drainage",
            "Test electrical switches, earthing continuity, MCB/RCCB tripping, and appliance points",
            "Complete room-by-room snag walkthrough before final contractor settlement",
        ],
        "keywords_json": [
            "painting",
            "putty",
            "primer",
            "doors",
            "windows",
            "fixtures",
            "handover",
            "snag",
            "finishing",
            "emulsion",
        ],
        "assumptions_json": [
            "Conceptual BOQ allocates Painting (~5.5% mat / ~7.0% lab) and Finishing (~9.5% mat / ~8.5% lab).",
            "Indicative paint (~0.11 L/sq ft) and putty (~0.45 kg/sq ft) estimates exclude specialty textures.",
        ],
        "source_reference": "BuildWise AI Cost Engine (cost_engine.py) & Handover Inspection Principles",
        "verification_status": "conceptual_guidance",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": False,
    },
    {
        "slug": "curing-hydration-schedule-guidance",
        "category": "engineering_safety",
        "topic": "Concrete & Plaster Curing Principles (Moisture Retention & Strength Gain)",
        "stage_name": "Superstructure (Columns, Beams & Slabs)",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Continuous moisture curing preserves hydration reactions, improves durability, and minimizes "
            "shrinkage cracking across concrete slabs, columns, masonry, and plaster."
        ),
        "detailed_guidance": (
            "Cement requires sustained moisture to hydrate fully and achieve target strength and low permeability. "
            "Keep newly poured flat slabs continuously moist (such as clean water ponding or saturated curing mats) "
            "and wrap vertical columns/beams with wet hessian/burlap kept damp, especially in hot or windy weather. "
            "Blended cements (such as PPC fly-ash or PSC slag cement noted in BuildWise Material Advisor) often "
            "gain strength more gradually than rapid-hardening OPC grades and benefit from attentive early moist curing. "
            "Confirm exact curing duration and formwork stripping dates with your structural engineer."
        ),
        "checklist_items_json": [
            "Start curing promptly once concrete surface finishes setting without washing away cement paste",
            "Maintain continuous dampness (ponding on slabs; wet wrapping on vertical members)",
            "Extend diligent moist curing in hot, dry, or windy ambient weather",
            "Obtain structural engineer approval before removing slab props or cantilever formwork",
        ],
        "keywords_json": [
            "curing",
            "cure",
            "hydration",
            "ponding",
            "hessian",
            "slab curing",
            "rcc curing",
            "plaster curing",
            "shrinkage",
            "water curing",
        ],
        "assumptions_json": [
            "BuildWise Material Advisor notes blended PPC/PSC mixes require strict moisture-curing discipline (material_engine.py).",
            "Exact curing duration (days) varies with cement chemistry, mix design, member type, and climate—confirm with site engineer.",
        ],
        "source_reference": "BuildWise AI Material Catalog Notes (material_engine.py) & Curing Best Practices",
        "verification_status": "requires_engineer_verification",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "cost-estimation-boq-assumptions",
        "category": "cost_assumptions",
        "topic": "BuildWise 10-Phase Cost Estimation & Quantity Thumb-Rule Assumptions",
        "stage_name": "",
        "applicable_region": "General Residential (India & US Baseline Presets)",
        "summary": (
            "Explains how BuildWise AI computes preliminary material quantities, 10-phase BOQ weights, "
            "additional soft costs, and contingency reserves from built-up area and quality tier."
        ),
        "detailed_guidance": (
            "BuildWise AI's Cost Estimator computes bulk quantities from user-supplied built-up area and quality tier "
            "(basic, standard, or premium): cement bags/sq ft (0.38 / 0.42 / 0.46), TMT steel kg/sq ft (3.6 / 4.2 / 4.8), "
            "sand cft/sq ft (1.65 / 1.80 / 1.95), aggregate cft/sq ft (1.25 / 1.35 / 1.45), and bricks/sq ft "
            "(8.5 / 9.2 / 9.8). Base material and labour amounts are then distributed across 10 construction phases "
            "(Excavation, Foundation, Structural Work, Masonry, Plastering, Flooring, Electrical, Plumbing, Painting, "
            "and Finishing), with default percentage add-ons for architectural fees (4%), permits (2%), MEP utilities "
            "(8%), and contingency reserve (5%), all editable by the user."
        ),
        "checklist_items_json": [
            "Supply accurate built-up area (sq ft) across all proposed floors (e.g. G+1)",
            "Replace preset regional unit rates with actual local vendor and contractor quotations",
            "Review soft-cost allowances (design fees, permits, utility connections, 5%+ contingency)",
            "Never use conceptual steel kg/sq ft factors for rebar ordering—use certified structural BOQs",
        ],
        "keywords_json": [
            "cost",
            "estimate",
            "budget",
            "boq",
            "quantity",
            "cement",
            "steel",
            "sand",
            "aggregate",
            "bricks",
            "contingency",
            "labour",
            "per sqft",
        ],
        "assumptions_json": [
            "Factors are conceptual thumb-rules defined in cost_engine.py (TIER_QUANTITY_FACTORS & PHASE_WEIGHTS).",
            "Preset unit rates are illustrative baselines only—not live verified market prices.",
        ],
        "source_reference": "BuildWise AI Cost Engine Specification (backend/app/services/cost_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "hyderabad-indicative-budget-baseline",
        "category": "cost_assumptions",
        "topic": "Hyderabad Residential Editable Baseline Preset (Sample Reference)",
        "stage_name": "",
        "applicable_region": "Hyderabad, Telangana (India)",
        "summary": (
            "Documents the editable indicative rate preset configured in BuildWise AI for Hyderabad "
            "residential planning (cement, steel, sand, aggregate, bricks, and labour)."
        ),
        "detailed_guidance": (
            "For Hyderabad, Telangana early-stage budgeting, BuildWise AI includes an editable sample rate preset: "
            "cement ~INR 395/bag, steel ~INR 69/kg, sand ~INR 62/cft, aggregate ~INR 48/cft, bricks ~INR 8.5/unit, "
            "civil/finishing labour ~INR 390/sq ft, and finishing allowance ~INR 325/sq ft (standard tier baseline). "
            "These are illustrative planning figures only and vary substantially by quarry distance, brand, floor "
            "count, soil depth, and current local vendor quotations."
        ),
        "checklist_items_json": [
            "Verify current local cement, steel, sand/M-sand, and aggregate vendor quotes in Hyderabad",
            "Adjust labour rate based on whether contract is labour-only or turnkey",
            "Account separately for municipal GHMC/HMDA fees, borewell/sump, and boundary walls",
        ],
        "keywords_json": [
            "hyderabad",
            "telangana",
            "inr",
            "rate",
            "preset",
            "30x40",
            "greenvise",
            "sample rate",
            "budget",
            "lakh",
        ],
        "assumptions_json": [
            "Rates match BASELINE_REGIONAL_PRESETS['hyderabad_telangana'] in app/data/baseline_presets.py.",
            "Explicitly NOT verified supplier quotations; user edits are expected before final budgeting.",
        ],
        "source_reference": "BuildWise AI Regional Presets (backend/app/data/baseline_presets.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "material-selection-cement-steel-walling",
        "category": "materials_guidance",
        "topic": "Material Trade-Offs: Cement, TMT Steel, Walling, Flooring & Roofing",
        "stage_name": "",
        "applicable_region": "General Residential (India Baseline)",
        "summary": (
            "Compares basic, standard, and premium residential material options stored in BuildWise "
            "Material Advisor across durability, cost, eco-efficiency, and climate conditions."
        ),
        "detailed_guidance": (
            "BuildWise Material Advisor scores six categories (cement, steel, walling, flooring, roofing, and "
            "plumbing/electrical) based on user priority (durability, cost, or eco) and climate zone (moderate, "
            "coastal_humid, hot_dry, heavy_rain). Key trade-offs in the catalog include: PPC fly-ash blends (lower "
            "heat of hydration) vs OPC 43/53 or slag cement (faster early strength or sulfate resistance); Fe 500 vs "
            "Fe 500D ductile / corrosion-resistant TMT bars; Concrete blocks vs lightweight AAC blocks (thermal "
            "insulation and lower dead weight) vs kiln bricks; and elastomeric cool-roof waterproofing vs multi-layer "
            "APP membranes in heavy rainfall zones. Final material grades must match engineer specifications."
        ),
        "checklist_items_json": [
            "Prioritize corrosion-resistant steel/cement options in coastal or high-humidity regions",
            "Consider thermal insulation materials (e.g., AAC blocks, reflective roof coatings) in hot-dry climates",
            "Request batch mill test certificates for steel and cement deliveries on site",
            "Confirm walling and rebar grade compatibility with structural engineer before procurement",
        ],
        "keywords_json": [
            "material",
            "materials",
            "cement",
            "ppc",
            "opc",
            "steel",
            "tmt",
            "fe500",
            "fe500d",
            "aac",
            "brick",
            "flooring",
            "roofing",
            "waterproofing",
            "climate",
        ],
        "assumptions_json": [
            "Suitability scores and unit costs come directly from MATERIAL_CATALOG in backend/app/services/material_engine.py.",
            "Catalog unit costs are indicative comparison baselines, not binding supplier quotes.",
        ],
        "source_reference": "BuildWise AI Material Engine Catalog (backend/app/services/material_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "house-planning-setbacks-circulation",
        "category": "planning_concepts",
        "topic": "Conceptual House Planning, Setbacks, Room Sizing & Wet-Wall Alignment",
        "stage_name": "",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Explains proportional setbacks, ground coverage, circulation space, and room sizing rules "
            "used by BuildWise Smart House Planner."
        ),
        "detailed_guidance": (
            "Smart House Planner derives a buildable footprint by applying proportional conceptual setbacks "
            "(bounded front 4–10 ft, rear 3–8 ft, sides 2.5–6 ft) to the plot dimensions, then arranges living, "
            "kitchen, bedroom, bathroom, and staircase/circulation zones cleanly across floors without overlap. "
            "It flags compact bedrooms (<75 sq ft) so users can add a floor or adjust room counts, includes ~10% "
            "conceptual allowance for wall thickness in gross built-up figures, and promotes aligning bathrooms "
            "and kitchens near shared plumbing shafts. Always verify actual setback rules against local municipal bylaws."
        ),
        "checklist_items_json": [
            "Check permitted setbacks, FAR/FSI, and height limits under local municipal authority rules",
            "Align stacked bathrooms and kitchens vertically on multi-floor builds to simplify plumbing",
            "Maintain clear staircase and passage width for safe furniture movement and egress",
            "Provide cross-ventilation windows on exterior walls for habitable rooms",
        ],
        "keywords_json": [
            "house plan",
            "planner",
            "floor plan",
            "setback",
            "room",
            "bedroom",
            "kitchen",
            "bathroom",
            "staircase",
            "orientation",
            "bhk",
            "layout",
            "plot",
        ],
        "assumptions_json": [
            "Conceptual packing and setback bounds reflect backend/app/services/planning_engine.py.",
            "Layout output is strictly a preliminary architectural concept—not construction-ready blueprints.",
        ],
        "source_reference": "BuildWise AI Smart House Planner (backend/app/services/planning_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "3d-studio-visualization-limitations",
        "category": "planning_concepts",
        "topic": "3D Construction Studio Stages & Offline Rule-Based Modifications",
        "stage_name": "",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Covers the 12 procedural 3D construction simulation stages, supported rule-based geometry "
            "modifications, and BIM safety boundaries."
        ),
        "detailed_guidance": (
            "BuildWise 3D Construction Studio visualizes residential concepts procedurally from Empty Plot (Stage 1) "
            "through Excavation, Foundation, Plinth, Structural Framework, Brickwork, Upper Floors, Roofing, MEP, "
            "Plastering/Flooring, Doors/Windows/Painting, and Architectural Finishing (Stage 12). Users can adjust "
            "floors, bedrooms, bathrooms, roof type (flat/gable/hip), exterior style, balconies, window density, "
            "staircase placement, and parking spaces deterministically. Geometry represents schematic massing only "
            "and does not calculate structural loads or reinforcement."
        ),
        "checklist_items_json": [
            "Specify explicit parameters (e.g., floor count, roof type, balcony toggle, room dimensions)",
            "Exported GLB/GLTF models preserve conceptual proportions for visualization review",
            "Do not use schematic 3D column/footing dimensions as structural construction specs",
        ],
        "keywords_json": [
            "3d",
            "studio",
            "glb",
            "gltf",
            "roof",
            "gable",
            "hip",
            "flat",
            "balcony",
            "simulation",
            "12 stages",
            "visualization",
        ],
        "assumptions_json": [
            "12 visual stages and material definitions correspond to backend/app/services/studio_3d_engine.py.",
        ],
        "source_reference": "BuildWise AI 3D Studio Engine (backend/app/services/studio_3d_engine.py)",
        "verification_status": "application_baseline",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
    {
        "slug": "site-photo-monitoring-verification",
        "category": "site_monitoring",
        "topic": "Construction Site Monitoring, Photographs & Engineer Approval Policy",
        "stage_name": "",
        "applicable_region": "General Residential (Conceptual)",
        "summary": (
            "Clarifies what site photographs can track visually versus what requires physical site "
            "testing and formal engineer approval."
        ),
        "detailed_guidance": (
            "Uploaded construction site photographs help project owners and managers maintain an organized, "
            "dated visual timeline tied to project stages. However, ordinary photographs only reveal visible "
            "surface work and cannot establish hidden steel reinforcement details, concrete compressive strength, "
            "curing quality inside slabs, or foundation bearing integrity. Official stage completion percentages "
            "and contractor milestone payments in BuildWise AI must be verified physically and approved by a qualified engineer."
        ),
        "checklist_items_json": [
            "Tag uploaded site photographs with inspection date, zone/location note, and construction stage",
            "Maintain consistent camera angles over time for clear visual comparison",
            "Verify hidden structural, waterproofing, and MEP pressure tests in person before approval",
        ],
        "keywords_json": [
            "monitoring",
            "photo",
            "photograph",
            "progress",
            "approval",
            "engineer review",
            "inspection",
            "stage completion",
            "expense",
        ],
        "assumptions_json": [
            "Aligned with human-in-the-loop review rules in backend/app/api/v1/monitoring.py and pdf_service.py.",
        ],
        "source_reference": "BuildWise AI Site Monitoring Governance (monitoring.py & pdf_service.py)",
        "verification_status": "requires_engineer_verification",
        "engineering_disclaimer": DEFAULT_KNOWLEDGE_DISCLAIMER,
        "requires_professional_verification": True,
    },
]
