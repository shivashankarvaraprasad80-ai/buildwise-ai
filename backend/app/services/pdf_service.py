import html
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.storage_service import read_photo_bytes

NAVY = colors.HexColor("#0F172A")
ORANGE = colors.HexColor("#F97316")
SLATE_BG = colors.HexColor("#F8FAFC")


def build_cost_estimate_pdf(estimate) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("BWTitle", parent=styles["Heading1"], textColor=NAVY, fontSize=18)
    sub_style = ParagraphStyle("BWSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9)
    h2_style = ParagraphStyle("BWH2", parent=styles["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10)

    elements = [
        Paragraph("BuildWise AI — Construction Cost Estimation Report", title_style),
        Paragraph(
            f"Estimate: <b>{estimate.title}</b> | Tier: <b>{estimate.quality_tier.title()}</b> | "
            f"Region: {estimate.region_label} ({estimate.currency})",
            sub_style,
        ),
        Spacer(1, 8),
    ]

    summary_data = [
        ["Plot Area (sq ft)", f"{float(estimate.plot_area_sqft):,.2f}", "Material Cost", f"{estimate.currency} {float(estimate.material_cost):,.2f}"],
        ["Built-up Area (sq ft)", f"{float(estimate.built_up_area_sqft):,.2f}", "Labour Cost", f"{estimate.currency} {float(estimate.labour_cost):,.2f}"],
        ["Cost / sq ft", f"{estimate.currency} {estimate.breakdown_json.get('cost_per_sqft', 0):,.2f}", "Additional Cost", f"{estimate.currency} {float(estimate.additional_cost):,.2f}"],
        ["Currency", estimate.currency, "TOTAL ESTIMATED COST", f"{estimate.currency} {float(estimate.total_cost):,.2f}"],
    ]
    summary_table = Table(summary_data, colWidths=[42 * mm, 45 * mm, 45 * mm, 46 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BACKGROUND", (2, 3), (3, 3), NAVY),
                ("TEXTCOLOR", (2, 3), (3, 3), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([summary_table, Spacer(1, 10), Paragraph("Detailed Cost Breakdown", h2_style)])

    rows = [["Line Item", "Category", "Qty", "Unit Rate", f"Amount ({estimate.currency})", "Share %"]]
    for item in estimate.breakdown_json.get("line_items", []):
        rows.append(
            [
                str(item["item"]),
                str(item["category"]).title(),
                f"{item['quantity']:,.1f} {item['unit']}",
                f"{item['unit_rate']:,.2f}",
                f"{item['amount']:,.2f}",
                f"{item['share_pct']:.1f}%",
            ]
        )

    boq_table = Table(rows, colWidths=[64 * mm, 24 * mm, 28 * mm, 22 * mm, 26 * mm, 16 * mm])
    boq_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.extend([boq_table, Spacer(1, 10)])

    phase_boq = estimate.breakdown_json.get("phase_boq", [])
    if phase_boq:
        elements.append(Paragraph("10-Phase Bill of Quantities (BOQ)", h2_style))
        p_rows = [["Phase", "Qty", "Material", "Labour", f"Subtotal ({estimate.currency})", "%"]]
        for ph in phase_boq:
            p_rows.append(
                [
                    str(ph["phase"]),
                    f"{ph['quantity']:,.1f} {ph['unit']}",
                    f"{ph['material_cost']:,.0f}",
                    f"{ph['labour_cost']:,.0f}",
                    f"{ph['total_cost']:,.0f}",
                    f"{ph.get('share_pct', 0):.1f}%",
                ]
            )
        p_table = Table(p_rows, colWidths=[34 * mm, 32 * mm, 28 * mm, 28 * mm, 38 * mm, 20 * mm])
        p_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ORANGE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.extend([p_table, Spacer(1, 8)])

    budget_cmp = estimate.breakdown_json.get("budget_comparison")
    if budget_cmp:
        elements.append(
            Paragraph(
                f"<b>Budget Comparison:</b> Target Budget {estimate.currency} {budget_cmp['target_budget']:,.0f} | "
                f"Estimated {estimate.currency} {budget_cmp['estimated_total']:,.0f} | "
                f"Utilization {budget_cmp['utilization_pct']:.1f}% "
                f"({budget_cmp['status'].replace('_', ' ').title()})",
                sub_style,
            )
        )

    elements.extend(
        [
            Spacer(1, 8),
            Paragraph(
                "Disclaimer: Estimates are calculated from user-editable indicative baseline rates and standard "
                "conceptual assumptions. Verify local quotations and obtain licensed engineering sign-off before construction.",
                sub_style,
            ),
        ]
    )
    doc.build(elements)
    return buffer.getvalue()


def _build_pdf_thumbnail(storage_path: str, max_w_mm: float = 55, max_h_mm: float = 40) -> RLImage | None:
    """Safely convert an uploaded site photo from storage into a bounded ReportLab thumbnail."""
    raw_bytes = read_photo_bytes(storage_path)
    if not raw_bytes:
        return None
    try:
        with PILImage.open(BytesIO(raw_bytes)) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail((640, 480))
            out = BytesIO()
            rgb.save(out, format="JPEG", quality=82)
            out.seek(0)
            w, h = rgb.size
            if w <= 0 or h <= 0:
                return None
            ratio = min((max_w_mm * mm) / w, (max_h_mm * mm) / h)
            return RLImage(out, width=w * ratio, height=h * ratio)
    except Exception:
        return None


def build_progress_report_pdf(
    overview: dict,
    *,
    date_from=None,
    date_to=None,
    selected_photo_ids: set | None = None,
    upload_dir: Path | None = None,
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("BWTitle2", parent=styles["Heading1"], textColor=NAVY, fontSize=17)
    sub_style = ParagraphStyle("BWSub2", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9)
    h2_style = ParagraphStyle("BWH2_2", parent=styles["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10)
    body_style = ParagraphStyle("BWBody2", parent=styles["Normal"], textColor=colors.HexColor("#1E293B"), fontSize=8.5, leading=11.5)
    warn_style = ParagraphStyle(
        "BWWarn2",
        parent=styles["Normal"],
        textColor=colors.HexColor("#9A3412"),
        backColor=colors.HexColor("#FFF7ED"),
        fontSize=8.5,
        leading=11.5,
        borderPadding=6,
    )

    project = overview["project"]
    period_label = (
        f"{date_from or 'Start'} to {date_to or 'Present'}"
        if (date_from or date_to)
        else "All Recorded Dates"
    )
    elements = [
        Paragraph("BuildWise AI — AI-Assisted Construction Monitoring Progress Report", title_style),
        Paragraph(
            f"Project: <b>{html.escape(project.name)}</b> | Location: {html.escape(project.location or 'N/A')} | "
            f"Status: {html.escape(project.status.replace('_', ' ').title())} | Reporting Period: {html.escape(period_label)}",
            sub_style,
        ),
        Spacer(1, 6),
        Paragraph(
            "<b>Verification Notice:</b> Official construction stage completion and approvals are human-verified engineer records. "
            "AI-generated visual observations and photo comparisons are preliminary site-monitoring aids only and do not certify "
            "structural safety, reinforcement, or concrete strength.",
            warn_style,
        ),
        Spacer(1, 8),
    ]

    all_photos = list(overview.get("photographs", []))
    filtered_photos = []
    for ph in all_photos:
        ph_date = ph.taken_at or ph.created_at.date()
        if selected_photo_ids and ph.id not in selected_photo_ids:
            continue
        if date_from and ph_date < date_from:
            continue
        if date_to and ph_date > date_to:
            continue
        filtered_photos.append(ph)

    analytics = overview.get("photo_analytics", {})
    kpi_rows = [
        ["Overall Completion (Engineer)", f"{overview['overall_completion_pct']:.1f}%", "Estimated Budget", f"{float(project.estimated_budget):,.2f}"],
        ["Completed / Total Tasks", f"{overview['completed_tasks_count']} / {overview['completed_tasks_count'] + overview['pending_tasks_count']}", "Total Expenses", f"{overview['total_expenses']:,.2f}"],
        ["Site Photos (Filtered / Total)", f"{len(filtered_photos)} / {len(all_photos)}", "Budget Utilization", f"{overview['budget_utilization_pct']:.1f}%"],
        ["AI Analysed Photos", str(analytics.get("analysed_count", 0)), "Engineer-Approved Obs.", str(analytics.get("approved_observations_count", 0))],
    ]
    kpi_table = Table(kpi_rows, colWidths=[45 * mm, 45 * mm, 45 * mm, 45 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([kpi_table, Spacer(1, 10), Paragraph("1. Official Construction Stage Summaries (Human-Maintained)", h2_style)])

    stage_rows = [["#", "Stage Name", "Status", "Completion %"]]
    stage_lookup = {}
    for st in overview["stages"]:
        stage_lookup[st.id] = st.name
        stage_rows.append([str(st.order_index), st.name, st.status.replace("_", " ").title(), f"{float(st.completion_pct):.1f}%"])
    stage_table = Table(stage_rows, colWidths=[14 * mm, 96 * mm, 40 * mm, 30 * mm])
    stage_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(stage_table)

    # Section 2: Engineer-Approved Observations & Updates
    elements.extend([Spacer(1, 8), Paragraph("2. Engineer-Approved Updates & Verified Photo Reviews", h2_style)])
    analyses = list(overview.get("photo_analyses", []))
    approved_analyses = [a for a in analyses if a.approval_status == "approved"]
    progress_updates = list(overview.get("progress_updates", []))
    photo_lookup = {p.id: p for p in all_photos}

    if approved_analyses or progress_updates:
        for upd in progress_updates[:8]:
            elements.append(
                Paragraph(
                    f"<b>[Engineer Progress Log · {upd.recorded_at.date()}]</b> "
                    f"{float(upd.completion_pct):.0f}% — {html.escape(upd.summary)}",
                    body_style,
                )
            )
        for app_a in approved_analyses[:8]:
            ph = photo_lookup.get(app_a.photograph_id)
            ph_name = ph.caption or ph.original_filename if ph else "Site Photo"
            st_name = stage_lookup.get(app_a.approved_stage_id or app_a.suggested_stage_id, "General")
            notes = app_a.engineer_notes or "Verified by site engineer."
            pct_note = f" | Approved Stage %: {float(app_a.approved_completion_pct):.0f}%" if app_a.approved_completion_pct is not None else ""
            elements.append(
                Paragraph(
                    f"<b>[Engineer Approved · {app_a.reviewed_at.date() if app_a.reviewed_at else 'Reviewed'}]</b> "
                    f"Photo: {html.escape(ph_name)} | Stage: {html.escape(st_name)}{pct_note} — {html.escape(notes)}",
                    body_style,
                )
            )
    else:
        elements.append(Paragraph("No engineer-approved observations or progress logs recorded yet.", sub_style))

    # Section 3: Selected Site Photographs & AI-Generated Visual Observations
    elements.extend([Spacer(1, 8), Paragraph("3. Site Photographs & AI-Generated Visual Observations (Unverified / Pending Verification)", h2_style)])
    latest_by_photo = overview.get("latest_analysis_by_photo", {})
    issues_collected: list[str] = []
    actions_collected: list[str] = []

    if filtered_photos:
        for ph in filtered_photos[:8]:
            ph_date = ph.taken_at or ph.created_at.date()
            st_name = stage_lookup.get(ph.stage_id, "General Site")
            meta_lines = [
                f"<b>{html.escape(ph.caption or ph.original_filename)}</b>",
                f"Date: {ph_date} | Stage Tag: {html.escape(st_name)} | Location: {html.escape(ph.location_note or 'Not specified')}",
            ]
            analysis = latest_by_photo.get(ph.id)
            if analysis:
                meta_lines.append(
                    f"<i>AI Suggested Stage:</i> {html.escape(analysis.suggested_stage_name or 'Unclear')} "
                    f"(Confidence: {html.escape(analysis.confidence_level.title())}, Review: {html.escape(analysis.approval_status.title())})"
                )
                meta_lines.append(f"<i>AI Observation:</i> {html.escape(analysis.progress_summary)}")
                if analysis.concerns_json and analysis.approval_status != "rejected":
                    issues_collected.extend(analysis.concerns_json[:3])
                if analysis.suggested_next_actions_json and analysis.approval_status != "rejected":
                    actions_collected.extend(analysis.suggested_next_actions_json[:3])
            else:
                meta_lines.append("<i>AI Status:</i> Awaiting AI analysis.")

            thumb = _build_pdf_thumbnail(ph.storage_path) if (upload_dir or ph.storage_path.startswith("s3:")) else None
            if thumb is not None:
                row = [[thumb, Paragraph("<br/>".join(meta_lines), body_style)]]
                card = Table(row, colWidths=[60 * mm, 120 * mm])
                card.setStyle(
                    TableStyle(
                        [
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                            ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                            ("PADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                elements.extend([card, Spacer(1, 5)])
            else:
                elements.extend([Paragraph("<br/>".join(meta_lines), body_style), Spacer(1, 4)])
    else:
        elements.append(Paragraph("No site photographs matched the selected reporting period or filter.", sub_style))

    # Section 4: Before-and-After Photo Comparisons
    comparisons = list(overview.get("photo_comparisons", []))
    if comparisons:
        elements.extend([Spacer(1, 8), Paragraph("4. AI Before-and-After Visual Comparisons (Requires Engineer Verification)", h2_style)])
        for cmp in comparisons[:4]:
            p1 = photo_lookup.get(cmp.earlier_photo_id)
            p2 = photo_lookup.get(cmp.recent_photo_id)
            label = f"{(p1.caption or p1.original_filename) if p1 else 'Earlier'} -> {(p2.caption or p2.original_filename) if p2 else 'Recent'}"
            elements.append(
                Paragraph(
                    f"<b>{html.escape(label)}</b> ({cmp.compared_at.date()} | Confidence: {html.escape(cmp.confidence_level)}): "
                    f"{html.escape(cmp.comparison_summary)}",
                    body_style,
                )
            )
            if cmp.visible_changes_json:
                elements.append(
                    Paragraph(
                        "Visible changes: " + "; ".join(html.escape(c) for c in cmp.visible_changes_json[:4]),
                        sub_style,
                    )
                )
            if cmp.potential_concerns_json:
                issues_collected.extend(cmp.potential_concerns_json[:2])
            if cmp.recommended_actions_json:
                actions_collected.extend(cmp.recommended_actions_json[:2])

    # Section 5: Issues & Recommended Next Steps
    if issues_collected or actions_collected:
        elements.extend([Spacer(1, 8), Paragraph("5. Potential Issues Requiring Inspection & Recommended Next Steps", h2_style)])
        for issue in dict.fromkeys(issues_collected):
            elements.append(Paragraph(f"• <b>Inspection Concern:</b> {html.escape(issue)}", body_style))
        for act in dict.fromkeys(actions_collected):
            elements.append(Paragraph(f"• <b>Recommended Next Step:</b> {html.escape(act)}", body_style))

    if overview["expenses"]:
        elements.extend([Spacer(1, 8), Paragraph("Recent Recorded Expenses", h2_style)])
        exp_rows = [["Date", "Category", "Description", "Amount"]]
        for exp in overview["expenses"][:12]:
            exp_rows.append([str(exp.expense_date), exp.category.title(), exp.description[:48], f"{float(exp.amount):,.2f}"])
        exp_table = Table(exp_rows, colWidths=[28 * mm, 30 * mm, 90 * mm, 32 * mm])
        exp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ORANGE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ALIGN", (3, 1), (3, -1), "RIGHT"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(exp_table)

    elements.extend(
        [
            Spacer(1, 10),
            Paragraph(
                "Note: Engineer-approved stage updates and expenses are official project records. AI visual observations "
                "must be inspected and verified on site by a qualified engineer before making structural or payment decisions.",
                sub_style,
            ),
        ]
    )
    doc.build(elements)
    return buffer.getvalue()


def build_3d_visualization_report_pdf(building_model, site_model, stages, progress) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("BW3DTitle", parent=styles["Heading1"], textColor=NAVY, fontSize=17)
    sub_style = ParagraphStyle("BW3DSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9)
    h2_style = ParagraphStyle("BW3DH2", parent=styles["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10)

    meta = building_model.metadata_json or {}
    current_stage = progress.current_stage_number if progress else 1
    pct = float(progress.completion_pct) if progress else 0.0

    elements = [
        Paragraph("BuildWise AI — 3D Construction Visualization & Stage Report", title_style),
        Paragraph(
            f"Model: <b>{building_model.title}</b> | Roof: {building_model.roof_type.title()} | "
            f"Style: {building_model.exterior_style.title()} | Floors: {building_model.num_floors}",
            sub_style,
        ),
        Spacer(1, 8),
    ]

    summary_rows = [
        ["Plot Dimensions", f"{float(site_model.plot_width_ft):.1f} x {float(site_model.plot_length_ft):.1f} ft", "Building Footprint", f"{float(building_model.building_width_ft):.1f} x {float(building_model.building_length_ft):.1f} ft"],
        ["Plot Area", f"{float(site_model.plot_area_sqft):,.1f} sq ft", "Total Built-up", f"{meta.get('total_built_up_sqft', 0):,.1f} sq ft"],
        ["Orientation / Road", f"{site_model.orientation.title()} / {site_model.road_facing_direction.title()}", "Current Sim. Stage", f"Stage {current_stage} of 12 ({pct:.1f}%)"],
    ]
    summary_table = Table(summary_rows, colWidths=[40 * mm, 50 * mm, 42 * mm, 48 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([summary_table, Spacer(1, 10), Paragraph("12-Stage Construction Simulation Summary", h2_style)])

    completed_set = set(progress.completed_stages_json if progress else [])
    stage_rows = [["Stage", "Title", "Status", "Description"]]
    for st in stages:
        if st.stage_number in completed_set or st.stage_number < current_stage:
            st_label = "Completed"
        elif st.stage_number == current_stage:
            st_label = "Active"
        else:
            st_label = "Pending"
        stage_rows.append([f"Stage {st.stage_number}", st.name, st_label, st.description[:60]])

    stage_table = Table(stage_rows, colWidths=[20 * mm, 52 * mm, 24 * mm, 84 * mm])
    stage_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.extend(
        [
            stage_table,
            Spacer(1, 10),
            Paragraph(
                "Conceptual Disclaimer: This 3D visualization report does not certify structural calculations, "
                "foundation depths, reinforcement detailing, or municipal code compliance.",
                sub_style,
            ),
        ]
    )
    doc.build(elements)
    return buffer.getvalue()
