import React, { useEffect, useState } from "react";
import { ArrowLeftRight, GitCompare, ShieldAlert } from "lucide-react";
import type { PhotoComparison, UploadedPhotograph } from "../../types";
import { formatDate, titleCase } from "../../utils/formatters";
import { Badge, StatusAlert } from "../ui/Common";
import { AuthenticatedPhoto } from "./AuthenticatedPhoto";

export const PhotoComparisonSection: React.FC<{
  photos: UploadedPhotograph[];
  comparisons: PhotoComparison[];
  onCompare: (earlierPhotoId: string, recentPhotoId: string) => Promise<void>;
}> = ({ photos, comparisons, onCompare }) => {
  const [earlierId, setEarlierId] = useState("");
  const [recentId, setRecentId] = useState("");
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (photos.length >= 2) {
      if (!earlierId || !photos.some((p) => p.id === earlierId)) {
        setEarlierId(photos[photos.length - 1].id);
      }
      if (!recentId || !photos.some((p) => p.id === recentId)) {
        setRecentId(photos[0].id);
      }
    } else {
      setEarlierId("");
      setRecentId("");
    }
  }, [photos, earlierId, recentId]);

  const earlierPhoto = photos.find((p) => p.id === earlierId);
  const recentPhoto = photos.find((p) => p.id === recentId);
  const activeComparison =
    comparisons.find(
      (c) => c.earlier_photo_id === earlierId && c.recent_photo_id === recentId
    ) ?? comparisons[0];

  const handleRunCompare = async () => {
    setError(null);
    if (!earlierId || !recentId) {
      setError("Select both an earlier photograph and a recent photograph.");
      return;
    }
    if (earlierId === recentId) {
      setError("Please select two different photographs to compare.");
      return;
    }
    setComparing(true);
    try {
      await onCompare(earlierId, recentId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to compare photographs.");
    } finally {
      setComparing(false);
    }
  };

  return (
    <div className="bw-card p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <GitCompare className="h-4 w-4 text-accent-500" />
          <h2 className="text-base font-bold text-navy-900">
            Before-and-After Photo Comparison
          </h2>
        </div>
        <Badge variant="slate">{comparisons.length} Saved Comparisons</Badge>
      </div>

      {photos.length < 2 ? (
        <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
          Upload at least two site photographs to compare visible construction progression side by side.
        </p>
      ) : (
        <div className="space-y-4">
          {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}

          <div className="grid gap-3 md:grid-cols-12 md:items-end">
            <div className="md:col-span-5">
              <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                Earlier Photograph
              </label>
              <select
                value={earlierId}
                onChange={(e) => setEarlierId(e.target.value)}
                className="bw-input"
              >
                {photos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {(p.taken_at ? formatDate(p.taken_at) : formatDate(p.created_at))} —{" "}
                    {p.caption || p.original_filename}
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-5">
              <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                Recent Photograph
              </label>
              <select
                value={recentId}
                onChange={(e) => setRecentId(e.target.value)}
                className="bw-input"
              >
                {photos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {(p.taken_at ? formatDate(p.taken_at) : formatDate(p.created_at))} —{" "}
                    {p.caption || p.original_filename}
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <button
                type="button"
                disabled={comparing || !earlierId || !recentId}
                onClick={() => void handleRunCompare()}
                className="bw-btn-primary w-full py-2.5 text-xs"
              >
                <ArrowLeftRight className="h-3.5 w-3.5" />
                {comparing ? "Comparing..." : "Compare Photos"}
              </button>
            </div>
          </div>

          {earlierPhoto && recentPhoto && (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                <div className="border-b border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700">
                  Earlier: {earlierPhoto.caption || earlierPhoto.original_filename} (
                  {earlierPhoto.taken_at
                    ? formatDate(earlierPhoto.taken_at)
                    : formatDate(earlierPhoto.created_at)}
                  )
                </div>
                <AuthenticatedPhoto
                  photoId={earlierPhoto.id}
                  fileUrl={earlierPhoto.file_url}
                  alt={earlierPhoto.caption || earlierPhoto.original_filename}
                  className="h-56 w-full object-cover"
                />
              </div>
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                <div className="border-b border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700">
                  Recent: {recentPhoto.caption || recentPhoto.original_filename} (
                  {recentPhoto.taken_at
                    ? formatDate(recentPhoto.taken_at)
                    : formatDate(recentPhoto.created_at)}
                  )
                </div>
                <AuthenticatedPhoto
                  photoId={recentPhoto.id}
                  fileUrl={recentPhoto.file_url}
                  alt={recentPhoto.caption || recentPhoto.original_filename}
                  className="h-56 w-full object-cover"
                />
              </div>
            </div>
          )}

          {activeComparison && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wide text-navy-900">
                    AI Visual Comparison Summary
                  </span>
                  <Badge variant="orange">
                    Confidence: {titleCase(activeComparison.confidence_level)}
                  </Badge>
                </div>
                <span className="text-[11px] text-slate-400">
                  {formatDate(activeComparison.compared_at)}
                </span>
              </div>

              <p className="text-sm text-slate-800">{activeComparison.comparison_summary}</p>

              <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-600" />
                <span>
                  Comparison distinguishes visible surface progression from assumptions and does
                  not represent measured percentage completion.
                </span>
              </div>

              <div className="grid gap-3 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 bg-white p-3">
                  <h4 className="text-[11px] font-bold uppercase text-emerald-700">
                    Directly Visible Changes
                  </h4>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-700">
                    {activeComparison.visible_changes_json.length > 0 ? (
                      activeComparison.visible_changes_json.map((v, i) => <li key={i}>{v}</li>)
                    ) : (
                      <li className="text-slate-400">No clear visible change detected.</li>
                    )}
                  </ul>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-3">
                  <h4 className="text-[11px] font-bold uppercase text-amber-700">
                    Assumptions & Visual Limitations
                  </h4>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-700">
                    {activeComparison.assumptions_limitations_json.length > 0 ? (
                      activeComparison.assumptions_limitations_json.map((a, i) => (
                        <li key={i}>{a}</li>
                      ))
                    ) : (
                      <li className="text-slate-400">Verify structural and hidden work on site.</li>
                    )}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
