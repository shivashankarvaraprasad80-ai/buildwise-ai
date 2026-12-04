import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Box, Compass, Save, Trash2 } from "lucide-react";
import { housePlansApi, projectsApi } from "../api/services";
import { FloorPlanCanvas } from "../components/planner/FloorPlanCanvas";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type { HousePlanResult, Project } from "../types";
import { formatDate, formatNumber } from "../utils/formatters";

export const HousePlannerPage: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [savedPlans, setSavedPlans] = useState<HousePlanResult[]>([]);
  const [activePlan, setActivePlan] = useState<HousePlanResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [form, setForm] = useState({
    title: "3BHK Modern Residence Concept",
    project_id: "",
    plot_width_ft: 30,
    plot_length_ft: 50,
    num_floors: 2,
    bedrooms: 3,
    bathrooms: 3,
    kitchens: 1,
    living_areas: 2,
    orientation: "north",
  });

  const loadInitial = async () => {
    setLoading(true);
    try {
      const [projList, plansList] = await Promise.all([projectsApi.list(), housePlansApi.list()]);
      setProjects(projList);
      setSavedPlans(plansList);
      if (plansList.length > 0 && !activePlan) {
        setActivePlan(plansList[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load house plans.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadInitial();
  }, []);

  const handleGenerate = async (e: React.FormEvent, save = false) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (save) setSaving(true);
    else setGenerating(true);

    try {
      const result = await housePlansApi.generate({
        ...form,
        project_id: form.project_id || null,
        save,
      });
      setActivePlan(result);
      if (save) {
        setSuccess("Preliminary house plan saved to your workspace.");
        const updated = await housePlansApi.list();
        setSavedPlans(updated);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to generate layout.");
    } finally {
      setGenerating(false);
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await housePlansApi.remove(id);
      setSavedPlans((prev) => prev.filter((p) => p.id !== id));
      if (activePlan?.id === id) setActivePlan(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete plan.");
    }
  };

  if (loading) return <LoadingSpinner label="Loading Smart House Planner..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart House Planning"
        badge="Preliminary Concept"
        subtitle="Generate floor-by-floor space allocations and approximate room dimensions from your plot size."
      />

      <div className="flex items-start gap-3 rounded-2xl border border-amber-300/80 bg-amber-50 p-4 text-sm text-amber-950">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        <div>
          <span className="font-bold">Preliminary Concept Notice:</span> All AI-generated layouts and room
          dimensions are conceptual zoning proposals only. Final structural framing, municipal setbacks, FSI/FAR
          compliance, and MEP drawings must be reviewed and stamped by a licensed architect and structural engineer.
        </div>
      </div>

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {success && <StatusAlert type="success" message={success} onDismiss={() => setSuccess(null)} />}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Form Panel */}
        <form onSubmit={(e) => void handleGenerate(e, false)} className="bw-card space-y-4 p-6 lg:col-span-4">
          <h2 className="text-base font-bold text-navy-900">Plot & Program Requirements</h2>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Plan Title</label>
            <input
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="bw-input"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Link to Project (Optional)</label>
            <select
              value={form.project_id}
              onChange={(e) => setForm({ ...form, project_id: e.target.value })}
              className="bw-input"
            >
              <option value="">Standalone Plan</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Plot Width (ft)</label>
              <input
                type="number"
                min={15}
                max={300}
                required
                value={form.plot_width_ft}
                onChange={(e) => setForm({ ...form, plot_width_ft: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Plot Length (ft)</label>
              <input
                type="number"
                min={20}
                max={300}
                required
                value={form.plot_length_ft}
                onChange={(e) => setForm({ ...form, plot_length_ft: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Floors</label>
              <select
                value={form.num_floors}
                onChange={(e) => setForm({ ...form, num_floors: Number(e.target.value) })}
                className="bw-input"
              >
                {[1, 2, 3, 4].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "Floor (G)" : `Floors (G+${n - 1})`}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Facing</label>
              <select
                value={form.orientation}
                onChange={(e) => setForm({ ...form, orientation: e.target.value })}
                className="bw-input"
              >
                <option value="north">North</option>
                <option value="east">East</option>
                <option value="south">South</option>
                <option value="west">West</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Bedrooms</label>
              <input
                type="number"
                min={1}
                max={12}
                required
                value={form.bedrooms}
                onChange={(e) => setForm({ ...form, bedrooms: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Bathrooms</label>
              <input
                type="number"
                min={1}
                max={12}
                required
                value={form.bathrooms}
                onChange={(e) => setForm({ ...form, bathrooms: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Kitchens</label>
              <input
                type="number"
                min={1}
                max={4}
                required
                value={form.kitchens}
                onChange={(e) => setForm({ ...form, kitchens: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Living Areas</label>
              <input
                type="number"
                min={1}
                max={4}
                required
                value={form.living_areas}
                onChange={(e) => setForm({ ...form, living_areas: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
          </div>

          <div className="flex flex-col gap-2 pt-2 sm:flex-row">
            <button type="submit" disabled={generating} className="bw-btn-primary flex-1">
              <Compass className="h-4 w-4" />
              {generating ? "Generating..." : "Generate Layout"}
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={(e) => void handleGenerate(e, true)}
              className="bw-btn-secondary"
            >
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Plan"}
            </button>
          </div>
        </form>

        {/* Visualization Panel */}
        <div className="bw-card p-6 lg:col-span-8">
          {activePlan ? (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-bold text-navy-900">{activePlan.title}</h2>
                    <Badge variant="orange">Preliminary Concept</Badge>
                  </div>
                  <p className="text-xs text-slate-500">
                    Plot {formatNumber(activePlan.plot_area_sqft)} sq ft • Est. Total Built-up{" "}
                    {formatNumber(activePlan.total_built_up_sqft)} sq ft • Coverage{" "}
                    {activePlan.layout_json.ground_coverage_pct.toFixed(1)}%
                  </p>
                </div>
              </div>

              <FloorPlanCanvas
                plotWidthFt={activePlan.plot_width_ft}
                plotLengthFt={activePlan.plot_length_ft}
                buildableWidthFt={activePlan.layout_json.buildable_width_ft}
                buildableLengthFt={activePlan.layout_json.buildable_length_ft}
                setbacksFt={activePlan.layout_json.setbacks_ft}
                orientation={activePlan.orientation}
                floors={activePlan.layout_json.floors}
              />

              {activePlan.layout_json.warnings && activePlan.layout_json.warnings.length > 0 && (
                <StatusAlert
                  type="warning"
                  message={activePlan.layout_json.warnings.join(" ")}
                />
              )}

              {/* Room Dimensions Table */}
              <div>
                <h3 className="mb-2.5 text-sm font-bold text-navy-900">Approximate Room Dimensions</h3>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {activePlan.layout_json.floors.flatMap((floor) =>
                    floor.rooms.map((room, idx) => (
                      <div
                        key={`${floor.floor_number}-${room.name}-${idx}`}
                        className="rounded-xl border border-slate-200 bg-slate-50/70 p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-navy-900">{room.name}</span>
                          <span className="text-[11px] font-semibold text-accent-600">{floor.label}</span>
                        </div>
                        <div className="mt-1 text-sm font-semibold text-slate-800">
                          {room.width_ft.toFixed(1)} ft × {room.length_ft.toFixed(1)} ft (
                          {room.area_sqft.toFixed(0)} sq ft)
                        </div>
                        <div className="mt-0.5 text-[11px] text-slate-500">{room.notes}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex h-80 flex-col items-center justify-center text-center text-sm text-slate-500">
              <Compass className="mb-3 h-10 w-10 text-slate-300" />
              <p className="font-medium text-slate-700">Enter your plot dimensions and click Generate Layout.</p>
              <p className="mt-1 text-xs">
                BuildWise AI will compute setbacks, floor distribution, and preliminary 2D room schematics.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Saved Plans */}
      <div className="bw-card p-6">
        <h2 className="mb-4 text-base font-bold text-navy-900">Saved House Plans</h2>
        {savedPlans.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {savedPlans.map((plan) => (
              <div
                key={plan.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 p-4 hover:border-accent-500/40"
              >
                <button
                  type="button"
                  onClick={() => setActivePlan(plan)}
                  className="text-left"
                >
                  <div className="text-sm font-bold text-navy-900">{plan.title}</div>
                  <div className="mt-0.5 text-xs text-slate-500">
                    {plan.plot_width_ft}×{plan.plot_length_ft} ft • {plan.num_floors}F • {plan.bedrooms} BHK
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">Saved {formatDate(plan.created_at)}</div>
                </button>
                {plan.id && (
                  <div className="flex items-center gap-1">
                    <Link
                      to={`/studio?planId=${plan.id}`}
                      className="rounded-lg p-2 text-accent-600 hover:bg-accent-50"
                      title="Open in 3D Construction Studio"
                    >
                      <Box className="h-4 w-4" />
                    </Link>
                    <button
                      type="button"
                      onClick={() => void handleDelete(plan.id!)}
                      className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      aria-label="Delete saved plan"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">No saved plans yet. Click "Save Plan" to keep a layout.</p>
        )}
      </div>
    </div>
  );
};
