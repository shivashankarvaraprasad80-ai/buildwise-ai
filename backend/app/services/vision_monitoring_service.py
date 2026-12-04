import base64
import json
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.models.monitoring import ConstructionStage, UploadedPhotograph
from app.models.project import Project
from app.services.storage_service import read_photo_bytes

VISION_ANALYSIS_SYSTEM_PROMPT = """You are BuildWise AI Vision Inspector, an assistant for construction site visual observation.
CRITICAL ENGINEERING SAFETY & ACCURACY RULES:
1. Report ONLY what is directly visible in the photograph.
2. NEVER invent measurements, dimensions, completion percentages, concrete strength grades, hidden rebar specifications, foundation load-bearing capacity, or structural safety certifications.
3. NEVER claim that AI certifies construction quality, structural integrity, or building code compliance. All observations are preliminary visual suggestions requiring licensed engineer verification.
4. If the photograph is blurry, dark, obstructed, too close/distant, not a construction site, or ambiguous, set "is_image_unclear": true, "confidence_level": "unclear", "suggested_stage_name": "", and clearly state that the AI cannot confidently identify the activity.
5. Only pick "suggested_stage_name" from the provided list of project stages when visual evidence supports it.

Return strict JSON matching this schema:
{
  "detected_activities": ["string"],
  "suggested_stage_name": "string or empty string if unclear",
  "materials_equipment": ["string"],
  "visual_observations": ["string"],
  "concerns": ["string"],
  "suggested_next_actions": ["string"],
  "progress_summary": "concise 2-3 sentence visual summary noting uncertainty and that engineer inspection is required",
  "confidence_level": "high | medium | low | unclear",
  "is_image_unclear": false,
  "uncertainty_note": "explicit note about what cannot be seen or verified from a photograph"
}"""

VISION_COMPARE_SYSTEM_PROMPT = """You are BuildWise AI Construction Progress Comparator.
Compare two construction site photographs (an Earlier photograph and a Recent photograph) from the same project.
CRITICAL RULES:
1. Distinguish clearly between directly visible differences ("visible_changes") and uncertainties, lighting/angle differences, or non-observable hidden work ("assumptions_limitations").
2. NEVER claim a specific numeric completion percentage or structural quality certification solely from photographs.
3. If either photograph is unclear or from an unrelated angle so reliable comparison is not possible, state that transparently in "comparison_summary" and "assumptions_limitations" with "confidence_level": "low" or "unclear".

Return strict JSON matching this schema:
{
  "visible_changes": ["string"],
  "unchanged_or_unclear": ["string"],
  "assumptions_limitations": ["string"],
  "potential_concerns": ["string"],
  "recommended_actions": ["string"],
  "comparison_summary": "concise comparison summary clearly separating visible progression from assumptions",
  "confidence_level": "high | medium | low | unclear"
}"""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from Gemini Vision")
    return parsed


def _clean_str_list(val: Any, limit: int = 8) -> list[str]:
    if not isinstance(val, list):
        return []
    items: list[str] = []
    for item in val:
        text = str(item).strip()
        if text:
            items.append(text[:300])
        if len(items) >= limit:
            break
    return items


def _match_stage(suggested_name: str, stages: list[ConstructionStage]) -> ConstructionStage | None:
    target = suggested_name.strip().lower()
    if not target:
        return None
    for st in stages:
        if st.name.strip().lower() == target:
            return st
    for st in stages:
        st_lower = st.name.strip().lower()
        if target in st_lower or st_lower in target:
            return st
    return None


def _load_photo_inline_part(photo: UploadedPhotograph) -> dict[str, Any]:
    raw_bytes = read_photo_bytes(photo.storage_path)
    if raw_bytes is None:
        raise AppException(
            status_code=404,
            detail="Stored site photograph file was not found in storage.",
            code="file_missing",
        )
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return {"inline_data": {"mime_type": photo.mime_type, "data": encoded}}


async def _call_gemini_vision_json(
    *,
    system_prompt: str,
    parts: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    settings = get_settings()
    api_key = settings.effective_llm_api_key
    if not api_key:
        raise AppException(
            status_code=503,
            detail=(
                "Gemini Vision AI is not configured. Set LLM_API_KEY (or GEMINI_API_KEY) "
                "in backend/.env and restart the FastAPI server."
            ),
            code="vision_not_configured",
        )

    clean_model = settings.LLM_MODEL.strip().removeprefix("models/") or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{clean_model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 1400,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.RequestError as exc:
        raise AppException(
            status_code=502,
            detail=f"Unable to reach Gemini Vision API ({type(exc).__name__}). Check network access.",
            code="vision_network_error",
        ) from exc

    if resp.status_code == 429:
        raise AppException(
            status_code=429,
            detail="Gemini API quota or rate limit exceeded. Please wait briefly and try again.",
            code="vision_quota_exceeded",
        )
    if resp.status_code in (401, 403):
        raise AppException(
            status_code=502,
            detail="Gemini API authentication failed. Verify LLM_API_KEY in backend/.env.",
            code="vision_auth_error",
        )
    if resp.status_code >= 400:
        upstream_msg = ""
        try:
            upstream_msg = resp.json().get("error", {}).get("message", "")
        except ValueError:
            upstream_msg = ""
        suffix = f" ({upstream_msg})" if upstream_msg else ""
        raise AppException(
            status_code=502,
            detail=f"Gemini Vision API error ({resp.status_code}){suffix}.",
            code="vision_upstream_error",
        )

    data = resp.json()
    try:
        candidates = data["candidates"][0]["content"]["parts"]
        raw_text = "".join(p.get("text", "") for p in candidates if isinstance(p, dict)).strip()
        parsed = _extract_json_object(raw_text)
        return parsed, clean_model
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AppException(
            status_code=502,
            detail="Gemini Vision returned an unreadable analysis payload. Please try again.",
            code="vision_invalid_response",
        ) from exc


async def analyze_photograph_with_gemini(
    *,
    project: Project,
    photo: UploadedPhotograph,
    stages: list[ConstructionStage],
) -> dict[str, Any]:
    stage_names = [s.name for s in stages]
    selected_stage = next((s.name for s in stages if s.id == photo.stage_id), None)

    context_prompt = (
        f"Project: {project.name} ({project.location or 'location unspecified'})\n"
        f"Available Project Stages: {', '.join(stage_names) if stage_names else 'None listed'}\n"
        f"Uploader-selected Stage: {selected_stage or 'Not specified'}\n"
        f"Inspection Date: {photo.taken_at.isoformat() if photo.taken_at else 'Not specified'}\n"
        f"Location / Zone Note: {photo.location_note or 'Not specified'}\n"
        f"Uploader Description: {photo.caption or 'None'}\n"
        "Analyze the attached construction photograph strictly according to the JSON schema."
    )

    parsed, model_name = await _call_gemini_vision_json(
        system_prompt=VISION_ANALYSIS_SYSTEM_PROMPT,
        parts=[{"text": context_prompt}, _load_photo_inline_part(photo)],
    )

    confidence = str(parsed.get("confidence_level", "low")).lower().strip()
    if confidence not in ("high", "medium", "low", "unclear"):
        confidence = "low"

    is_unclear = bool(parsed.get("is_image_unclear", False)) or confidence == "unclear"
    raw_stage_name = "" if is_unclear else str(parsed.get("suggested_stage_name", "")).strip()
    matched_stage = None if is_unclear else _match_stage(raw_stage_name, stages)

    uncertainty_note = str(parsed.get("uncertainty_note", "")).strip()
    if not uncertainty_note:
        uncertainty_note = (
            "Visual analysis covers surface appearance only and cannot verify hidden reinforcement, "
            "concrete strength, or structural safety without on-site engineer inspection."
        )

    summary = str(parsed.get("progress_summary", "")).strip()
    if is_unclear and not summary:
        summary = "AI cannot confidently identify construction activity because the uploaded image is unclear."
    elif not summary:
        summary = "Visual observations recorded for engineer review."

    return {
        "suggested_stage_id": matched_stage.id if matched_stage else None,
        "suggested_stage_name": matched_stage.name if matched_stage else raw_stage_name[:120],
        "model_name": model_name[:80],
        "confidence_level": "unclear" if is_unclear else confidence,
        "is_image_unclear": is_unclear,
        "uncertainty_note": uncertainty_note,
        "detected_activities_json": _clean_str_list(parsed.get("detected_activities")),
        "materials_equipment_json": _clean_str_list(parsed.get("materials_equipment")),
        "visual_observations_json": _clean_str_list(parsed.get("visual_observations")),
        "concerns_json": _clean_str_list(parsed.get("concerns")),
        "suggested_next_actions_json": _clean_str_list(parsed.get("suggested_next_actions")),
        "progress_summary": summary,
    }


async def compare_photographs_with_gemini(
    *,
    project: Project,
    earlier_photo: UploadedPhotograph,
    recent_photo: UploadedPhotograph,
    stages: list[ConstructionStage],
) -> dict[str, Any]:
    stage_lookup = {s.id: s.name for s in stages}
    context_prompt = (
        f"Project: {project.name} ({project.location or 'location unspecified'})\n\n"
        "PHOTOGRAPH 1 (EARLIER):\n"
        f"- Filename: {earlier_photo.original_filename}\n"
        f"- Inspection Date: {earlier_photo.taken_at or earlier_photo.created_at.date()}\n"
        f"- Stage Tag: {stage_lookup.get(earlier_photo.stage_id, 'General')}\n"
        f"- Location Note: {earlier_photo.location_note or 'Not specified'}\n"
        f"- Description: {earlier_photo.caption or 'None'}\n\n"
        "PHOTOGRAPH 2 (RECENT):\n"
        f"- Filename: {recent_photo.original_filename}\n"
        f"- Inspection Date: {recent_photo.taken_at or recent_photo.created_at.date()}\n"
        f"- Stage Tag: {stage_lookup.get(recent_photo.stage_id, 'General')}\n"
        f"- Location Note: {recent_photo.location_note or 'Not specified'}\n"
        f"- Description: {recent_photo.caption or 'None'}\n\n"
        "Compare Photograph 1 (earlier) against Photograph 2 (recent) strictly following the JSON schema."
    )

    parsed, model_name = await _call_gemini_vision_json(
        system_prompt=VISION_COMPARE_SYSTEM_PROMPT,
        parts=[
            {"text": context_prompt},
            {"text": "Photograph 1 (Earlier):"},
            _load_photo_inline_part(earlier_photo),
            {"text": "Photograph 2 (Recent):"},
            _load_photo_inline_part(recent_photo),
        ],
    )

    confidence = str(parsed.get("confidence_level", "medium")).lower().strip()
    if confidence not in ("high", "medium", "low", "unclear"):
        confidence = "medium"

    return {
        "model_name": model_name[:80],
        "confidence_level": confidence,
        "visible_changes_json": _clean_str_list(parsed.get("visible_changes")),
        "unchanged_or_unclear_json": _clean_str_list(parsed.get("unchanged_or_unclear")),
        "assumptions_limitations_json": _clean_str_list(parsed.get("assumptions_limitations")),
        "potential_concerns_json": _clean_str_list(parsed.get("potential_concerns")),
        "recommended_actions_json": _clean_str_list(parsed.get("recommended_actions")),
        "comparison_summary": str(parsed.get("comparison_summary", "")).strip()
        or "Visual comparison completed; verify findings on site.",
    }
