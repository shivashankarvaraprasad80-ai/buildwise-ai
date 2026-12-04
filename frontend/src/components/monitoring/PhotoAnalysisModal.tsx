import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, Sparkles, X, XCircle } from "lucide-react";
import type { ConstructionStage, PhotoAnalysis, UploadedPhotograph } from "../../types";
import { formatDate, titleCase } from "../../utils/formatters";
import { Badge, StatusAlert } from "../ui/Common";
import { AuthenticatedPhoto } from "./AuthenticatedPhoto";

export const PhotoAnalysisModal: React.FC<{
  photo: UploadedPhotograph;
  analysis: PhotoAnalysis;
  stages: ConstructionStage[];
  onClose: () => void;
  onReviewSubmit: (
    analysisId: string,
    payload: {
      decision: "approved" | "rejected";
      approved_stage_id?: string | null;
      approved_completion_pct?: number | null;
      engineer_notes?: string;
    }
  ) => Promise<void>;
  onReanalyse: (photoId: string) => Promise<void>;
  reanalysing: boolean;
}> = ({
  photo,
  analysis,
  stages,
  onClose,
  onReviewSubmit,
  onReanalyse,
  reanalysing,
}) => {
  const [selectedStageId, setSelectedStageId] = useState<string>(
    analysis.approved_stage_id ?? analysis.suggested_stage_id ?? photo.stage_id ?? ""
  );
  const [completionPct, setCompletionPct] = useState<string>(
    analysis.approved_completion_pct !== null && analysis.approved_completion_pct !== undefined
      ? String(analysis.approved_completion_pct)
      : ""
  );
  const [engineerNotes, setEngineerNotes] = useState<string>(analysis.engineer_notes || "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedStageId(
      analysis.approved_stage_id ?? analysis.suggested_stage_id ?? photo.stage_id ?? ""
    );
    setCompletionPct(
      analysis.approved_completion_pct !== null && analysis.approved_completion_pct !== undefined
        ? String(analysis.approved_completion_pct)
        : ""
    );
    setEngineerNotes(analysis.engineer_notes || "");
  }, [analysis, photo]);

  const handleDecision = async (decision: "approved" | "rejected") => {
    setError(null);
    let parsedPct: number | null = null;
    if (decision === "approved" && completionPct.trim() !== "") {
      const n = Number(completionPct);
      if (Number.isNaN(n) || n < 0 || n > 100) {
        setError("Approved stage completion percentage must be between 0 and 100.");
        return;
      }
      parsedPct = n;
    }

    setSubmitting(true);
    try {
      await onReviewSubmit(analysis.id, {
        decision,
        approved_stage_id: selectedStageId || null,
        approved_completion_pct: parsedPct,
        engineer_notes: engineerNotes.trim(),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save engineer review.");
    } finally {
      setSubmitting(false);
    }
  };

  const confidenceVariant =
    analysis.confidence_level === "high"
      ? "emerald"
      : analysis.confidence_level === "medium"
        ? "orange"
        : "amber";

  const approvalVariant =
    analysis.approval_status === "approved"
      ? "emerald"
      : analysis.approval_status === "rejected"
        ? "red"
        : "slate";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
      onClick={onClose}
    >
      <div
        className="relative max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Sparkles className="h-4 w-4 text-accent-500" />
              <h3 className="text-base font-bold text-navy-900">
                AI Site Photograph Inspection & Engineer Sign-Off
              </h3>
              <Badge variant={approvalVariant}>{titleCase(analysis.approval_status)}</Badge>
              <Badge variant={confidenceVariant}>
                Confidence: {titleCase(analysis.confidence_level)}
              </Badge>
            </div>
            <p className="mt-0.5 truncate text-xs text-slate-500">
              {photo.caption || photo.original_filename}
              {photo.location_note ? ` · ${photo.location_note}` : ""} · Analysed{" "}
              {formatDate(analysis.analyzed_at)} ({analysis.model_name})
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
            title="Close analysis"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-5 p-6">
          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <strong>Human Verification Required:</strong> AI visual observations are preliminary
              aids and cannot certify structural safety, hidden rebar, concrete strength, or
              completion percentages. Stage completion changes only after explicit engineer approval.
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-12">
            <div className="space-y-3 md:col-span-5">
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
                <AuthenticatedPhoto
                  photoId={photo.id}
                  fileUrl={photo.file_url}
                  alt={photo.caption || photo.original_filename}
                  className="max-h-72 w-full object-contain"
                />
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 space-y-1">
                <div>
                  <span className="font-semibold text-navy-900">File:</span> {photo.original_filename}
                </div>
                <div>
                  <span className="font-semibold text-navy-900">Inspection Date:</span>{" "}
                  {photo.taken_at ? formatDate(photo.taken_at) : formatDate(photo.created_at)}
                </div>
                {photo.location_note && (
                  <div>
                    <span className="font-semibold text-navy-900">Location / Zone:</span>{" "}
                    {photo.location_note}
                  </div>
                )}
                <div>
                  <span className="font-semibold text-navy-900">AI Suggested Stage:</span>{" "}
                  {analysis.suggested_stage_name || "Unable to confidently classify"}
                </div>
              </div>
              <button
                type="button"
                disabled={reanalysing}
                onClick={() => void onReanalyse(photo.id)}
                className="bw-btn-secondary w-full text-xs"
              >
                <Sparkles className="h-3.5 w-3.5 text-accent-500" />
                {reanalysing ? "Re-analysing with Gemini..." : "Re-analyse Photo with AI"}
              </button>
            </div>

            <div className="space-y-4 md:col-span-7">
              {analysis.is_image_unclear && (
                <StatusAlert
                  type="warning"
                  message="The AI flagged this photograph as unclear or insufficient for confident identification."
                />
              )}

              <div className="rounded-xl border border-slate-200 p-4">
                <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Progress Summary
                </h4>
                <p className="mt-1.5 text-sm text-navy-900">{analysis.progress_summary}</p>
                {analysis.uncertainty_note && (
                  <p className="mt-2 text-xs text-slate-500">
                    <span className="font-semibold">Uncertainty / Limits:</span>{" "}
                    {analysis.uncertainty_note}
                  </p>
                )}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-xl border border-slate-200 p-3.5">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Detected Activities
                  </h4>
                  <ul className="mt-2 space-y-1 text-xs text-slate-700 list-disc pl-4">
                    {analysis.detected_activities_json.length > 0 ? (
                      analysis.detected_activities_json.map((a, idx) => <li key={idx}>{a}</li>)
                    ) : (
                      <li className="text-slate-400">No distinct activity confidently detected.</li>
                    )}
                  </ul>
                </div>

                <div className="rounded-xl border border-slate-200 p-3.5">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Visible Materials & Equipment
                  </h4>
                  <ul className="mt-2 space-y-1 text-xs text-slate-700 list-disc pl-4">
                    {analysis.materials_equipment_json.length > 0 ? (
                      analysis.materials_equipment_json.map((m, idx) => <li key={idx}>{m}</li>)
                    ) : (
                      <li className="text-slate-400">None clearly identifiable.</li>
                    )}
                  </ul>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 p-3.5">
                <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Visual Observations
                </h4>
                <ul className="mt-2 space-y-1 text-xs text-slate-700 list-disc pl-4">
                  {analysis.visual_observations_json.length > 0 ? (
                    analysis.visual_observations_json.map((o, idx) => <li key={idx}>{o}</li>)
                  ) : (
                    <li className="text-slate-400">No additional visual observations.</li>
                  )}
                </ul>
              </div>

              {analysis.concerns_json.length > 0 && (
                <div className="rounded-xl border border-red-200 bg-red-50/70 p-3.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-red-700">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Possible Concerns Requiring Inspection
                  </div>
                  <ul className="mt-2 space-y-1 text-xs text-red-900 list-disc pl-4">
                    {analysis.concerns_json.map((c, idx) => (
                      <li key={idx}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}

              {analysis.suggested_next_actions_json.length > 0 && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Suggested Next Actions
                  </h4>
                  <ul className="mt-2 space-y-1 text-xs text-slate-700 list-disc pl-4">
                    {analysis.suggested_next_actions_json.map((act, idx) => (
                      <li key={idx}>{act}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>

          {/* Engineer Approval Form */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <h4 className="text-sm font-bold text-navy-900">
              Engineer Verification & Stage Approval
            </h4>
            <p className="mt-0.5 text-xs text-slate-500">
              Approve or reject AI observations. Official stage completion updates only if you
              explicitly enter an engineer-verified completion percentage below.
            </p>

            {error && (
              <div className="mt-3">
                <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />
              </div>
            )}

            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                  Verified Construction Stage
                </label>
                <select
                  value={selectedStageId}
                  onChange={(e) => setSelectedStageId(e.target.value)}
                  className="bw-input"
                >
                  <option value="">General / Do not link stage</option>
                  {stages.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.order_index}. {s.name} ({s.completion_pct}%)
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                  Update Stage % (Optional)
                </label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  placeholder="Leave blank to keep"
                  value={completionPct}
                  onChange={(e) => setCompletionPct(e.target.value)}
                  className="bw-input"
                />
              </div>
            </div>

            <div className="mt-3">
              <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                Engineer Inspection Notes
              </label>
              <textarea
                rows={2}
                value={engineerNotes}
                onChange={(e) => setEngineerNotes(e.target.value)}
                placeholder="Record physical site verification notes, corrective instructions, or sign-off remarks..."
                className="bw-input"
              />
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-end gap-2.5">
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleDecision("rejected")}
                className="bw-btn-secondary border-red-200 text-xs text-red-700 hover:bg-red-50"
              >
                <XCircle className="h-4 w-4" />
                Reject Suggestion
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleDecision("approved")}
                className="bw-btn-primary text-xs"
              >
                <CheckCircle2 className="h-4 w-4" />
                {submitting ? "Saving..." : "Approve Observations"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
