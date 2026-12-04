from decimal import Decimal
import uuid

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.models.chat import ChatHistory
from app.models.cost_estimate import CostEstimate
from app.models.monitoring import ConstructionStage, Expense
from app.models.project import Project

SYSTEM_INSTRUCTION = """You are BuildWise AI, a senior residential construction planning, cost engineering, and materials advisor.
Guidelines:
1. Give practical, structured, engineering-sound guidance on house planning, construction stages, materials (cement, TMT steel, bricks/AAC, waterproofing, MEP), curing, quality checks, and budgeting.
2. When project context is provided, tailor recommendations directly to that project's area, quality tier, budget, expenses, and current stage progress.
3. Never fabricate live regional market prices; if discussing costs, explain assumptions and remind the user to verify local contractor/vendor quotes.
4. Always note that structural designs, soil testing, and municipal compliance require a licensed structural engineer or architect.
5. Keep answers clear, concise, and actionable."""


def _build_project_context(db: Session, project: Project | None) -> str:
    if not project:
        return "No specific project linked. Provide general residential construction guidance."

    total_expenses = db.scalar(
        select(func.coalesce(func.sum(Expense.amount), Decimal("0.00"))).where(
            Expense.project_id == project.id
        )
    )
    stages = db.scalars(
        select(ConstructionStage)
        .where(ConstructionStage.project_id == project.id)
        .order_by(ConstructionStage.order_index)
    ).all()
    avg_completion = (
        round(sum(float(s.completion_pct) for s in stages) / len(stages), 1) if stages else 0.0
    )
    latest_est = db.scalar(
        select(CostEstimate)
        .where(CostEstimate.project_id == project.id)
        .order_by(CostEstimate.created_at.desc())
        .limit(1)
    )

    stage_summary = ", ".join(f"{s.name}: {float(s.completion_pct):.0f}%" for s in stages[:7])
    est_summary = (
        f"Latest estimate: {latest_est.currency} {float(latest_est.total_cost):,.0f} ({latest_est.quality_tier})"
        if latest_est
        else "No saved cost estimate yet"
    )

    return (
        f"Active Project Context:\n"
        f"- Name: {project.name}\n"
        f"- Location: {project.location or 'Not specified'}\n"
        f"- Plot Area: {float(project.plot_area_sqft):.0f} sq ft | Built-up Area: {float(project.built_up_area_sqft):.0f} sq ft\n"
        f"- Quality Tier: {project.quality_tier} | Status: {project.status}\n"
        f"- Estimated Budget: {float(project.estimated_budget):,.0f} | Recorded Expenses: {float(total_expenses or 0):,.0f}\n"
        f"- Overall Completion: {avg_completion}%\n"
        f"- Stages: {stage_summary or 'None initialized'}\n"
        f"- {est_summary}"
    )


async def _call_gemini(api_key: str, model: str, system_prompt: str, history: list[dict], user_message: str) -> str:
    clean_model = model.strip().removeprefix("models/")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{clean_model}:generateContent"
    contents = []
    for turn in history:
        contents.append(
            {
                "role": "model" if turn["role"] == "assistant" else "user",
                "parts": [{"text": turn["content"]}],
            }
        )
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1200},
    }
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.RequestError as exc:
        raise AppException(
            status_code=502,
            detail=f"Unable to reach Gemini API ({type(exc).__name__}). Check network connectivity.",
            code="llm_network_error",
        ) from exc

    if resp.status_code >= 400:
        upstream_msg = ""
        try:
            upstream_msg = resp.json().get("error", {}).get("message", "")
        except ValueError:
            upstream_msg = ""
        suffix = f" ({upstream_msg})" if upstream_msg else ""
        raise AppException(
            status_code=502,
            detail=f"Gemini API error ({resp.status_code}){suffix}. Verify LLM_API_KEY and LLM_MODEL.",
            code="llm_upstream_error",
        )
    data = resp.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict)).strip()
        if not text:
            raise ValueError("Empty text parts")
        return text
    except (KeyError, IndexError, TypeError, ValueError):
        finish_reason = None
        try:
            finish_reason = data.get("candidates", [{}])[0].get("finishReason")
        except (IndexError, AttributeError):
            pass
        detail = (
            f"Gemini returned no text output (finishReason={finish_reason})."
            if finish_reason
            else "Unexpected response format from Gemini API."
        )
        raise AppException(status_code=502, detail=detail, code="llm_invalid_response")


async def _call_openai_compatible(
    api_key: str,
    model: str,
    base_url: str,
    system_prompt: str,
    history: list[dict],
    user_message: str,
) -> str:
    endpoint = base_url.rstrip("/") if base_url else "https://api.openai.com/v1"
    url = f"{endpoint}/chat/completions"
    messages = [{"role": "system", "content": system_prompt}]
    for turn in history:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_message})

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "messages": messages, "temperature": 0.4},
            )
    except httpx.RequestError as exc:
        raise AppException(
            status_code=502,
            detail=f"Unable to reach LLM API ({type(exc).__name__}). Check network connectivity.",
            code="llm_network_error",
        ) from exc

    if resp.status_code >= 400:
        raise AppException(
            status_code=502,
            detail=f"LLM API error ({resp.status_code}): check LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL.",
            code="llm_upstream_error",
        )
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError):
        raise AppException(
            status_code=502,
            detail="Unexpected response format from LLM API.",
            code="llm_invalid_response",
        )


async def generate_assistant_reply(
    db: Session,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    user_message: str,
    project: Project | None,
) -> tuple[str, dict]:
    settings = get_settings()
    api_key = settings.effective_llm_api_key
    if not api_key:
        raise AppException(
            status_code=503,
            detail=(
                "AI Assistant is not configured yet. Set LLM_API_KEY (and LLM_PROVIDER / LLM_MODEL) "
                "in backend/.env (or root .env) and restart the API server."
            ),
            code="llm_not_configured",
        )

    prior_rows = list(
        reversed(
            db.scalars(
                select(ChatHistory)
                .where(ChatHistory.user_id == user_id, ChatHistory.session_id == session_id)
                .order_by(ChatHistory.created_at.desc())
                .limit(16)
            ).all()
        )
    )
    history = [{"role": r.role, "content": r.content} for r in prior_rows]

    project_context = _build_project_context(db, project)
    full_system_prompt = f"{SYSTEM_INSTRUCTION}\n\n{project_context}"

    provider = settings.LLM_PROVIDER.lower().strip()
    if provider == "gemini":
        reply = await _call_gemini(
            api_key=api_key,
            model=settings.LLM_MODEL,
            system_prompt=full_system_prompt,
            history=history,
            user_message=user_message,
        )
    elif provider in ("openai", "openai_compatible"):
        reply = await _call_openai_compatible(
            api_key=api_key,
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            system_prompt=full_system_prompt,
            history=history,
            user_message=user_message,
        )
    else:
        raise AppException(
            status_code=500,
            detail=f"Unsupported LLM_PROVIDER '{settings.LLM_PROVIDER}'. Use 'gemini', 'openai', or 'openai_compatible'.",
            code="llm_invalid_provider",
        )

    metadata = {
        "provider": provider,
        "model": settings.LLM_MODEL,
        "project_id": str(project.id) if project else None,
    }
    return reply, metadata
