import re

from app.core.exceptions import AppException
from app.schemas.house_plan import HousePlanGenerateRequest
from app.schemas.studio_3d import AIDesignPatch, BuildingConfigInput
from app.services.planning_engine import _compute_setbacks, generate_house_plan

STUDIO_DISCLAIMER = (
    "CONCEPTUAL 3D VISUALIZATION ONLY: This 3D site, building model, and construction stage simulation "
    "are preliminary architectural visualizations. Foundation depths, column/beam footprints, slab spans, "
    "and material appearances are schematic only and do NOT represent certified structural engineering or BIM construction drawings."
)

SIMULATION_STAGES = [
    {
        "stage_number": 1,
        "name": "Empty Construction Plot",
        "description": "Raw plot boundary, road access, site orientation, and survey stakes.",
        "visual_state_json": {"active_types": ["site"], "progress_weight": 0},
    },
    {
        "stage_number": 2,
        "name": "Site Preparation & Excavation",
        "description": "Site clearing, setback layout marking, and conceptual foundation trenching.",
        "visual_state_json": {"active_types": ["excavation", "staging"], "progress_weight": 8},
    },
    {
        "stage_number": 3,
        "name": "Foundation Construction",
        "description": "Conceptual isolated footing pads and sub-grade base preparation.",
        "visual_state_json": {"active_types": ["foundation"], "progress_weight": 17},
    },
    {
        "stage_number": 4,
        "name": "Plinth & Ground-Level Structure",
        "description": "Plinth perimeter beam, ground-floor slab base, and entrance steps.",
        "visual_state_json": {"active_types": ["plinth", "ground_slab"], "progress_weight": 25},
    },
    {
        "stage_number": 5,
        "name": "Columns, Beams & Structural Framework",
        "description": "Ground-floor schematic structural column and tie-beam framing.",
        "visual_state_json": {"active_types": ["column_g", "beam_g"], "progress_weight": 34},
    },
    {
        "stage_number": 6,
        "name": "Brickwork & Wall Construction",
        "description": "Ground-floor exterior masonry enclosure and interior room partitions.",
        "visual_state_json": {"active_types": ["wall_g", "partition_g"], "progress_weight": 44},
    },
    {
        "stage_number": 7,
        "name": "Upper-Floor Structural Construction",
        "description": "Upper floor slabs, schematic framing, stairs, balconies, and upper walls.",
        "visual_state_json": {"active_types": ["upper_slab", "upper_frame", "upper_wall", "staircase", "balcony"], "progress_weight": 58},
    },
    {
        "stage_number": 8,
        "name": "Roofing & Slab Completion",
        "description": "Top roof slab or pitched gable/hip roof structure and parapet.",
        "visual_state_json": {"active_types": ["roof", "parapet"], "progress_weight": 68},
    },
    {
        "stage_number": 9,
        "name": "Electrical & Plumbing Visualization",
        "description": "Conceptual vertical plumbing stacks and electrical conduit routing.",
        "visual_state_json": {"active_types": ["mep_plumbing", "mep_electrical"], "progress_weight": 76},
    },
    {
        "stage_number": 10,
        "name": "Plastering & Flooring",
        "description": "Interior/exterior cement plaster coat and room flooring tiles.",
        "visual_state_json": {"active_types": ["plaster", "flooring"], "progress_weight": 85},
    },
    {
        "stage_number": 11,
        "name": "Doors, Windows & Painting",
        "description": "Door frames, glazed window units, balcony railings, and primer/paint.",
        "visual_state_json": {"active_types": ["door", "window", "railing", "paint"], "progress_weight": 93},
    },
    {
        "stage_number": 12,
        "name": "Final Architectural Finishing",
        "description": "Boundary walls, entrance gate, parking paving, landscaping, and handover finish.",
        "visual_state_json": {"active_types": ["boundary_wall", "landscape", "finishing"], "progress_weight": 100},
    },
]

MATERIAL_LIBRARY = {
    "concrete": {"label": "Plain Concrete", "color": "#94A3B8", "roughness": 0.88, "metalness": 0.05},
    "reinforced_concrete": {"label": "Reinforced Concrete (Schematic)", "color": "#64748B", "roughness": 0.78, "metalness": 0.12},
    "brick": {"label": "Clay / Masonry Brick", "color": "#B4533C", "roughness": 0.85, "metalness": 0.02},
    "cement_plaster": {"label": "Cement Plaster", "color": "#E2E8F0", "roughness": 0.80, "metalness": 0.02},
    "glass": {"label": "Architectural Glass", "color": "#7DD3FC", "roughness": 0.08, "metalness": 0.15, "opacity": 0.45},
    "steel": {"label": "Structural Steel", "color": "#334155", "roughness": 0.35, "metalness": 0.78},
    "wood": {"label": "Timber / Wood", "color": "#92400E", "roughness": 0.68, "metalness": 0.04},
    "tiles": {"label": "Vitrified / Ceramic Tiles", "color": "#F1F5F9", "roughness": 0.28, "metalness": 0.08},
    "paint": {"label": "Exterior Architectural Paint", "color": "#F8FAFC", "roughness": 0.60, "metalness": 0.03},
    "roofing": {"label": "Roofing Membrane / Shingle", "color": "#475569", "roughness": 0.72, "metalness": 0.15},
    "soil": {"label": "Excavated Earth / Gravel", "color": "#785A3C", "roughness": 0.95, "metalness": 0.0},
    "copper_pvc": {"label": "MEP Conduits & Pipes", "color": "#F97316", "roughness": 0.40, "metalness": 0.35},
}


def _generate_procedural_scene(config: BuildingConfigInput, base_layout: dict | None = None) -> dict:
    site = config.site
    plot_w = float(site.plot_width_ft)
    plot_l = float(site.plot_length_ft)
    plot_area_sqft = round(plot_w * plot_l, 2)

    setbacks = _compute_setbacks(plot_w, plot_l)
    max_build_w = max(12.0, round(plot_w - setbacks["left"] - setbacks["right"], 2))
    max_build_l = max(14.0, round(plot_l - setbacks["front"] - setbacks["rear"], 2))

    # Respect user building dimensions clamped safely inside plot
    build_w = round(min(max_build_w, config.building_width_ft or max_build_w), 2)
    build_l = round(min(max_build_l, config.building_length_ft or max_build_l), 2)

    # Reuse Smart House Planner layout if compatible, else generate from Planning Engine
    if base_layout and base_layout.get("floors"):
        floors_source = base_layout["floors"]
    else:
        plan_req = HousePlanGenerateRequest(
            title=config.title,
            plot_width_ft=plot_w,
            plot_length_ft=plot_l,
            num_floors=config.num_floors,
            bedrooms=config.bedrooms,
            bathrooms=config.bathrooms,
            kitchens=config.kitchens,
            living_areas=config.living_areas,
            orientation=site.orientation,
            save=False,
        )
        generated_plan = generate_house_plan(plan_req)
        floors_source = generated_plan["layout_json"]["floors"]

    # Center building footprint inside plot with user offset
    max_off_x = max(0.0, (plot_w - build_w) / 2.0 - 1.5)
    max_off_z = max(0.0, (plot_l - build_l) / 2.0 - 1.5)
    off_x = max(-max_off_x, min(max_off_x, float(site.building_offset_x_ft)))
    off_z = max(-max_off_z, min(max_off_z, float(site.building_offset_z_ft)))

    # Site geometry descriptors (centered at origin 0, 0)
    road_width = 14.0
    road_offset = {
        "south": {"x": 0.0, "z": plot_l / 2.0 + road_width / 2.0 + 1.0, "w": plot_w + 18.0, "d": road_width},
        "north": {"x": 0.0, "z": -(plot_l / 2.0 + road_width / 2.0 + 1.0), "w": plot_w + 18.0, "d": road_width},
        "east": {"x": plot_w / 2.0 + road_width / 2.0 + 1.0, "z": 0.0, "w": road_width, "d": plot_l + 18.0},
        "west": {"x": -(plot_w / 2.0 + road_width / 2.0 + 1.0), "z": 0.0, "w": road_width, "d": plot_l + 18.0},
    }[site.road_facing_direction]

    parking_w = min(plot_w * 0.45, float(site.parking_width_ft) * max(1, min(site.parking_spaces, 2)))
    parking_l = min(plot_l * 0.35, float(site.parking_length_ft))
    parking_zone = (
        {
            "x": -plot_w / 2.0 + parking_w / 2.0 + 2.0,
            "z": plot_l / 2.0 - parking_l / 2.0 - 1.5,
            "w": round(parking_w, 2),
            "d": round(parking_l, 2),
            "spaces": site.parking_spaces,
        }
        if site.parking_spaces > 0
        else None
    )

    garden_side = min(plot_w * 0.35, max(8.0, (float(site.garden_area_sqft) ** 0.5)))
    garden_zone = (
        {
            "x": plot_w / 2.0 - garden_side / 2.0 - 2.0,
            "z": -(plot_l / 2.0 - garden_side / 2.0 - 2.0),
            "w": round(garden_side, 2),
            "d": round(garden_side, 2),
            "area_sqft": float(site.garden_area_sqft),
        }
        if site.garden_area_sqft > 0
        else None
    )

    staging_zone = {
        "x": -plot_w / 2.0 + 5.5,
        "z": -(plot_l / 2.0 - 5.5),
        "w": 8.0,
        "d": 8.0,
        "label": "Material Staging & Site Access",
    }

    open_space_sqft = round(max(0.0, plot_area_sqft - (build_w * build_l)), 2)

    site_geometry = {
        "plot_width_ft": plot_w,
        "plot_length_ft": plot_l,
        "plot_area_sqft": plot_area_sqft,
        "open_space_sqft": open_space_sqft,
        "orientation": site.orientation,
        "road_facing_direction": site.road_facing_direction,
        "entrance_side": site.entrance_side,
        "boundary_wall_height_ft": float(site.boundary_wall_height_ft),
        "setbacks_ft": setbacks,
        "building_footprint": {"x": round(off_x, 2), "z": round(off_z, 2), "w": build_w, "d": build_l},
        "access_road": road_offset,
        "parking_zone": parking_zone,
        "garden_zone": garden_zone,
        "construction_staging_zone": staging_zone,
    }

    # Procedural Building Floors, Rooms, and Stage-Tagged 3D Components
    floor_h = float(config.floor_height_ft)
    plinth_h = 1.8
    slab_thick = 0.55
    wall_thick = 0.65

    floors_out: list[dict] = []
    components: list[dict] = []

    # Stage 2: Excavation pit
    components.append(
        {
            "floor_number": 0,
            "component_type": "excavation",
            "label": "Site Excavation Trench (Schematic)",
            "material_key": "soil",
            "stage_number": 2,
            "geometry_json": {
                "shape": "box",
                "x": off_x,
                "y": -0.35,
                "z": off_z,
                "w": round(build_w + 3.0, 2),
                "h": 0.6,
                "d": round(build_l + 3.0, 2),
            },
        }
    )

    # Schematic column grid (placed along building grid spacing, visual only)
    cols_x = max(2, min(5, int(round(build_w / 13.0)) + 1))
    cols_z = max(2, min(5, int(round(build_l / 13.0)) + 1))
    col_xs = [round(-build_w / 2.0 + 0.5 + i * ((build_w - 1.0) / max(1, cols_x - 1)), 2) for i in range(cols_x)]
    col_zs = [round(-build_l / 2.0 + 0.5 + j * ((build_l - 1.0) / max(1, cols_z - 1)), 2) for j in range(cols_z)]

    # Stage 3: Foundation pads under grid columns
    for cx in col_xs:
        for cz in col_zs:
            components.append(
                {
                    "floor_number": 0,
                    "component_type": "foundation",
                    "label": "Schematic Footing Pad",
                    "material_key": "concrete",
                    "stage_number": 3,
                    "geometry_json": {
                        "shape": "box",
                        "x": round(off_x + cx, 2),
                        "y": -0.45,
                        "z": round(off_z + cz, 2),
                        "w": 2.6,
                        "h": 0.9,
                        "d": 2.6,
                    },
                }
            )

    # Stage 4: Plinth & ground slab
    components.append(
        {
            "floor_number": 0,
            "component_type": "plinth",
            "label": "Plinth Base & Ground Slab",
            "material_key": "reinforced_concrete",
            "stage_number": 4,
            "geometry_json": {
                "shape": "box",
                "x": off_x,
                "y": plinth_h / 2.0,
                "z": off_z,
                "w": build_w,
                "h": plinth_h,
                "d": build_l,
            },
        }
    )

    for floor_idx in range(config.num_floors):
        src_floor = floors_source[floor_idx] if floor_idx < len(floors_source) else floors_source[-1]
        src_w = float(src_floor.get("footprint_width_ft", build_w)) or build_w
        src_l = float(src_floor.get("footprint_length_ft", build_l)) or build_l
        scale_x = build_w / src_w
        scale_z = build_l / src_l

        base_y = plinth_h + floor_idx * floor_h
        is_ground = floor_idx == 0
        frame_stage = 5 if is_ground else 7
        wall_stage = 6 if is_ground else 7

        # Floor slab (upper floors at stage 7)
        if not is_ground:
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "slab",
                    "label": f"Floor {floor_idx} Slab",
                    "material_key": "reinforced_concrete",
                    "stage_number": 7,
                    "geometry_json": {
                        "shape": "box",
                        "x": off_x,
                        "y": round(base_y - slab_thick / 2.0, 2),
                        "z": off_z,
                        "w": build_w,
                        "h": slab_thick,
                        "d": build_l,
                    },
                }
            )

        # Columns & perimeter tie-beams
        for cx in col_xs:
            for cz in col_zs:
                components.append(
                    {
                        "floor_number": floor_idx,
                        "component_type": "column",
                        "label": f"Floor {floor_idx} Schematic Column",
                        "material_key": "reinforced_concrete",
                        "stage_number": frame_stage,
                        "geometry_json": {
                            "shape": "box",
                            "x": round(off_x + cx, 2),
                            "y": round(base_y + (floor_h - slab_thick) / 2.0, 2),
                            "z": round(off_z + cz, 2),
                            "w": 0.9,
                            "h": round(floor_h - slab_thick, 2),
                            "d": 0.9,
                        },
                    }
                )

        # Exterior perimeter beams
        beam_y = round(base_y + floor_h - slab_thick * 0.7, 2)
        for bx, bz, bw, bd in [
            (off_x, off_z - build_l / 2.0 + 0.45, build_w, 0.8),
            (off_x, off_z + build_l / 2.0 - 0.45, build_w, 0.8),
            (off_x - build_w / 2.0 + 0.45, off_z, 0.8, build_l),
            (off_x + build_w / 2.0 - 0.45, off_z, 0.8, build_l),
        ]:
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "beam",
                    "label": f"Floor {floor_idx} Schematic Beam",
                    "material_key": "reinforced_concrete",
                    "stage_number": frame_stage,
                    "geometry_json": {"shape": "box", "x": round(bx, 2), "y": beam_y, "z": round(bz, 2), "w": round(bw, 2), "h": 0.9, "d": round(bd, 2)},
                }
            )

        # Exterior walls (4 sides)
        wall_h = round(floor_h - slab_thick, 2)
        wall_y = round(base_y + wall_h / 2.0, 2)
        for label_side, wx, wz, ww, wd in [
            ("North Wall", off_x, off_z - build_l / 2.0 + wall_thick / 2.0, build_w, wall_thick),
            ("South Wall", off_x, off_z + build_l / 2.0 - wall_thick / 2.0, build_w, wall_thick),
            ("West Wall", off_x - build_w / 2.0 + wall_thick / 2.0, off_z, wall_thick, build_l - 2 * wall_thick),
            ("East Wall", off_x + build_w / 2.0 - wall_thick / 2.0, off_z, wall_thick, build_l - 2 * wall_thick),
        ]:
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "exterior_wall",
                    "label": f"F{floor_idx} {label_side}",
                    "material_key": "brick",
                    "stage_number": wall_stage,
                    "geometry_json": {"shape": "box", "x": round(wx, 2), "y": wall_y, "z": round(wz, 2), "w": round(ww, 2), "h": wall_h, "d": round(wd, 2)},
                }
            )

        # Rooms + interior partitions + flooring (Stage 10)
        rooms_out: list[dict] = []
        for r_idx, room in enumerate(src_floor.get("rooms", [])):
            rw = round(float(room["width_ft"]) * scale_x, 2)
            rl = round(float(room["length_ft"]) * scale_z, 2)
            rx = round(off_x - build_w / 2.0 + float(room["x_ft"]) * scale_x + rw / 2.0, 2)
            rz = round(off_z - build_l / 2.0 + float(room["y_ft"]) * scale_z + rl / 2.0, 2)

            rooms_out.append(
                {
                    "name": room["name"],
                    "room_type": room["room_type"],
                    "width_ft": rw,
                    "length_ft": rl,
                    "height_ft": wall_h,
                    "position_x_ft": rx,
                    "position_y_ft": rz,
                    "area_sqft": round(rw * rl, 1),
                    "floor_number": floor_idx,
                }
            )

            # Interior tile floor pad (Stage 10)
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "flooring",
                    "label": f"{room['name']} Flooring",
                    "material_key": "tiles" if room["room_type"] != "bedroom" else "wood",
                    "stage_number": 10,
                    "geometry_json": {
                        "shape": "box",
                        "x": rx,
                        "y": round(base_y + 0.08, 2),
                        "z": rz,
                        "w": round(max(1.0, rw - 0.5), 2),
                        "h": 0.14,
                        "d": round(max(1.0, rl - 0.5), 2),
                    },
                }
            )

            # Room partition divider wall on right edge if not at perimeter
            if rx + rw / 2.0 < off_x + build_w / 2.0 - 1.0:
                components.append(
                    {
                        "floor_number": floor_idx,
                        "component_type": "interior_wall",
                        "label": f"F{floor_idx} Partition ({room['name']})",
                        "material_key": "brick",
                        "stage_number": wall_stage,
                        "geometry_json": {
                            "shape": "box",
                            "x": round(rx + rw / 2.0, 2),
                            "y": wall_y,
                            "z": rz,
                            "w": 0.4,
                            "h": wall_h,
                            "d": round(max(2.0, rl - 0.4), 2),
                        },
                    }
                )

            # Bottom divider wall if not at south perimeter
            if rz + rl / 2.0 < off_z + build_l / 2.0 - 1.0 and r_idx < len(src_floor.get("rooms", [])) - 1:
                components.append(
                    {
                        "floor_number": floor_idx,
                        "component_type": "interior_wall",
                        "label": f"F{floor_idx} Cross Partition",
                        "material_key": "brick",
                        "stage_number": wall_stage,
                        "geometry_json": {
                            "shape": "box",
                            "x": rx,
                            "y": wall_y,
                            "z": round(rz + rl / 2.0, 2),
                            "w": round(max(2.0, rw - 0.4), 2),
                            "h": wall_h,
                            "d": 0.4,
                        },
                    }
                )

        # Windows (Stage 11) based on density
        win_count = {"low": 2, "standard": 3, "high": 4}[config.window_density]
        for w_i in range(win_count):
            wx_pos = round(off_x - build_w / 2.0 + (w_i + 1) * (build_w / (win_count + 1)), 2)
            for side_z in [off_z + build_l / 2.0 + 0.04, off_z - build_l / 2.0 - 0.04]:
                components.append(
                    {
                        "floor_number": floor_idx,
                        "component_type": "window",
                        "label": f"F{floor_idx} Glazed Window",
                        "material_key": "glass",
                        "stage_number": 11,
                        "geometry_json": {
                            "shape": "box",
                            "x": wx_pos,
                            "y": round(base_y + wall_h * 0.55, 2),
                            "z": round(side_z, 2),
                            "w": 4.0,
                            "h": 4.2,
                            "d": 0.25,
                        },
                    }
                )

        # Main Entry Door on Ground Floor (Stage 11)
        if is_ground:
            door_pos = {
                "south": (off_x, off_z + build_l / 2.0 + 0.06, 4.0, 0.3),
                "north": (off_x, off_z - build_l / 2.0 - 0.06, 4.0, 0.3),
                "east": (off_x + build_w / 2.0 + 0.06, off_z, 0.3, 4.0),
                "west": (off_x - build_w / 2.0 - 0.06, off_z, 0.3, 4.0),
            }[config.door_side]
            components.append(
                {
                    "floor_number": 0,
                    "component_type": "door",
                    "label": "Main Entrance Door",
                    "material_key": "wood",
                    "stage_number": 11,
                    "geometry_json": {
                        "shape": "box",
                        "x": round(door_pos[0], 2),
                        "y": round(base_y + 3.6, 2),
                        "z": round(door_pos[1], 2),
                        "w": door_pos[2],
                        "h": 7.2,
                        "d": door_pos[3],
                    },
                }
            )

        # Staircase flight for multi-storey (Stage 7)
        if config.num_floors > 1 and floor_idx < config.num_floors - 1:
            stair_x = {
                "center": off_x,
                "left": off_x - build_w * 0.3,
                "right": off_x + build_w * 0.3,
                "rear": off_x,
            }[config.staircase_location]
            stair_z = off_z - build_l * 0.28 if config.staircase_location == "rear" else off_z
            steps = 8
            for s_i in range(steps):
                components.append(
                    {
                        "floor_number": floor_idx,
                        "component_type": "staircase",
                        "label": f"F{floor_idx} Stair Flight",
                        "material_key": "reinforced_concrete",
                        "stage_number": 7,
                        "geometry_json": {
                            "shape": "box",
                            "x": round(stair_x, 2),
                            "y": round(base_y + (s_i + 0.5) * (floor_h / steps), 2),
                            "z": round(stair_z - 3.5 + s_i * 0.9, 2),
                            "w": 3.5,
                            "h": round(floor_h / steps, 2),
                            "d": 0.95,
                        },
                    }
                )

        # Balcony on upper floors if enabled (Stage 7 + Stage 11 railing)
        if not is_ground and config.has_balcony:
            bal_d = float(config.balcony_depth_ft)
            bal_w = round(build_w * 0.55, 2)
            bal_z = round(off_z + build_l / 2.0 + bal_d / 2.0, 2)
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "balcony",
                    "label": f"F{floor_idx} Balcony Slab",
                    "material_key": "reinforced_concrete",
                    "stage_number": 7,
                    "geometry_json": {
                        "shape": "box",
                        "x": off_x,
                        "y": round(base_y - 0.25, 2),
                        "z": bal_z,
                        "w": bal_w,
                        "h": 0.45,
                        "d": bal_d,
                    },
                }
            )
            components.append(
                {
                    "floor_number": floor_idx,
                    "component_type": "railing",
                    "label": f"F{floor_idx} Balcony Railing",
                    "material_key": "steel",
                    "stage_number": 11,
                    "geometry_json": {
                        "shape": "box",
                        "x": off_x,
                        "y": round(base_y + 1.6, 2),
                        "z": round(bal_z + bal_d / 2.0 - 0.15, 2),
                        "w": bal_w,
                        "h": 3.0,
                        "d": 0.2,
                    },
                }
            )

        # Stage 9: Conceptual MEP plumbing riser & electrical conduit
        components.append(
            {
                "floor_number": floor_idx,
                "component_type": "mep_plumbing",
                "label": f"F{floor_idx} Plumbing Stack",
                "material_key": "copper_pvc",
                "stage_number": 9,
                "geometry_json": {
                    "shape": "box",
                    "x": round(off_x - build_w / 2.0 + 1.4, 2),
                    "y": wall_y,
                    "z": round(off_z - build_l / 2.0 + 1.4, 2),
                    "w": 0.5,
                    "h": wall_h,
                    "d": 0.5,
                },
            }
        )
        components.append(
            {
                "floor_number": floor_idx,
                "component_type": "mep_electrical",
                "label": f"F{floor_idx} Electrical Conduit Loop",
                "material_key": "steel",
                "stage_number": 9,
                "geometry_json": {
                    "shape": "box",
                    "x": round(off_x + build_w / 2.0 - 1.4, 2),
                    "y": wall_y,
                    "z": round(off_z + build_l / 2.0 - 1.4, 2),
                    "w": 0.4,
                    "h": wall_h,
                    "d": 0.4,
                },
            }
        )

        floors_out.append(
            {
                "floor_number": floor_idx,
                "label": "Ground Floor" if floor_idx == 0 else f"Floor {floor_idx}",
                "elevation_ft": round(base_y, 2),
                "floor_height_ft": floor_h,
                "slab_area_sqft": round(build_w * build_l, 2),
                "rooms": rooms_out,
            }
        )

    # Stage 8: Roof slab + optional pitched roof + parapet
    top_y = plinth_h + config.num_floors * floor_h
    components.append(
        {
            "floor_number": config.num_floors - 1,
            "component_type": "roof",
            "label": "Main Roof Slab",
            "material_key": "reinforced_concrete",
            "stage_number": 8,
            "geometry_json": {
                "shape": "box",
                "x": off_x,
                "y": round(top_y, 2),
                "z": off_z,
                "w": round(build_w + 1.6, 2),
                "h": 0.65,
                "d": round(build_l + 1.6, 2),
            },
        }
    )
    if config.roof_type in ("gable", "hip"):
        roof_h = round(min(9.0, build_w * 0.22), 2)
        components.append(
            {
                "floor_number": config.num_floors - 1,
                "component_type": "roof",
                "label": f"{config.roof_type.title()} Pitched Roof",
                "material_key": "roofing",
                "stage_number": 8,
                "geometry_json": {
                    "shape": "pitched_roof",
                    "roof_type": config.roof_type,
                    "x": off_x,
                    "y": round(top_y + 0.35, 2),
                    "z": off_z,
                    "w": round(build_w + 2.0, 2),
                    "h": roof_h,
                    "d": round(build_l + 2.0, 2),
                },
            }
        )
    else:
        for px, pz, pw, pd in [
            (off_x, off_z - build_l / 2.0, build_w + 1.2, 0.5),
            (off_x, off_z + build_l / 2.0, build_w + 1.2, 0.5),
            (off_x - build_w / 2.0, off_z, 0.5, build_l + 1.2),
            (off_x + build_w / 2.0, off_z, 0.5, build_l + 1.2),
        ]:
            components.append(
                {
                    "floor_number": config.num_floors - 1,
                    "component_type": "parapet",
                    "label": "Roof Parapet Wall",
                    "material_key": "cement_plaster",
                    "stage_number": 8,
                    "geometry_json": {
                        "shape": "box",
                        "x": round(px, 2),
                        "y": round(top_y + 1.8, 2),
                        "z": round(pz, 2),
                        "w": round(pw, 2),
                        "h": 3.0,
                        "d": round(pd, 2),
                    },
                }
            )

    # Stage 12: Entrance pergola/canopy & compound wall
    components.append(
        {
            "floor_number": 0,
            "component_type": "finishing",
            "label": "Entrance Architectural Canopy",
            "material_key": "wood" if config.exterior_style == "tropical" else "steel",
            "stage_number": 12,
            "geometry_json": {
                "shape": "box",
                "x": off_x,
                "y": round(plinth_h + 8.0, 2),
                "z": round(off_z + build_l / 2.0 + 2.2, 2),
                "w": 9.0,
                "h": 0.45,
                "d": 4.2,
            },
        }
    )

    return {
        "disclaimer": STUDIO_DISCLAIMER,
        "unit_system": config.unit_system,
        "site_geometry_json": site_geometry,
        "building_metadata": {
            "building_width_ft": build_w,
            "building_length_ft": build_l,
            "total_height_ft": round(top_y + (min(9.0, build_w * 0.22) if config.roof_type != "flat" else 3.3), 2),
            "total_built_up_sqft": round(build_w * build_l * config.num_floors, 2),
            "roof_type": config.roof_type,
            "exterior_style": config.exterior_style,
        },
        "floors": floors_out,
        "components": components,
        "simulation_stages": SIMULATION_STAGES,
        "materials": MATERIAL_LIBRARY,
    }


def generate_3d_studio_model(config: BuildingConfigInput, base_layout: dict | None = None) -> dict:
    return _generate_procedural_scene(config, base_layout=base_layout)


def _apply_patch_to_config(
    config: BuildingConfigInput,
    patch: AIDesignPatch,
) -> BuildingConfigInput:
    updated = config.model_copy(deep=True)
    updated.bedrooms = max(1, min(12, updated.bedrooms + patch.add_bedrooms))
    updated.bathrooms = max(1, min(12, updated.bathrooms + patch.add_bathrooms))
    updated.num_floors = max(1, min(5, updated.num_floors + patch.num_floors_delta))
    updated.living_width_ft = round(
        max(10.0, min(40.0, updated.living_width_ft * (patch.living_scale_pct / 100.0))), 1
    )
    updated.living_length_ft = round(
        max(10.0, min(40.0, updated.living_length_ft * (patch.living_scale_pct / 100.0))), 1
    )
    updated.bedroom_width_ft = round(
        max(8.0, min(30.0, updated.bedroom_width_ft * (patch.bedroom_scale_pct / 100.0))), 1
    )
    updated.bedroom_length_ft = round(
        max(8.0, min(30.0, updated.bedroom_length_ft * (patch.bedroom_scale_pct / 100.0))), 1
    )
    if patch.has_balcony is not None:
        updated.has_balcony = patch.has_balcony
    if patch.roof_type is not None:
        updated.roof_type = patch.roof_type
    if patch.exterior_style is not None:
        updated.exterior_style = patch.exterior_style
    if patch.window_density is not None:
        updated.window_density = patch.window_density
    if patch.staircase_location is not None:
        updated.staircase_location = patch.staircase_location
    if patch.parking_spaces is not None:
        updated.site.parking_spaces = patch.parking_spaces
    return updated


def parse_deterministic_3d_patch(
    config: BuildingConfigInput,
    instruction: str,
) -> AIDesignPatch | None:
    """Rule-based NLP parser mapping structured architectural instructions to a validated patch."""
    text = instruction.strip()
    lower = text.lower()
    changes: list[str] = []
    patch_data: dict[str, object] = {}

    # 1. Bedrooms delta or explicit target
    add_bed = re.search(r"\b(?:add|include|extra|increase)\s+(?:an(?:other)?|a|\+?(\d+))\s+(?:more\s+)?bedrooms?\b", lower)
    another_bed = re.search(r"\badd\s+another\s+bedroom\b", lower)
    rem_bed = re.search(r"\b(?:remove|reduce|delete|decrease)\s+(?:a|1|(\d+))?\s*bedrooms?\b", lower)
    set_bed = re.search(r"\b(\d+)\s*(?:bedrooms?|bhk)\b", lower)
    if another_bed:
        patch_data["add_bedrooms"] = 1
        changes.append("Added 1 bedroom")
    elif add_bed:
        delta = max(1, min(4, int(add_bed.group(1) or 1)))
        patch_data["add_bedrooms"] = delta
        changes.append(f"Added {delta} bedroom(s)")
    elif rem_bed:
        delta = max(1, min(3, int(rem_bed.group(1) or 1)))
        patch_data["add_bedrooms"] = -delta
        changes.append(f"Reduced bedrooms by {delta}")
    elif set_bed and not re.search(r"\b(?:add|remove|increase|decrease)\b", lower):
        target = max(1, min(12, int(set_bed.group(1))))
        delta = max(-3, min(4, target - config.bedrooms))
        if delta != 0:
            patch_data["add_bedrooms"] = delta
            changes.append(f"Set bedrooms to {config.bedrooms + delta}")

    # 2. Bathrooms delta or explicit target
    add_bath = re.search(r"\b(?:add|include|extra)\s+(?:an(?:other)?|a|(\d+))\s+(?:more\s+)?bath(?:room)?s?\b", lower)
    rem_bath = re.search(r"\b(?:remove|reduce|delete)\s+(?:a|1|(\d+))?\s*bath(?:room)?s?\b", lower)
    if add_bath:
        delta = max(1, min(4, int(add_bath.group(1) or 1)))
        patch_data["add_bathrooms"] = delta
        changes.append(f"Added {delta} bathroom(s)")
    elif rem_bath:
        delta = max(1, min(3, int(rem_bath.group(1) or 1)))
        patch_data["add_bathrooms"] = -delta
        changes.append(f"Reduced bathrooms by {delta}")

    # 3. Floors / storeys / G+N
    g_plus = re.search(r"\bg\s*\+\s*(\d)\b", lower)
    set_floors = re.search(r"\b(?:make\s+it|set\s+to|to)?\s*(\d)\s*(?:floors?|storeys?|stories)\b", lower)
    add_floor = re.search(r"\b(?:add|increase)\s+(?:a|another|1|(\d+))?\s*(?:more\s+)?(?:floors?|storeys?|level)\b", lower)
    rem_floor = re.search(r"\b(?:remove|reduce|decrease)\s+(?:a|1|(\d+))?\s*(?:floors?|storeys?|level)\b", lower)
    if g_plus:
        target_floors = max(1, min(5, int(g_plus.group(1)) + 1))
        delta = max(-2, min(2, target_floors - config.num_floors))
        if delta != 0:
            patch_data["num_floors_delta"] = delta
            changes.append(f"Set floors to {config.num_floors + delta}")
    elif add_floor:
        delta = max(1, min(2, int(add_floor.group(1) or 1)))
        patch_data["num_floors_delta"] = delta
        changes.append(f"Added {delta} floor(s)")
    elif rem_floor:
        delta = max(1, min(2, int(rem_floor.group(1) or 1)))
        patch_data["num_floors_delta"] = -delta
        changes.append(f"Reduced floors by {delta}")
    elif set_floors and "parking" not in lower[max(0, set_floors.start() - 10):set_floors.end() + 10]:
        target_floors = max(1, min(5, int(set_floors.group(1))))
        delta = max(-2, min(2, target_floors - config.num_floors))
        if delta != 0:
            patch_data["num_floors_delta"] = delta
            changes.append(f"Set floors to {config.num_floors + delta}")

    # 4. Roof type
    for roof in ("gable", "hip", "flat"):
        if re.search(rf"\b{roof}\b", lower) and ("roof" in lower or "change" in lower or "switch" in lower or "with" in lower):
            patch_data["roof_type"] = roof
            changes.append(f"Changed roof to {roof}")
            break

    # 5. Exterior style
    for style in ("modern", "classic", "minimal", "tropical"):
        if re.search(rf"\b{style}\b", lower):
            patch_data["exterior_style"] = style
            changes.append(f"Set exterior style to {style}")
            break

    # 6. Balcony toggle
    if re.search(r"\b(remove|no|without|hide|disable)\s+(?:the\s+)?balcon(?:y|ies)\b", lower):
        patch_data["has_balcony"] = False
        changes.append("Removed balcony")
    elif re.search(r"\b(add|include|with|enable|want)\s+(?:a\s+)?balcon(?:y|ies)\b", lower) or "balcony" in lower:
        patch_data["has_balcony"] = True
        changes.append("Included balcony")

    # 7. Window density
    if re.search(r"\b(more|high|larger|bigger|extra)\s+windows?\b|\bhigh\s+window\b", lower):
        patch_data["window_density"] = "high"
        changes.append("Set window density to high")
    elif re.search(r"\b(fewer|less|low|small|minimal)\s+windows?\b|\blow\s+window\b", lower):
        patch_data["window_density"] = "low"
        changes.append("Set window density to low")
    elif re.search(r"\bstandard\s+windows?\b", lower):
        patch_data["window_density"] = "standard"
        changes.append("Set window density to standard")

    # 8. Staircase location
    if "stair" in lower:
        for loc in ("center", "left", "right", "rear"):
            if re.search(rf"\b{loc}\b", lower):
                patch_data["staircase_location"] = loc
                changes.append(f"Moved staircase to {loc}")
                break

    # 9. Parking spaces
    no_park = re.search(r"\b(no|remove|zero)\s+parking\b", lower)
    set_park = re.search(r"\b(\d+)\s+parking(?:\s+spaces?|\s+slots?|\s+cars?)?\b|\bparking\s+(?:for\s+)?(\d+)\b", lower)
    add_park = re.search(r"\badd\s+(?:a|1|(\d+))?\s*parking\b", lower)
    if no_park:
        patch_data["parking_spaces"] = 0
        changes.append("Set parking spaces to 0")
    elif set_park:
        val = int(set_park.group(1) or set_park.group(2))
        patch_data["parking_spaces"] = max(0, min(6, val))
        changes.append(f"Set parking spaces to {patch_data['parking_spaces']}")
    elif add_park:
        delta = int(add_park.group(1) or 1)
        patch_data["parking_spaces"] = max(0, min(6, config.site.parking_spaces + delta))
        changes.append(f"Updated parking spaces to {patch_data['parking_spaces']}")

    # 10. Room sizing
    if re.search(r"\bliving\b", lower):
        pct_match = re.search(r"by\s+(\d{1,2})\s*%", lower)
        pct_delta = float(pct_match.group(1)) if pct_match else 15.0
        if re.search(r"\b(increase|enlarge|expand|bigger|larger|wider)\b", lower):
            patch_data["living_scale_pct"] = min(150.0, 100.0 + pct_delta)
            changes.append(f"Enlarged living room ({patch_data['living_scale_pct']:.0f}%)")
        elif re.search(r"\b(decrease|reduce|smaller|compact|shrink)\b", lower):
            patch_data["living_scale_pct"] = max(75.0, 100.0 - pct_delta)
            changes.append(f"Reduced living room ({patch_data['living_scale_pct']:.0f}%)")

    if re.search(r"\bbedrooms?\b", lower) and re.search(r"\b(bigger|larger|enlarge|wider|smaller|compact)\b", lower):
        pct_match = re.search(r"by\s+(\d{1,2})\s*%", lower)
        pct_delta = float(pct_match.group(1)) if pct_match else 15.0
        if re.search(r"\b(bigger|larger|enlarge|wider)\b", lower):
            patch_data["bedroom_scale_pct"] = min(140.0, 100.0 + pct_delta)
            changes.append(f"Enlarged bedroom size ({patch_data['bedroom_scale_pct']:.0f}%)")
        else:
            patch_data["bedroom_scale_pct"] = max(80.0, 100.0 - pct_delta)
            changes.append(f"Reduced bedroom size ({patch_data['bedroom_scale_pct']:.0f}%)")

    if not changes:
        return None

    patch_data["summary"] = "; ".join(changes)[:255]
    patch_data["source_mode"] = "deterministic_rule"
    return AIDesignPatch.model_validate(patch_data)


async def apply_ai_design_modification(
    config: BuildingConfigInput,
    instruction: str,
) -> tuple[BuildingConfigInput, AIDesignPatch]:
    """Translate design instructions into a validated Pydantic config patch strictly without LLMs."""
    rule_patch = parse_deterministic_3d_patch(config, instruction)
    if rule_patch is not None:
        return _apply_patch_to_config(config, rule_patch), rule_patch

    raise AppException(
        status_code=422,
        detail=(
            "Could not match that instruction to supported rule-based 3D modifications "
            "(bedrooms, bathrooms, floors/G+N, flat/gable/hip roof, exterior style, balcony, "
            "window density, staircase location, parking spaces, or living/bedroom scaling). "
            "Please rephrase using explicit structural or layout parameters."
        ),
        code="unrecognized_3d_instruction",
    )
