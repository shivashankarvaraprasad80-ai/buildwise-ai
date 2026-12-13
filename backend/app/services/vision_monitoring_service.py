"""Knowledge-Guided Classical Computer Vision Inspector for Construction Site Photographs.

Uses deterministic Pillow + NumPy image processing (sharpness/blur, luminance, contrast,
Sobel-style edge density, HSV/RGB surface color ratios, and pixel-difference change maps)
combined with BuildWise AI's PostgreSQL Construction Knowledge Base.

Zero external or self-hosted LLMs are used. Automated pixel/texture telemetry never certifies
structural strength, hidden reinforcement, or stage completion without licensed engineer review.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models.monitoring import ConstructionStage, UploadedPhotograph
from app.models.project import Project
from app.services.knowledge_service import search_construction_knowledge
from app.services.storage_service import read_photo_bytes

CV_MODEL_NAME = "buildwise-cv-kb-v1"

STANDARD_UNCERTAINTY_NOTE = (
    "Automated computer-vision telemetry measures surface pixel color, brightness, sharpness, and "
    "edge texture only. It cannot verify hidden steel reinforcement, concrete compressive strength, "
    "foundation bearing capacity, or structural safety without physical site engineer inspection."
)


def _load_rgb_image(photo: UploadedPhotograph) -> tuple[Image.Image, tuple[int, int]]:
    raw_bytes = read_photo_bytes(photo.storage_path)
    if raw_bytes is None:
        raise AppException(
            status_code=404,
            detail="Stored site photograph file was not found in storage.",
            code="file_missing",
        )
    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            oriented = ImageOps.exif_transpose(img)
            orig_size = oriented.size
            rgb = oriented.convert("RGB")
            return rgb, orig_size
    except Exception as exc:
        raise AppException(
            status_code=400,
            detail="Unable to decode uploaded photograph for computer-vision inspection.",
            code="invalid_image_data",
        ) from exc


def _extract_cv_features(rgb: Image.Image, orig_size: tuple[int, int]) -> dict[str, Any]:
    """Compute objective luminance, blur/sharpness, edge density, and surface-color ratios."""
    resized = rgb.copy()
    resized.thumbnail((320, 320))
    arr = np.asarray(resized, dtype=np.float32)

    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]
    gray = 0.299 * r + 0.587 * g + 0.114 * b

    mean_luma = float(np.mean(gray))
    luma_std = float(np.std(gray))
    dark_ratio = float(np.mean(gray < 35.0))
    bright_ratio = float(np.mean(gray > 240.0))

    # Laplacian & Sobel-style directional gradient energy
    if gray.shape[0] >= 4 and gray.shape[1] >= 4:
        gx = np.abs(np.diff(gray, axis=1))
        gy = np.abs(np.diff(gray, axis=0))
        edge_density = float(np.mean(gx > 18.0) * 0.5 + np.mean(gy > 18.0) * 0.5)
        horiz_ratio = float(np.mean(gx))
        vert_ratio = float(np.mean(gy))
        laplacian = (
            gray[:-2, 1:-1]
            + gray[2:, 1:-1]
            + gray[1:-1, :-2]
            + gray[1:-1, 2:]
            - 4.0 * gray[1:-1, 1:-1]
        )
        sharpness_var = float(np.var(laplacian))
    else:
        edge_density = 0.0
        horiz_ratio = 0.0
        vert_ratio = 0.0
        sharpness_var = 0.0

    # Color/material heuristic surface ratios (deterministic pixel classification)
    c_max = np.maximum(np.maximum(r, g), b)
    c_min = np.minimum(np.minimum(r, g), b)
    chroma = c_max - c_min

    neutral_grey = float(np.mean((chroma < 28.0) & (gray >= 65.0) & (gray <= 215.0)))
    brick_terracotta = float(np.mean((r > g + 16.0) & (g >= b - 5.0) & (chroma >= 24.0) & (gray >= 55.0)))
    earth_brown = float(np.mean((r > b + 12.0) & (gray < 140.0) & (chroma >= 15.0)))
    vegetation_green = float(np.mean((g > r + 10.0) & (g > b + 10.0)))

    top_third_h = max(1, arr.shape[0] // 3)
    sky_blue_top = float(
        np.mean((b[:top_third_h, :] >= r[:top_third_h, :] + 10.0) & (gray[:top_third_h, :] > 130.0))
    )

    is_tiny = orig_size[0] < 64 or orig_size[1] < 64
    is_uniform = luma_std < 8.0 and edge_density < 0.015
    is_too_dark = dark_ratio > 0.80 or mean_luma < 28.0
    is_overexposed = bright_ratio > 0.85 or mean_luma > 242.0
    is_blurry = sharpness_var < 18.0 and luma_std < 18.0

    unclear_reasons: list[str] = []
    if is_tiny:
        unclear_reasons.append(f"Image resolution ({orig_size[0]}x{orig_size[1]} px) is too small")
    if is_too_dark:
        unclear_reasons.append(f"Underexposed/dark frame (mean brightness {mean_luma:.0f}/255)")
    if is_overexposed:
        unclear_reasons.append(f"Overexposed/washed-out frame (mean brightness {mean_luma:.0f}/255)")
    if is_uniform:
        unclear_reasons.append("Near-uniform frame with negligible structural edge variation")
    elif is_blurry:
        unclear_reasons.append(f"Low edge sharpness (Laplacian variance {sharpness_var:.1f})")

    return {
        "orig_size": orig_size,
        "mean_luma": round(mean_luma, 1),
        "luma_std": round(luma_std, 1),
        "dark_ratio": round(dark_ratio, 3),
        "bright_ratio": round(bright_ratio, 3),
        "edge_density": round(edge_density, 3),
        "horiz_grad": round(horiz_ratio, 2),
        "vert_grad": round(vert_ratio, 2),
        "sharpness_var": round(sharpness_var, 1),
        "neutral_grey_ratio": round(neutral_grey, 3),
        "brick_terracotta_ratio": round(brick_terracotta, 3),
        "earth_brown_ratio": round(earth_brown, 3),
        "vegetation_green_ratio": round(vegetation_green, 3),
        "sky_blue_top_ratio": round(sky_blue_top, 3),
        "is_unclear": bool(unclear_reasons),
        "unclear_reasons": unclear_reasons,
    }


def _match_stage_by_keywords(text: str, stages: list[ConstructionStage]) -> ConstructionStage | None:
    lower = text.lower()
    if not lower.strip():
        return None
    keyword_map = [
        (["excavat", "clearing", "trench", "soil", "site prep", "grading"], ["excavat", "site prep"]),
        (["footing", "foundation", "plinth", "pcc", "rebar footing"], ["foundation", "plinth"]),
        (["column", "beam", "slab", "shuttering", "formwork", "rcc", "superstructure"], ["superstructure", "column", "slab"]),
        (["brick", "masonry", "aac", "block", "wall"], ["brickwork", "masonry"]),
        (["plumb", "pipe", "cpvc", "electrical", "wiring", "conduit", "mep"], ["mep", "plumbing", "electrical"]),
        (["plaster", "tile", "floor", "waterproof", "screed", "putty"], ["plastering", "flooring"]),
        (["paint", "door", "window", "fixture", "handover", "snag"], ["painting", "handover", "fixture"]),
    ]
    for triggers, stage_terms in keyword_map:
        if any(t in lower for t in triggers):
            for st in stages:
                st_l = st.name.lower()
                if any(term in st_l for term in stage_terms):
                    return st
    return None


def _suggest_stage_from_cv(
    *,
    features: dict[str, Any],
    photo: UploadedPhotograph,
    stages: list[ConstructionStage],
) -> tuple[ConstructionStage | None, str]:
    """Combine uploader tag, caption/location hints, and CV color/edge features conservatively."""
    selected = next((s for s in stages if s.id == photo.stage_id), None)
    if selected is not None:
        return selected, "medium"

    text_hint = f"{photo.caption} {photo.location_note} {photo.original_filename}"
    kw_match = _match_stage_by_keywords(text_hint, stages)
    if kw_match is not None:
        return kw_match, "medium"

    if not stages:
        return None, "low"

    # Pure visual heuristic fallback (explicitly low confidence requiring engineer confirmation)
    if features["earth_brown_ratio"] > 0.25 or features["vegetation_green_ratio"] > 0.22:
        for st in stages:
            if "excavat" in st.name.lower() or "site" in st.name.lower():
                return st, "low"
    if features["brick_terracotta_ratio"] > 0.18 and features["edge_density"] >= 0.08:
        for st in stages:
            if "brick" in st.name.lower() or "masonry" in st.name.lower():
                return st, "low"
    if features["neutral_grey_ratio"] > 0.45 and features["edge_density"] < 0.08:
        for st in stages:
            if "plaster" in st.name.lower() or "paint" in st.name.lower():
                return st, "low"
    if features["neutral_grey_ratio"] > 0.35 and features["edge_density"] >= 0.08:
        for st in stages:
            if "superstructure" in st.name.lower() or "foundation" in st.name.lower():
                return st, "low"

    return None, "low"


def _fetch_stage_knowledge(
    db: Session,
    *,
    stage_name: str,
    hint_text: str,
    project: Project,
    user_id,
) -> dict[str, Any] | None:
    query = f"{stage_name} {hint_text}".strip() or "site photograph monitoring engineer inspection"
    res = search_construction_knowledge(
        db,
        query=query,
        stage_name=stage_name or None,
        limit=2,
        user_id=user_id,
        project_id=project.id,
        record_log=False,
    )
    results = res.get("results") or []
    return results[0] if results else None


def analyze_photograph_cv(
    db: Session,
    *,
    project: Project,
    photo: UploadedPhotograph,
    stages: list[ConstructionStage],
) -> dict[str, Any]:
    """Analyse a construction site photograph via Pillow/NumPy CV + PostgreSQL Knowledge Base."""
    rgb, orig_size = _load_rgb_image(photo)
    features = _extract_cv_features(rgb, orig_size)

    if features["is_unclear"]:
        kb_entry = _fetch_stage_knowledge(
            db,
            stage_name="",
            hint_text="site photograph monitoring verification",
            project=project,
            user_id=photo.user_id,
        )
        kb_actions = list((kb_entry or {}).get("checklist_items_json") or [])[:3]
        return {
            "suggested_stage_id": None,
            "suggested_stage_name": "",
            "model_name": CV_MODEL_NAME,
            "confidence_level": "unclear",
            "is_image_unclear": True,
            "uncertainty_note": (
                "Automated CV quality check flagged this photograph as unclear "
                f"({'; '.join(features['unclear_reasons'])}). {STANDARD_UNCERTAINTY_NOTE}"
            ),
            "detected_activities_json": [
                "Unable to identify construction activity reliably due to low image clarity"
            ],
            "materials_equipment_json": [],
            "visual_observations_json": [
                f"Resolution: {orig_size[0]}x{orig_size[1]} px | Mean brightness: {features['mean_luma']}/255",
                f"Edge sharpness variance: {features['sharpness_var']} | Contrast std-dev: {features['luma_std']}",
                *[f"Clarity flag: {r}" for r in features["unclear_reasons"]],
            ],
            "concerns_json": [
                "Re-capture photograph in clear daylight with unobstructed framing before inspection review",
            ],
            "suggested_next_actions_json": kb_actions
            or ["Capture a sharper well-lit photograph covering the active work zone"],
            "progress_summary": (
                "Automated CV check could not confidently identify construction activity because the uploaded "
                f"image is unclear ({'; '.join(features['unclear_reasons'])}). Human review required."
            ),
        }

    candidate_stage, confidence = _suggest_stage_from_cv(features=features, photo=photo, stages=stages)
    stage_name = candidate_stage.name if candidate_stage else ""
    kb_entry = _fetch_stage_knowledge(
        db,
        stage_name=stage_name,
        hint_text=f"{photo.caption} {photo.location_note}".strip(),
        project=project,
        user_id=photo.user_id,
    )

    observations = [
        f"Image metrics: {orig_size[0]}x{orig_size[1]} px, brightness {features['mean_luma']}/255, sharpness variance {features['sharpness_var']}",
        (
            "Surface color profile: "
            f"~{features['neutral_grey_ratio']*100:.0f}% neutral concrete/plaster tones, "
            f"~{features['brick_terracotta_ratio']*100:.0f}% brick/terracotta tones, "
            f"~{features['earth_brown_ratio']*100:.0f}% earth/timber tones"
        ),
        (
            f"Edge density: {features['edge_density']*100:.1f}% "
            f"({'high rectilinear structural texture' if features['edge_density'] >= 0.14 else 'moderate texture' if features['edge_density'] >= 0.06 else 'smooth surface finish'})"
        ),
    ]
    if features["sky_blue_top_ratio"] > 0.18:
        observations.append(
            f"Open sky/exterior lighting visible across ~{features['sky_blue_top_ratio']*100:.0f}% of upper frame"
        )

    materials_detected: list[str] = []
    if features["neutral_grey_ratio"] >= 0.28:
        materials_detected.append("Neutral grey surfaces consistent with concrete, RCC, or cement plaster (unverified grade)")
    if features["brick_terracotta_ratio"] >= 0.12:
        materials_detected.append("Warm red-orange tones consistent with clay brick or terracotta masonry")
    if features["earth_brown_ratio"] >= 0.15:
        materials_detected.append("Earth/timber tones consistent with excavated soil, backfill, or wooden shuttering")
    if features["vegetation_green_ratio"] >= 0.15:
        materials_detected.append("Site vegetation/landscaping visible in frame")
    if not materials_detected:
        materials_detected.append("Mixed residential surface materials (confirm visually on site)")

    activities: list[str] = []
    if photo.caption.strip():
        activities.append(f"Uploader logged context: {photo.caption.strip()[:160]}")
    if stage_name:
        activities.append(f"Candidate construction stage matched: {stage_name} ({confidence} CV confidence)")
    else:
        activities.append("General construction work zone captured (assign specific stage during engineer review)")

    concerns: list[str] = []
    if features["dark_ratio"] > 0.35:
        concerns.append("Significant shadowed/dark area (>35% of pixels) may obscure fine construction details")
    if features["bright_ratio"] > 0.35:
        concerns.append("Bright glare highlights (>35% of pixels) may wash out surface textures")
    if candidate_stage is None:
        concerns.append("Could not map frame unambiguously to a project stage; manual stage tagging recommended")

    next_actions: list[str] = []
    if kb_entry:
        for item in (kb_entry.get("checklist_items_json") or [])[:4]:
            next_actions.append(item)
        observations.append(f"Knowledge Base reference linked: {kb_entry['topic']} ({kb_entry['verification_status']})")
    else:
        next_actions.append("Conduct on-site engineer visual and measurement check before updating stage progress")

    kb_note = f" Linked Knowledge Base checklist: {kb_entry['topic']}." if kb_entry else ""
    summary = (
        f"Automated CV scan recorded {orig_size[0]}x{orig_size[1]} px imagery "
        f"({features['neutral_grey_ratio']*100:.0f}% concrete/plaster tones, "
        f"{features['brick_terracotta_ratio']*100:.0f}% brick/terracotta tones). "
        f"{f'Candidate stage: {stage_name} ({confidence} confidence).' if stage_name else 'Stage unconfirmed visually.'}"
        f"{kb_note} Official stage completion requires qualified engineer review."
    )

    return {
        "suggested_stage_id": candidate_stage.id if candidate_stage else None,
        "suggested_stage_name": stage_name[:120],
        "model_name": CV_MODEL_NAME,
        "confidence_level": confidence,
        "is_image_unclear": False,
        "uncertainty_note": STANDARD_UNCERTAINTY_NOTE,
        "detected_activities_json": activities,
        "materials_equipment_json": materials_detected,
        "visual_observations_json": observations,
        "concerns_json": concerns,
        "suggested_next_actions_json": next_actions,
        "progress_summary": summary,
    }


def compare_photographs_cv(
    db: Session,
    *,
    project: Project,
    earlier_photo: UploadedPhotograph,
    recent_photo: UploadedPhotograph,
    stages: list[ConstructionStage],
) -> dict[str, Any]:
    """Compare two construction photographs via aligned pixel/gradient/color deltas + Knowledge Base."""
    rgb_early, size_early = _load_rgb_image(earlier_photo)
    rgb_recent, size_recent = _load_rgb_image(recent_photo)

    feat_early = _extract_cv_features(rgb_early, size_early)
    feat_recent = _extract_cv_features(rgb_recent, size_recent)

    norm_size = (256, 256)
    a1 = np.asarray(rgb_early.resize(norm_size, Image.Resampling.BILINEAR), dtype=np.float32)
    a2 = np.asarray(rgb_recent.resize(norm_size, Image.Resampling.BILINEAR), dtype=np.float32)

    g1 = 0.299 * a1[:, :, 0] + 0.587 * a1[:, :, 1] + 0.114 * a1[:, :, 2]
    g2 = 0.299 * a2[:, :, 0] + 0.587 * a2[:, :, 1] + 0.114 * a2[:, :, 2]

    # Shift-center luminance to reduce pure exposure shifts before diffing
    g1_zero = g1 - np.mean(g1)
    g2_zero = g2 - np.mean(g2)
    diff_gray = np.abs(g2_zero - g1_zero)
    changed_mask = diff_gray > 28.0
    changed_pct = float(np.mean(changed_mask) * 100.0)
    mean_rgb_diff = float(np.mean(np.abs(a2 - a1)))

    # Vertical third hotspots
    h = norm_size[1] // 3
    top_chg = float(np.mean(changed_mask[:h, :]) * 100.0)
    mid_chg = float(np.mean(changed_mask[h : 2 * h, :]) * 100.0)
    bot_chg = float(np.mean(changed_mask[2 * h :, :]) * 100.0)

    edge_delta_pp = (feat_recent["edge_density"] - feat_early["edge_density"]) * 100.0
    grey_delta_pp = (feat_recent["neutral_grey_ratio"] - feat_early["neutral_grey_ratio"]) * 100.0
    brick_delta_pp = (feat_recent["brick_terracotta_ratio"] - feat_early["brick_terracotta_ratio"]) * 100.0
    bright_delta = feat_recent["mean_luma"] - feat_early["mean_luma"]

    visible_changes: list[str] = [
        f"Normalized pixel/texture change detected across {changed_pct:.1f}% of the aligned frame (mean RGB shift {mean_rgb_diff:.1f}/255)",
        f"Regional change breakdown — Upper third: {top_chg:.1f}%, Middle third: {mid_chg:.1f}%, Lower third: {bot_chg:.1f}%",
    ]
    if abs(edge_delta_pp) >= 2.0:
        direction = "increased" if edge_delta_pp > 0 else "decreased"
        visible_changes.append(
            f"Structural edge density {direction} by {abs(edge_delta_pp):.1f} percentage points between captures"
        )
    if abs(grey_delta_pp) >= 5.0:
        visible_changes.append(
            f"Neutral concrete/plaster surface tone share shifted by {grey_delta_pp:+.1f} percentage points"
        )
    if abs(brick_delta_pp) >= 5.0:
        visible_changes.append(
            f"Brick/terracotta surface tone share shifted by {brick_delta_pp:+.1f} percentage points"
        )

    unchanged_or_unclear = [
        f"Approximately {max(0.0, 100.0 - changed_pct):.1f}% of normalized grid regions showed minor or indistinguishable luminance differences",
    ]
    assumptions_limitations = [
        "Pixel comparison cannot separate true physical construction progress from camera angle, zoom, or shadow changes without fixed-tripod markers.",
        "Numeric completion percentages and structural work quality cannot be derived from two-dimensional image differences.",
    ]
    if abs(bright_delta) >= 25.0:
        assumptions_limitations.append(
            f"Ambient lighting shifted notably ({bright_delta:+.0f}/255 brightness difference) between captures."
        )

    potential_concerns: list[str] = []
    if feat_early["is_unclear"] or feat_recent["is_unclear"]:
        confidence = "unclear"
        potential_concerns.append("One or both photographs failed the clarity gate, limiting comparison reliability")
    elif changed_pct < 6.0:
        confidence = "low"
        potential_concerns.append("Very small visual difference detected (<6% of pixels); verify whether photos show the same zone")
    else:
        confidence = "medium"

    stage_lookup = {s.id: s.name for s in stages}
    target_stage_name = stage_lookup.get(recent_photo.stage_id) or stage_lookup.get(earlier_photo.stage_id) or ""
    kb_entry = _fetch_stage_knowledge(
        db,
        stage_name=target_stage_name,
        hint_text=f"{recent_photo.caption} {earlier_photo.caption}",
        project=project,
        user_id=recent_photo.user_id,
    )
    recommended_actions = list((kb_entry or {}).get("checklist_items_json") or [])[:3] or [
        "Verify physical work progress on site against stage checklist and drawings",
        "Capture follow-up photographs from the same reference angle and lighting",
    ]

    summary = (
        f"Automated CV comparison measured {changed_pct:.1f}% normalized visual change between "
        f"'{earlier_photo.original_filename}' and '{recent_photo.original_filename}' "
        f"(upper {top_chg:.0f}%, mid {mid_chg:.0f}%, lower {bot_chg:.0f}%). "
        "Note: lighting or camera-angle differences can contribute to pixel deltas; site engineer verification is required."
    )

    return {
        "model_name": CV_MODEL_NAME,
        "confidence_level": confidence,
        "visible_changes_json": visible_changes,
        "unchanged_or_unclear_json": unchanged_or_unclear,
        "assumptions_limitations_json": assumptions_limitations,
        "potential_concerns_json": potential_concerns,
        "recommended_actions_json": recommended_actions,
        "comparison_summary": summary,
    }
