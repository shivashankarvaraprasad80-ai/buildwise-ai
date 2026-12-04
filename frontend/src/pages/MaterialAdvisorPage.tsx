import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, Layers, Scale, Sparkles, ThumbsDown, ThumbsUp, Trash2 } from "lucide-react";
import { materialsApi, projectsApi } from "../api/services";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type { MaterialRecommendationItem, Project, QualityTier } from "../types";
import { formatCurrency, formatNumber, titleCase } from "../utils/formatters";

const CATEGORIES = [
  { key: "cement", label: "Cement" },
  { key: "steel", label: "Reinforcement Steel" },
  { key: "walling", label: "Masonry / Walling" },
  { key: "flooring", label: "Flooring" },
  { key: "roofing", label: "Waterproofing & Roofing" },
  { key: "plumbing_electrical", label: "MEP (Plumbing & Electrical)" },
];

export const MaterialAdvisorPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [recommendations, setRecommendations] = useState<MaterialRecommendationItem[]>([]);
  const [comparisonItems, setComparisonItems] = useState<MaterialRecommendationItem[]>([]);
  const [compareCategory, setCompareCategory] = useState("cement");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [form, setForm] = useState({
    project_id: searchParams.get("projectId") ?? "",
    budget_tier: (searchParams.get("tier") as QualityTier) || ("standard" as QualityTier),
    built_up_area_sqft: Number(searchParams.get("area")) || 1500,
    climate_zone: "moderate",
    priority: "durability" as "durability" | "cost" | "eco",
  });

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [projList, savedList] = await Promise.all([projectsApi.list(), materialsApi.list()]);
        setProjects(projList);
        setRecommendations(savedList);
        const comp = await materialsApi.compare({ category: "cement", built_up_area_sqft: 1500 });
        setComparisonItems(comp.tiers);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load material advisor.");
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  const handleRecommend = async (e: React.FormEvent, save = true) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await materialsApi.recommend({
        ...form,
        project_id: form.project_id || null,
        save,
      });
      setRecommendations(res.items);
      if (save) setSuccess("Tailored material recommendations generated and saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate recommendations.");
    } finally {
      setRunning(false);
    }
  };

  const handleCompare = async (category: string) => {
    setCompareCategory(category);
    setComparing(true);
    try {
      const res = await materialsApi.compare({
        category,
        built_up_area_sqft: form.built_up_area_sqft,
      });
      setComparisonItems(res.tiers);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  const handleToggleSelect = async (item: MaterialRecommendationItem) => {
    if (!item.id) return;
    try {
      const updated = await materialsApi.toggleSelect(item.id, !item.is_selected);
      setRecommendations((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update selection.");
    }
  };

  if (loading) return <LoadingSpinner label="Loading Material Recommendation Engine..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Material Recommendation System"
        badge="Multi-Criteria Advisor"
        subtitle="Select optimal materials by budget tier, climate, quantities, and trade-off comparisons."
      />

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {success && <StatusAlert type="success" message={success} onDismiss={() => setSuccess(null)} />}

      {/* Recommendation Generator */}
      <form onSubmit={(e) => void handleRecommend(e, true)} className="bw-card p-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Project (Optional)</label>
            <select
              value={form.project_id}
              onChange={(e) => setForm({ ...form, project_id: e.target.value })}
              className="bw-input"
            >
              <option value="">All / General</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Budget Tier</label>
            <select
              value={form.budget_tier}
              onChange={(e) => setForm({ ...form, budget_tier: e.target.value as QualityTier })}
              className="bw-input"
            >
              <option value="basic">Basic</option>
              <option value="standard">Standard</option>
              <option value="premium">Premium</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Built-up Area (sq ft)</label>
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
            <label className="mb-1 block text-xs font-semibold text-slate-600">Climate Zone</label>
            <select
              value={form.climate_zone}
              onChange={(e) => setForm({ ...form, climate_zone: e.target.value })}
              className="bw-input"
            >
              <option value="moderate">Moderate</option>
              <option value="coastal_humid">Coastal / Humid</option>
              <option value="hot_dry">Hot & Dry</option>
              <option value="heavy_rain">Heavy Monsoon</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Priority</label>
            <select
              value={form.priority}
              onChange={(e) =>
                setForm({ ...form, priority: e.target.value as "durability" | "cost" | "eco" })
              }
              className="bw-input"
            >
              <option value="durability">Structural Durability</option>
              <option value="cost">Cost Efficiency</option>
              <option value="eco">Low Carbon / Eco</option>
            </select>
          </div>
          <div className="flex items-end">
            <button type="submit" disabled={running} className="bw-btn-primary w-full">
              <Sparkles className="h-4 w-4" />
              {running ? "Analyzing..." : "Recommend"}
            </button>
          </div>
        </div>
      </form>

      {/* Recommended Materials Grid */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {recommendations.map((item, idx) => (
          <div
            key={item.id ?? `${item.category}-${idx}`}
            className={`bw-card flex flex-col justify-between p-5 ${
              item.is_selected ? "ring-2 ring-accent-500" : ""
            }`}
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <Badge variant="navy">{titleCase(item.category)}</Badge>
                  <h3 className="mt-2 text-base font-bold text-navy-900">{item.material_name}</h3>
                  <p className="text-xs font-medium text-accent-600">{item.grade_or_spec}</p>
                </div>
                <div className="rounded-xl bg-slate-100 px-2.5 py-1 text-right">
                  <div className="text-[10px] font-semibold uppercase text-slate-500">Fit Score</div>
                  <div className="text-sm font-bold text-navy-900">{item.suitability_score}/100</div>
                </div>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-xs">
                <div>
                  <span className="text-slate-500">Est. Quantity</span>
                  <div className="font-bold text-navy-900">
                    {formatNumber(item.estimated_quantity)} {item.unit}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Unit Rate</span>
                  <div className="font-bold text-navy-900">
                    {formatCurrency(item.estimated_unit_cost)}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Est. Subtotal</span>
                  <div className="font-bold text-accent-600">
                    {formatCurrency(item.estimated_quantity * item.estimated_unit_cost)}
                  </div>
                </div>
              </div>

              <p className="mt-3 text-xs leading-relaxed text-slate-600">{item.recommendation_reason}</p>

              <div className="mt-3 space-y-2 text-xs">
                <div>
                  <div className="flex items-center gap-1 font-semibold text-emerald-700">
                    <ThumbsUp className="h-3.5 w-3.5" /> Advantages
                  </div>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600">
                    {item.pros_json.map((pro) => (
                      <li key={pro}>{pro}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="flex items-center gap-1 font-semibold text-amber-700">
                    <ThumbsDown className="h-3.5 w-3.5" /> Considerations
                  </div>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600">
                    {item.cons_json.map((con) => (
                      <li key={con}>{con}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>

            {item.id && (
              <div className="mt-4 flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void handleToggleSelect(item)}
                  className={`flex-1 ${
                    item.is_selected ? "bw-btn-primary" : "bw-btn-secondary"
                  }`}
                >
                  <Check className="h-4 w-4" />
                  {item.is_selected ? "Selected for Build" : "Select Material"}
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await materialsApi.remove(item.id!);
                    setRecommendations((prev) => prev.filter((x) => x.id !== item.id));
                  }}
                  className="rounded-xl border border-slate-200 p-2.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  title="Delete recommendation"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {recommendations.length === 0 && (
        <div className="bw-card flex flex-col items-center justify-center p-10 text-center text-slate-500">
          <Layers className="mb-2 h-8 w-8 text-slate-300" />
          <p className="text-sm font-medium">
            Click "Recommend" above to generate category-wise material specifications and quantities.
          </p>
        </div>
      )}

      {/* Side-by-Side Comparison Matrix */}
      <div className="bw-card p-6">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <Scale className="h-5 w-5 text-accent-500" />
            <div>
              <h2 className="text-base font-bold text-navy-900">Material Tier Comparison Matrix</h2>
              <p className="text-xs text-slate-500">Compare Basic vs. Standard vs. Premium side by side</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.key}
                type="button"
                onClick={() => void handleCompare(cat.key)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  compareCategory === cat.key
                    ? "bg-navy-900 text-white"
                    : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>
        </div>

        {comparing ? (
          <LoadingSpinner label="Comparing material tiers..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2.5 pr-4 font-semibold">Tier</th>
                  <th className="py-2.5 pr-4 font-semibold">Recommended Option</th>
                  <th className="py-2.5 pr-4 font-semibold">Grade / Spec</th>
                  <th className="py-2.5 pr-4 font-semibold">Est. Qty</th>
                  <th className="py-2.5 pr-4 font-semibold">Unit Rate</th>
                  <th className="py-2.5 pr-4 font-semibold">Pros</th>
                  <th className="py-2.5 font-semibold">Trade-offs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {comparisonItems.map((row) => (
                  <tr key={`${row.budget_tier}-${row.material_name}`}>
                    <td className="py-3 pr-4">
                      <Badge
                        variant={
                          row.budget_tier === "premium"
                            ? "orange"
                            : row.budget_tier === "standard"
                            ? "navy"
                            : "slate"
                        }
                      >
                        {row.budget_tier.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="py-3 pr-4 font-bold text-navy-900">{row.material_name}</td>
                    <td className="py-3 pr-4 text-slate-600">{row.grade_or_spec}</td>
                    <td className="py-3 pr-4 text-slate-700">
                      {formatNumber(row.estimated_quantity)} {row.unit}
                    </td>
                    <td className="py-3 pr-4 font-semibold text-navy-900">
                      {formatCurrency(row.estimated_unit_cost)}
                    </td>
                    <td className="py-3 pr-4 text-emerald-700">{row.pros_json.join(" • ")}</td>
                    <td className="py-3 text-amber-700">{row.cons_json.join(" • ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
