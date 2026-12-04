from app.schemas.house_plan import HousePlanGenerateRequest

PRELIMINARY_DISCLAIMER = (
    "PRELIMINARY CONCEPT ONLY: This layout and room sizing are automated conceptual estimates "
    "for early space planning. They must be reviewed, modified, and certified by a licensed "
    "architect and structural engineer against local municipal bylaws, soil conditions, and building codes."
)


def _compute_setbacks(width_ft: float, length_ft: float) -> dict[str, float]:
    front = round(max(4.0, min(10.0, length_ft * 0.12)), 1)
    rear = round(max(3.0, min(8.0, length_ft * 0.08)), 1)
    side = round(max(2.5, min(6.0, width_ft * 0.08)), 1)
    return {"front": front, "rear": rear, "left": side, "right": side}


def _pack_rooms_into_grid(
    footprint_w: float,
    footprint_l: float,
    room_specs: list[dict],
) -> list[dict]:
    """Pack rooms into horizontal bands inside the buildable footprint without overlap."""
    if not room_specs:
        return []

    total_weight = sum(r["weight"] for r in room_specs)
    placed_rooms: list[dict] = []

    # Group into 2-3 rows to produce realistic proportions
    rows: list[list[dict]] = []
    per_row = 2 if len(room_specs) <= 4 else 3
    for i in range(0, len(room_specs), per_row):
        rows.append(room_specs[i : i + per_row])

    current_y = 0.0
    for row_idx, row in enumerate(rows):
        row_weight = sum(r["weight"] for r in row)
        if row_idx == len(rows) - 1:
            row_h = max(3.0, round(footprint_l - current_y, 2))
        else:
            row_h = round(footprint_l * (row_weight / total_weight), 2)

        current_x = 0.0
        for col_idx, room in enumerate(row):
            if col_idx == len(row) - 1:
                room_w = max(3.0, round(footprint_w - current_x, 2))
            else:
                room_w = round(footprint_w * (room["weight"] / row_weight), 2)

            area = round(room_w * row_h, 1)
            placed_rooms.append(
                {
                    "name": room["name"],
                    "room_type": room["room_type"],
                    "width_ft": round(room_w, 1),
                    "length_ft": round(row_h, 1),
                    "area_sqft": area,
                    "x_ft": round(current_x, 2),
                    "y_ft": round(current_y, 2),
                    "notes": room["notes"],
                }
            )
            current_x += room_w
        current_y += row_h

    return placed_rooms


def generate_house_plan(req: HousePlanGenerateRequest) -> dict:
    plot_area_sqft = round(req.plot_width_ft * req.plot_length_ft, 2)
    setbacks = _compute_setbacks(req.plot_width_ft, req.plot_length_ft)

    buildable_w = round(max(12.0, req.plot_width_ft - setbacks["left"] - setbacks["right"]), 2)
    buildable_l = round(max(14.0, req.plot_length_ft - setbacks["front"] - setbacks["rear"]), 2)
    footprint_sqft = round(buildable_w * buildable_l, 2)
    ground_coverage_pct = round((footprint_sqft / plot_area_sqft) * 100.0, 1)

    floors_data: list[dict] = []
    remaining_bedrooms = req.bedrooms
    remaining_bathrooms = req.bathrooms
    remaining_kitchens = req.kitchens
    remaining_living = req.living_areas

    for floor_idx in range(req.num_floors):
        floors_left = req.num_floors - floor_idx
        room_specs: list[dict] = []

        if remaining_living > 0:
            take = 1 if floors_left > 1 else remaining_living
            for i in range(take):
                label = "Living & Dining Hall" if floor_idx == 0 else f"Family Lounge {i + 1}"
                room_specs.append(
                    {
                        "name": label,
                        "room_type": "living",
                        "weight": 2.4,
                        "notes": f"Oriented toward {req.orientation} daylight entry",
                    }
                )
            remaining_living -= take

        if remaining_kitchens > 0:
            take = 1 if floors_left > 1 else remaining_kitchens
            for i in range(take):
                room_specs.append(
                    {
                        "name": "Kitchen & Utility" if i == 0 else f"Kitchenette {i + 1}",
                        "room_type": "kitchen",
                        "weight": 1.3,
                        "notes": "Plumbing shaft aligned with bath wet-wall",
                    }
                )
            remaining_kitchens -= take

        beds_here = max(1 if floor_idx == 0 and req.bedrooms >= req.num_floors else 0, round(remaining_bedrooms / floors_left))
        beds_here = min(beds_here, remaining_bedrooms)
        for b in range(beds_here):
            bed_num = req.bedrooms - remaining_bedrooms + b + 1
            is_master = bed_num == 1
            room_specs.append(
                {
                    "name": "Master Bedroom" if is_master else f"Bedroom {bed_num}",
                    "room_type": "bedroom",
                    "weight": 1.8 if is_master else 1.5,
                    "notes": "Includes wardrobe niche & cross-ventilation window",
                }
            )
        remaining_bedrooms -= beds_here

        baths_here = max(1 if remaining_bathrooms > 0 else 0, round(remaining_bathrooms / floors_left))
        baths_here = min(baths_here, remaining_bathrooms)
        for bt in range(baths_here):
            bath_num = req.bathrooms - remaining_bathrooms + bt + 1
            room_specs.append(
                {
                    "name": f"Bathroom {bath_num}",
                    "room_type": "bathroom",
                    "weight": 0.75,
                    "notes": "Ventilated shaft & waterproofing zone",
                }
            )
        remaining_bathrooms -= baths_here

        if req.num_floors > 1 or len(room_specs) > 2:
            room_specs.append(
                {
                    "name": "Staircase & Lobby" if req.num_floors > 1 else "Foyer & Passage",
                    "room_type": "circulation",
                    "weight": 0.9,
                    "notes": "3.5 ft minimum clear circulation width",
                }
            )

        rooms = _pack_rooms_into_grid(buildable_w, buildable_l, room_specs)
        floor_label = "Ground Floor" if floor_idx == 0 else f"Floor {floor_idx}"
        floors_data.append(
            {
                "floor_number": floor_idx,
                "label": floor_label,
                "allocated_sqft": footprint_sqft,
                "footprint_width_ft": buildable_w,
                "footprint_length_ft": buildable_l,
                "rooms": rooms,
            }
        )

    total_built_up_sqft = round(footprint_sqft * req.num_floors, 2)

    warnings: list[str] = []
    for fl in floors_data:
        for rm in fl["rooms"]:
            if rm["room_type"] == "bedroom" and rm["area_sqft"] < 75:
                warnings.append(
                    f"{fl['label']} {rm['name']} ({rm['area_sqft']:.0f} sq ft) is compact; consider adding a floor or reducing room count."
                )
                break
        if warnings:
            break

    return {
        "title": req.title,
        "plot_width_ft": req.plot_width_ft,
        "plot_length_ft": req.plot_length_ft,
        "plot_area_sqft": plot_area_sqft,
        "num_floors": req.num_floors,
        "bedrooms": req.bedrooms,
        "bathrooms": req.bathrooms,
        "kitchens": req.kitchens,
        "living_areas": req.living_areas,
        "orientation": req.orientation,
        "total_built_up_sqft": total_built_up_sqft,
        "is_preliminary": True,
        "disclaimer": PRELIMINARY_DISCLAIMER,
        "layout_json": {
            "setbacks_ft": setbacks,
            "buildable_width_ft": buildable_w,
            "buildable_length_ft": buildable_l,
            "ground_coverage_pct": ground_coverage_pct,
            "warnings": warnings,
            "floors": floors_data,
        },
        "assumptions_json": {
            "setback_rule": "Proportional residential perimeter setbacks (8%-12% bounded)",
            "wall_thickness_allowance": "Gross built-up includes ~10% internal/external wall thickness",
            "structural_note": "Column grid and slab thickness require structural engineer design",
        },
    }
