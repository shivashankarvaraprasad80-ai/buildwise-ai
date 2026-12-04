import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Calculator, Download, Info, Layers, RotateCcw, Save, Trash2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { costEstimatesApi, housePlansApi, projectsApi } from "../api/services";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type {
  CostEstimateResult,
  HousePlanResult,
  PhaseBoqItem,
  Project,
  QualityTier,
  RegionalPreset,
} from "../types";
import { formatCurrency, formatDate, formatNumber } from "../utils/formatters";

const COLORS = ["#0F172A", "#F97316", "#0EA5E9", "#10B981", "#64748B", "#F59E0B", "#334155"];

export const CostEstimatorPage: React.FC = () => {
  const [presets, setPresets] = useState<RegionalPreset[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [housePlans, setHousePlans] = useState<HousePlanResult[]>([]);
  const [savedEstimates, setSavedEstimates] = useState<CostEstimateResult[]>([]);
  const [result, setResult] = useState<CostEstimateResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [form, setForm] = useState({
    title: "GreenVise — G+1 3 BHK Residential BOQ",
    project_id: "",
    plot_area_sqft: 1200,
    built_up_area_sqft: 1800,
    quality_tier: "standard" as QualityTier,
    region_label: "Hyderabad, Telangana (Editable Indicative Reference)",
    currency: "INR",
    target_budget: 2500000,
    unit_rates: {
      cement_per_bag: 395,
      steel_per_kg: 69,
      sand_per_cft: 62,
      aggregate_per_cft: 48,
      bricks_per_unit: 8.5,
      labour_per_sqft: 390,
      finishing_per_sqft: 325,
      finishing_multiplier: 1.0,
    },
    additional_expenses: {
      architectural_fees_pct: 3.0,
      permits_and_approvals_pct: 1.5,
      mep_and_utilities_pct: 0.0,
      contingency_pct: 5.0,
    },
  });

  const [qtyOverrides, setQtyOverrides] = useState<Record<string, number | undefined>>({});
  const [phaseOverrides, setPhaseOverrides] = useState<
    Record<string, { quantity?: number; unit_rate?: number; labour_cost?: number }>
  >({});

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [presetList, projList, planList, estList] = await Promise.all([
          costEstimatesApi.presets(),
          projectsApi.list(),
          housePlansApi.list(),
          costEstimatesApi.list(),
        ]);
        setPresets(presetList);
        setProjects(projList);
        setHousePlans(planList);
        setSavedEstimates(estList);

        const greenVise = projList.find((p) => p.name.toLowerCase() === "greenvise") ?? projList[0];
        if (presetList.length > 0) {
          const p0 = presetList[0];
          setForm((prev) => ({
            ...prev,
            project_id: greenVise?.id ?? prev.project_id,
            target_budget: greenVise?.estimated_budget || prev.target_budget,
            region_label: p0.region_label,
            currency: p0.currency,
            unit_rates: {
              ...prev.unit_rates,
              ...p0.unit_rates,
              finishing_per_sqft: p0.unit_rates.finishing_per_sqft ?? prev.unit_rates.finishing_per_sqft,
            },
          }));
        }
        if (estList.length > 0) setResult(estList[0]);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to initialize cost estimator.");
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  const runCalculation = async (
    save = false,
    nextQtyOverrides = qtyOverrides,
    nextPhaseOverrides = phaseOverrides
  ) => {
    setCalculating(true);
    setError(null);
    setSuccess(null);
    try {
      const phaseOverrideList = Object.entries(nextPhaseOverrides).map(([phase, vals]) => ({
        phase,
        ...vals,
      }));
      const data = await costEstimatesApi.calculate({
        ...form,
        project_id: form.project_id || null,
        quantity_overrides: Object.keys(nextQtyOverrides).length > 0 ? nextQtyOverrides : undefined,
        phase_overrides: phaseOverrideList.length > 0 ? phaseOverrideList : undefined,
        save,
      });
      setResult(data);
      if (save) {
        setSuccess("Cost estimate saved to PostgreSQL.");
        setSavedEstimates(await costEstimatesApi.list());
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to calculate estimate.");
    } finally {
      setCalculating(false);
    }
  };

  const handlePresetSelect = (regionKey: string) => {
    const found = presets.find((p) => p.region_key === regionKey);
    if (!found) return;
    setForm((prev) => ({
      ...prev,
      region_label: found.region_label,
      currency: found.currency,
      unit_rates: {
        ...prev.unit_rates,
        ...found.unit_rates,
        finishing_per_sqft: found.unit_rates.finishing_per_sqft ?? 455,
      },
    }));
  };

  const handleProjectSelect = (projectId: string) => {
    const proj = projects.find((p) => p.id === projectId);
    setForm((prev) => ({
      ...prev,
      project_id: projectId,
      plot_area_sqft: proj?.plot_area_sqft || prev.plot_area_sqft,
      built_up_area_sqft: proj?.built_up_area_sqft || prev.built_up_area_sqft,
      target_budget: proj?.estimated_budget || prev.target_budget,
    }));
  };

  const handleImportHousePlan = (planId: string) => {
    const plan = housePlans.find((p) => p.id === planId);
    if (!plan) return;
    setForm((prev) => ({
      ...prev,
      title: `${plan.title} — BOQ Estimate`,
      project_id: plan.project_id || prev.project_id,
      plot_area_sqft: plan.plot_area_sqft || prev.plot_area_sqft,
      built_up_area_sqft: plan.total_built_up_sqft || prev.built_up_area_sqft,
    }));
    setSuccess(`Imported plot & built-up area from Smart House Plan "${plan.title}".`);
  };

  const handleDownloadPdf = async (est: CostEstimateResult) => {
    if (!est.id) {
      setError("Please save the estimate before downloading the PDF report.");
      return;
    }
    try {
      await costEstimatesApi.downloadPdf(est.id, est.title);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download PDF.");
    }
  };

  const updatePhaseField = (
    ph: PhaseBoqItem,
    field: "quantity" | "unit_rate" | "labour_cost",
    val: number
  ) => {
    setPhaseOverrides((prev) => ({
      ...prev,
      [ph.phase]: {
        ...(prev[ph.phase] ?? {}),
        [field]: val,
      },
    }));
  };

  if (loading) return <LoadingSpinner label="Loading Cost Estimation Engine..." />;

  const budgetCmp = result?.breakdown_json.budget_comparison;
  const phaseBoq = result?.breakdown_json.phase_boq ?? [];
  const otherMats = result?.quantities_json.other_materials;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Construction Cost Estimator"
        badge="10-Phase BOQ Engine"
        subtitle="Configurable quantities, Hyderabad & regional unit prices, budget comparison, and PDF export."
        actions={
          result && (
            <Link
              to={`/materials?projectId=${form.project_id}&area=${result.built_up_area_sqft}&tier=${result.quality_tier}`}
              className="bw-btn-secondary"
            >
              <Layers className="h-4 w-4 text-accent-500" />
              Open in Material Advisor
            </Link>
          )
        }
      />

      <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        <div>
          <span className="font-bold">Indicative Planning & Engineering Notice:</span> Preloaded rates are editable
          sample reference figures—not verified vendor quotations. Conceptual thumb-rule quantities must be
          verified against structural drawings and local contractor quotes by qualified professionals before construction.
        </div>
      </div>

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {success && <StatusAlert type="success" message={success} onDismiss={() => setSuccess(null)} />}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Input Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void runCalculation(false);
          }}
          className="bw-card space-y-4 p-6 lg:col-span-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-navy-900">Project Parameters & Unit Rates</h2>
            {(Object.keys(qtyOverrides).length > 0 || Object.keys(phaseOverrides).length > 0) && (
              <button
                type="button"
                onClick={() => {
                  setQtyOverrides({});
                  setPhaseOverrides({});
                  void runCalculation(false, {}, {});
                }}
                className="inline-flex items-center gap-1 text-xs font-semibold text-accent-600 hover:underline"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset Overrides
              </button>
            )}
          </div>

          {housePlans.length > 0 && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Import from Smart House Planner
              </label>
              <select
                defaultValue=""
                onChange={(e) => handleImportHousePlan(e.target.value)}
                className="bw-input"
              >
                <option value="">Select saved house plan...</option>
                {housePlans.map((pl) => (
                  <option key={pl.id} value={pl.id}>
                    {pl.title} ({pl.total_built_up_sqft} sq ft)
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Estimate Title</label>
            <input
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="bw-input"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Link Project</label>
              <select
                value={form.project_id}
                onChange={(e) => handleProjectSelect(e.target.value)}
                className="bw-input"
              >
                <option value="">Standalone Estimate</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.location || "Project"})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Quality Tier</label>
              <select
                value={form.quality_tier}
                onChange={(e) => setForm({ ...form, quality_tier: e.target.value as QualityTier })}
                className="bw-input"
              >
                <option value="basic">Basic</option>
                <option value="standard">Standard</option>
                <option value="premium">Premium</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2.5">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Plot (sq ft)</label>
              <input
                type="number"
                min={200}
                required
                value={form.plot_area_sqft}
                onChange={(e) => setForm({ ...form, plot_area_sqft: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Built-up (sq ft)</label>
              <input
                type="number"
                min={200}
                required
                value={form.built_up_area_sqft}
                onChange={(e) => setForm({ ...form, built_up_area_sqft: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Target Budget</label>
              <input
                type="number"
                min={0}
                value={form.target_budget}
                onChange={(e) => setForm({ ...form, target_budget: Number(e.target.value) })}
                className="bw-input"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Regional Baseline Preset</label>
            <select
              onChange={(e) => handlePresetSelect(e.target.value)}
              className="bw-input"
              defaultValue={presets[0]?.region_key}
            >
              {presets.map((p) => (
                <option key={p.region_key} value={p.region_key}>
                  {p.region_label} ({p.currency})
                </option>
              ))}
            </select>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <div className="mb-2.5 text-xs font-bold uppercase tracking-wide text-navy-900">
              Editable Unit Rates ({form.currency})
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              {[
                { key: "cement_per_bag", label: "Cement / Bag (50kg)" },
                { key: "steel_per_kg", label: "Steel / kg" },
                { key: "sand_per_cft", label: "Sand / cft" },
                { key: "aggregate_per_cft", label: "Aggregate / cft" },
                { key: "bricks_per_unit", label: "Bricks / unit" },
                { key: "labour_per_sqft", label: "Labour / sq ft" },
                { key: "finishing_per_sqft", label: "Other Materials / sq ft" },
              ].map(({ key, label }) => (
                <div key={key}>
                  <label className="mb-0.5 block text-[11px] font-medium text-slate-600">{label}</label>
                  <input
                    type="number"
                    step="0.5"
                    min={0}
                    value={form.unit_rates[key as keyof typeof form.unit_rates]}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        unit_rates: { ...form.unit_rates, [key]: Number(e.target.value) },
                      })
                    }
                    className="bw-input py-1.5 text-xs"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <div className="mb-2.5 text-xs font-bold uppercase tracking-wide text-navy-900">
              Additional Expenses (% of Subtotal)
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              {[
                { key: "architectural_fees_pct", label: "Architecture / Design %" },
                { key: "permits_and_approvals_pct", label: "Permits & Approvals %" },
                { key: "mep_and_utilities_pct", label: "Extra Utility Fixtures %" },
                { key: "contingency_pct", label: "Contingency %" },
              ].map(({ key, label }) => (
                <div key={key}>
                  <label className="mb-0.5 block text-[11px] font-medium text-slate-600">{label}</label>
                  <input
                    type="number"
                    step="0.5"
                    min={0}
                    max={40}
                    value={form.additional_expenses[key as keyof typeof form.additional_expenses]}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        additional_expenses: {
                          ...form.additional_expenses,
                          [key]: Number(e.target.value),
                        },
                      })
                    }
                    className="bw-input py-1.5 text-xs"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-2 pt-1 sm:flex-row">
            <button type="submit" disabled={calculating} className="bw-btn-primary flex-1">
              <Calculator className="h-4 w-4" />
              {calculating ? "Calculating..." : "Calculate BOQ"}
            </button>
            <button
              type="button"
              disabled={calculating}
              onClick={() => void runCalculation(true)}
              className="bw-btn-secondary"
            >
              <Save className="h-4 w-4" />
              Save to Project
            </button>
          </div>
        </form>

        {/* Results Panel */}
        <div className="space-y-6 lg:col-span-7">
          {result ? (
            <>
              <div className="bw-card p-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <Badge variant="navy">{result.quality_tier.toUpperCase()} QUALITY</Badge>
                    <h2 className="mt-2 text-lg font-bold text-navy-900">{result.title}</h2>
                    <p className="text-xs text-slate-500">
                      {result.region_label} • Built-up {formatNumber(result.built_up_area_sqft)} sq ft
                    </p>
                  </div>
                  {result.id ? (
                    <button
                      type="button"
                      onClick={() => void handleDownloadPdf(result)}
                      className="bw-btn-primary"
                    >
                      <Download className="h-4 w-4" />
                      Download PDF
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void runCalculation(true)}
                      className="bw-btn-secondary"
                    >
                      <Save className="h-4 w-4" />
                      Save to Export PDF
                    </button>
                  )}
                </div>

                {/* KPI Strip */}
                <div className="mt-5 grid gap-3 sm:grid-cols-4">
                  <div className="rounded-xl bg-navy-900 p-4 text-white">
                    <div className="text-[11px] uppercase tracking-wider text-slate-300">Total Cost</div>
                    <div className="mt-1 text-lg font-bold">
                      {formatCurrency(result.total_cost, result.currency)}
                    </div>
                    <div className="mt-0.5 text-[11px] text-accent-400">
                      {formatCurrency(result.breakdown_json.cost_per_sqft, result.currency)}/sq ft
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-4">
                    <div className="text-[11px] font-semibold uppercase text-slate-500">Materials</div>
                    <div className="mt-1 text-base font-bold text-navy-900">
                      {formatCurrency(result.material_cost, result.currency)}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-4">
                    <div className="text-[11px] font-semibold uppercase text-slate-500">Labour</div>
                    <div className="mt-1 text-base font-bold text-navy-900">
                      {formatCurrency(result.labour_cost, result.currency)}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-4">
                    <div className="text-[11px] font-semibold uppercase text-slate-500">
                      Design & Contingency
                    </div>
                    <div className="mt-1 text-base font-bold text-navy-900">
                      {formatCurrency(result.additional_cost, result.currency)}
                    </div>
                  </div>
                </div>

                {/* Budget Comparison */}
                {budgetCmp && (
                  <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-bold text-navy-900">
                        Budget Utilization vs. Target ({formatCurrency(budgetCmp.target_budget, result.currency)})
                      </span>
                      <Badge variant={budgetCmp.status === "within_budget" ? "emerald" : "red"}>
                        {budgetCmp.utilization_pct.toFixed(1)}% •{" "}
                        {budgetCmp.status === "within_budget"
                          ? `${formatCurrency(Math.abs(budgetCmp.variance), result.currency)} Under Budget`
                          : `${formatCurrency(Math.abs(budgetCmp.variance), result.currency)} Over Budget`}
                      </Badge>
                    </div>
                    <div className="mt-2.5 h-3 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full transition-all ${
                          budgetCmp.status === "within_budget" ? "bg-emerald-500" : "bg-red-500"
                        }`}
                        style={{ width: `${Math.min(100, budgetCmp.utilization_pct)}%` }}
                      />
                    </div>
                  </div>
                )}

                {/* Editable Bulk Material Quantities */}
                <div className="mt-5">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Core Material Quantities (Editable)
                    </h3>
                    <span className="text-[11px] text-slate-400">Edit & click Calculate BOQ</span>
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
                    {[
                      { key: "cement_bags", label: "Cement (bags)", val: result.quantities_json.cement_bags },
                      { key: "steel_kg", label: "Steel (kg)", val: result.quantities_json.steel_kg },
                      { key: "sand_cft", label: "Sand (cft)", val: result.quantities_json.sand_cft },
                      { key: "aggregate_cft", label: "Aggregate (cft)", val: result.quantities_json.aggregate_cft },
                      { key: "bricks_count", label: "Bricks (nos)", val: result.quantities_json.bricks_count },
                    ].map((q) => (
                      <div key={q.key} className="rounded-xl bg-slate-50 p-2.5">
                        <label className="block text-[11px] font-medium text-slate-500">{q.label}</label>
                        <input
                          type="number"
                          min={0}
                          value={qtyOverrides[q.key] ?? q.val}
                          onChange={(e) =>
                            setQtyOverrides((prev) => ({
                              ...prev,
                              [q.key]: Number(e.target.value),
                            }))
                          }
                          className="bw-input mt-1 py-1 text-center text-xs font-bold text-navy-900"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                {/* Other Materials */}
                {otherMats && (
                  <div className="mt-4">
                    <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                      Other Materials & Fixtures (Indicative)
                    </h3>
                    <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Flooring Tiles: <strong>{formatNumber(otherMats.flooring_tiles_sqft)} sq ft</strong>
                      </div>
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Wall Putty: <strong>{formatNumber(otherMats.wall_putty_kg)} kg</strong>
                      </div>
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Paint: <strong>{formatNumber(otherMats.paint_liters)} L</strong>
                      </div>
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Electrical Points: <strong>{formatNumber(otherMats.electrical_points)} pts</strong>
                      </div>
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Plumbing Fixtures: <strong>{formatNumber(otherMats.plumbing_fixtures)} nos</strong>
                      </div>
                      <div className="rounded-lg border border-slate-200 px-3 py-2">
                        Waterproofing: <strong>{formatNumber(otherMats.waterproofing_kg)} kg</strong>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* 10-Phase BOQ Chart & Editable Table */}
              {phaseBoq.length > 0 && (
                <div className="bw-card p-6">
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-navy-900">10-Phase Bill of Quantities (BOQ)</h3>
                      <p className="text-xs text-slate-500">
                        Edit phase quantity, material unit rate, or labour cost and recalculate
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void runCalculation(false)}
                      disabled={calculating}
                      className="bw-btn-secondary py-1.5 text-xs"
                    >
                      <Calculator className="h-3.5 w-3.5" /> Apply BOQ Edits
                    </button>
                  </div>

                  <div className="mb-6 h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={phaseBoq}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="phase" tick={{ fontSize: 10, fill: "#475569" }} />
                        <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                        <Tooltip formatter={(val: number) => formatCurrency(val, result.currency)} />
                        <Bar dataKey="material_cost" name="Materials" stackId="a" fill="#0F172A" />
                        <Bar dataKey="labour_cost" name="Labour" stackId="a" fill="#F97316" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="pb-2 pr-2 font-semibold">Phase</th>
                          <th className="pb-2 pr-2 font-semibold">Qty</th>
                          <th className="pb-2 pr-2 font-semibold">Unit Rate</th>
                          <th className="pb-2 pr-2 font-semibold">Labour</th>
                          <th className="pb-2 text-right font-semibold">Subtotal</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {phaseBoq.map((ph) => (
                          <tr key={ph.phase}>
                            <td className="py-2 pr-2">
                              <div className="font-bold text-navy-900">{ph.phase}</div>
                              <div className="max-w-[200px] truncate text-[10px] text-slate-400">
                                {ph.primary_materials}
                              </div>
                            </td>
                            <td className="py-2 pr-2">
                              <div className="flex items-center gap-1">
                                <input
                                  type="number"
                                  min={0}
                                  value={phaseOverrides[ph.phase]?.quantity ?? ph.quantity}
                                  onChange={(e) =>
                                    updatePhaseField(ph, "quantity", Number(e.target.value))
                                  }
                                  className="bw-input w-20 py-1 text-xs"
                                />
                                <span className="text-[10px] text-slate-400">{ph.unit}</span>
                              </div>
                            </td>
                            <td className="py-2 pr-2">
                              <input
                                type="number"
                                min={0}
                                value={phaseOverrides[ph.phase]?.unit_rate ?? ph.unit_rate}
                                onChange={(e) =>
                                  updatePhaseField(ph, "unit_rate", Number(e.target.value))
                                }
                                className="bw-input w-24 py-1 text-xs"
                              />
                            </td>
                            <td className="py-2 pr-2">
                              <input
                                type="number"
                                min={0}
                                value={phaseOverrides[ph.phase]?.labour_cost ?? ph.labour_cost}
                                onChange={(e) =>
                                  updatePhaseField(ph, "labour_cost", Number(e.target.value))
                                }
                                className="bw-input w-24 py-1 text-xs"
                              />
                            </td>
                            <td className="py-2 text-right font-bold text-navy-900">
                              {formatCurrency(ph.total_cost, result.currency)}
                              <div className="text-[10px] font-normal text-slate-400">
                                {ph.share_pct.toFixed(1)}%
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Overall Breakdown Chart & Assumptions */}
              <div className="bw-card p-6">
                <h3 className="mb-4 text-base font-bold text-navy-900">Material & Overhead Cost Share</h3>
                <div className="grid gap-6 md:grid-cols-5">
                  <div className="h-56 md:col-span-2">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={result.breakdown_json.line_items}
                          dataKey="amount"
                          nameKey="item"
                          innerRadius={45}
                          outerRadius={78}
                          paddingAngle={3}
                        >
                          {result.breakdown_json.line_items.map((item, idx) => (
                            <Cell key={item.item} fill={COLORS[idx % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip formatter={(val: number) => formatCurrency(val, result.currency)} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="overflow-x-auto md:col-span-3">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="pb-2 font-semibold">Line Item</th>
                          <th className="pb-2 font-semibold">Qty</th>
                          <th className="pb-2 text-right font-semibold">Amount</th>
                          <th className="pb-2 text-right font-semibold">%</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {result.breakdown_json.line_items.map((row) => (
                          <tr key={row.item}>
                            <td className="py-2 font-medium text-navy-900">{row.item}</td>
                            <td className="py-2 text-slate-500">
                              {formatNumber(row.quantity)} {row.unit}
                            </td>
                            <td className="py-2 text-right font-semibold text-navy-900">
                              {formatCurrency(row.amount, result.currency)}
                            </td>
                            <td className="py-2 text-right text-slate-500">{row.share_pct.toFixed(1)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50/80 p-4">
                  <div className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-navy-900">
                    <Info className="h-3.5 w-3.5 text-accent-500" />
                    Calculation Assumptions & Quantity Factors
                  </div>
                  <div className="grid gap-2 text-xs text-slate-600 sm:grid-cols-3">
                    {Object.entries(result.assumptions_json).map(([k, v]) => (
                      <div key={k}>
                        <span className="font-semibold text-slate-700">{k.replace(/_/g, " ")}:</span>{" "}
                        <span>{String(v)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div className="bw-card flex h-96 flex-col items-center justify-center p-6 text-center text-slate-500">
              <Calculator className="mb-3 h-10 w-10 text-slate-300" />
              <p className="text-sm font-medium text-slate-700">
                Configure your area, quality tier, and regional rates to generate a 10-phase BOQ breakdown.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Saved Estimates */}
      <div className="bw-card p-6">
        <h2 className="mb-4 text-base font-bold text-navy-900">Saved Cost Estimates</h2>
        {savedEstimates.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {savedEstimates.map((est) => (
              <div
                key={est.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 p-4"
              >
                <button type="button" onClick={() => setResult(est)} className="text-left">
                  <div className="text-sm font-bold text-navy-900">{est.title}</div>
                  <div className="mt-0.5 text-xs text-slate-500">
                    {formatCurrency(est.total_cost, est.currency)} • {est.quality_tier}
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">{formatDate(est.created_at)}</div>
                </button>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => void handleDownloadPdf(est)}
                    className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
                    title="Download PDF"
                  >
                    <Download className="h-4 w-4" />
                  </button>
                  {est.id && (
                    <button
                      type="button"
                      onClick={async () => {
                        await costEstimatesApi.remove(est.id!);
                        setSavedEstimates((prev) => prev.filter((x) => x.id !== est.id));
                      }}
                      className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      title="Delete Estimate"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">No saved estimates yet.</p>
        )}
      </div>
    </div>
  );
};
