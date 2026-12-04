from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.cost_estimate import CostEstimate
from app.models.house_plan import HousePlan
from app.models.monitoring import (
    ConstructionStage,
    ConstructionTask,
    Expense,
    PhotoAIAnalysis,
    PhotoComparison,
    ProgressUpdate,
    UploadedPhotograph,
)
from app.models.project import Project


def compute_project_monitoring_overview(db: Session, project: Project) -> dict:
    stages = db.scalars(
        select(ConstructionStage)
        .where(ConstructionStage.project_id == project.id)
        .order_by(ConstructionStage.order_index.asc())
    ).all()
    tasks = db.scalars(
        select(ConstructionTask)
        .where(ConstructionTask.project_id == project.id)
        .order_by(ConstructionTask.created_at.desc())
    ).all()
    expenses = db.scalars(
        select(Expense)
        .where(Expense.project_id == project.id)
        .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
    ).all()
    progress_updates = db.scalars(
        select(ProgressUpdate)
        .where(ProgressUpdate.project_id == project.id)
        .order_by(ProgressUpdate.recorded_at.desc())
    ).all()
    photographs = db.scalars(
        select(UploadedPhotograph)
        .where(UploadedPhotograph.project_id == project.id)
        .order_by(UploadedPhotograph.taken_at.desc().nullslast(), UploadedPhotograph.created_at.desc())
    ).all()
    photo_analyses = db.scalars(
        select(PhotoAIAnalysis)
        .where(PhotoAIAnalysis.project_id == project.id)
        .order_by(PhotoAIAnalysis.analyzed_at.desc())
    ).all()
    photo_comparisons = db.scalars(
        select(PhotoComparison)
        .where(PhotoComparison.project_id == project.id)
        .order_by(PhotoComparison.compared_at.desc())
    ).all()

    latest_analysis_by_photo: dict = {}
    for analysis in photo_analyses:
        if analysis.photograph_id not in latest_analysis_by_photo:
            latest_analysis_by_photo[analysis.photograph_id] = analysis

    total_photos = len(photographs)
    analysed_photos = sum(1 for p in photographs if p.id in latest_analysis_by_photo)
    awaiting_analysis_photos = total_photos - analysed_photos
    approved_observations_count = sum(
        1 for a in latest_analysis_by_photo.values() if a.approval_status == "approved"
    )
    issues_flagged_count = sum(
        1
        for a in latest_analysis_by_photo.values()
        if a.concerns_json and a.approval_status != "rejected"
    )

    latest_activity = "No inspection photos uploaded yet."
    if photo_analyses:
        top_a = photo_analyses[0]
        latest_activity = top_a.progress_summary[:180]
    elif progress_updates:
        latest_activity = progress_updates[0].summary[:180]
    elif photographs:
        top_p = photographs[0]
        latest_activity = f"Uploaded photo: {top_p.caption or top_p.original_filename}"

    recent_visual_progress = [
        {
            "analysis_id": str(a.id),
            "photograph_id": str(a.photograph_id),
            "suggested_stage_name": a.suggested_stage_name,
            "confidence_level": a.confidence_level,
            "approval_status": a.approval_status,
            "summary": a.progress_summary,
            "concerns": list(a.concerns_json or []),
            "analyzed_at": a.analyzed_at.isoformat(),
        }
        for a in list(latest_analysis_by_photo.values())[:5]
    ]

    overall_completion_pct = (
        round(sum(float(s.completion_pct) for s in stages) / len(stages), 1)
        if stages
        else 0.0
    )
    total_expenses = round(sum(float(e.amount) for e in expenses), 2)
    est_budget = float(project.estimated_budget or 0)
    budget_utilization_pct = (
        round((total_expenses / est_budget) * 100.0, 1) if est_budget > 0 else 0.0
    )

    completed_tasks = sum(1 for t in tasks if t.status == "completed")
    pending_tasks = len(tasks) - completed_tasks

    return {
        "project": project,
        "overall_completion_pct": overall_completion_pct,
        "total_expenses": total_expenses,
        "budget_utilization_pct": budget_utilization_pct,
        "completed_tasks_count": completed_tasks,
        "pending_tasks_count": pending_tasks,
        "stages": stages,
        "tasks": tasks,
        "expenses": expenses,
        "progress_updates": progress_updates,
        "photographs": photographs,
        "latest_analysis_by_photo": latest_analysis_by_photo,
        "photo_analyses": photo_analyses,
        "photo_comparisons": photo_comparisons,
        "photo_analytics": {
            "total_photos": total_photos,
            "awaiting_analysis_count": awaiting_analysis_photos,
            "analysed_count": analysed_photos,
            "approved_observations_count": approved_observations_count,
            "issues_flagged_count": issues_flagged_count,
            "comparisons_count": len(photo_comparisons),
            "latest_activity": latest_activity,
            "recent_visual_progress": recent_visual_progress,
        },
    }


def compute_dashboard_summary(db: Session, user_id) -> dict:
    projects = db.scalars(
        select(Project).where(Project.user_id == user_id).order_by(Project.created_at.desc())
    ).all()

    active_projects = [p for p in projects if p.status in ("planning", "in_progress")]
    total_estimated_budget = round(sum(float(p.estimated_budget) for p in projects), 2)

    all_expenses = db.scalars(select(Expense).where(Expense.user_id == user_id)).all()
    total_expenses = round(sum(float(e.amount) for e in all_expenses), 2)

    budget_vs_expense = []
    completion_values = []
    for project in projects:
        proj_exp = round(sum(float(e.amount) for e in all_expenses if e.project_id == project.id), 2)
        stages = db.scalars(
            select(ConstructionStage).where(ConstructionStage.project_id == project.id)
        ).all()
        pct = round(sum(float(s.completion_pct) for s in stages) / len(stages), 1) if stages else 0.0
        completion_values.append(pct)
        budget_vs_expense.append(
            {
                "project_name": project.name,
                "estimated_budget": float(project.estimated_budget),
                "actual_expenses": proj_exp,
                "completion_pct": pct,
            }
        )

    overall_completion_pct = (
        round(sum(completion_values) / len(completion_values), 1) if completion_values else 0.0
    )

    cat_rows = db.execute(
        select(Expense.category, func.coalesce(func.sum(Expense.amount), Decimal("0.00")))
        .where(Expense.user_id == user_id)
        .group_by(Expense.category)
    ).all()
    expense_by_category = [{"category": row[0].title(), "amount": float(row[1])} for row in cat_rows]

    # Build recent activities across modules
    activities: list[dict] = []
    for p in projects[:3]:
        activities.append(
            {
                "id": f"proj-{p.id}",
                "kind": "project",
                "title": p.name,
                "subtitle": f"Project status: {p.status.replace('_', ' ')}",
                "timestamp": p.created_at.isoformat(),
                "project_id": str(p.id),
            }
        )
    for est in db.scalars(
        select(CostEstimate).where(CostEstimate.user_id == user_id).order_by(CostEstimate.created_at.desc()).limit(3)
    ).all():
        activities.append(
            {
                "id": f"est-{est.id}",
                "kind": "cost_estimate",
                "title": est.title,
                "subtitle": f"{est.currency} {float(est.total_cost):,.0f} ({est.quality_tier})",
                "timestamp": est.created_at.isoformat(),
                "project_id": str(est.project_id) if est.project_id else None,
            }
        )
    for plan in db.scalars(
        select(HousePlan).where(HousePlan.user_id == user_id).order_by(HousePlan.created_at.desc()).limit(3)
    ).all():
        activities.append(
            {
                "id": f"plan-{plan.id}",
                "kind": "house_plan",
                "title": plan.title,
                "subtitle": f"{plan.bedrooms} BHK • {plan.num_floors} floor(s) concept",
                "timestamp": plan.created_at.isoformat(),
                "project_id": str(plan.project_id) if plan.project_id else None,
            }
        )
    for upd in db.scalars(
        select(ProgressUpdate).where(ProgressUpdate.user_id == user_id).order_by(ProgressUpdate.recorded_at.desc()).limit(4)
    ).all():
        activities.append(
            {
                "id": f"upd-{upd.id}",
                "kind": "progress_update",
                "title": f"Progress logged ({float(upd.completion_pct):.0f}%)",
                "subtitle": upd.summary[:90],
                "timestamp": upd.recorded_at.isoformat(),
                "project_id": str(upd.project_id),
            }
        )
    for photo in db.scalars(
        select(UploadedPhotograph)
        .where(UploadedPhotograph.user_id == user_id)
        .order_by(UploadedPhotograph.created_at.desc())
        .limit(4)
    ).all():
        activities.append(
            {
                "id": f"photo-{photo.id}",
                "kind": "site_photograph",
                "title": "Site photograph uploaded",
                "subtitle": (photo.caption or photo.original_filename)[:90],
                "timestamp": photo.created_at.isoformat(),
                "project_id": str(photo.project_id),
            }
        )

    activities.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "active_projects_count": len(active_projects),
        "total_projects_count": len(projects),
        "total_estimated_budget": total_estimated_budget,
        "total_expenses": total_expenses,
        "overall_completion_pct": overall_completion_pct,
        "budget_vs_expense": budget_vs_expense,
        "expense_by_category": expense_by_category,
        "recent_activities": activities[:8],
    }
