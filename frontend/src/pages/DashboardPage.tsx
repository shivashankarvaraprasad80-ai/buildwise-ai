import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Bot,
  Box,
  Calculator,
  CheckCircle2,
  Compass,
  FolderKanban,
  HardHat,
  Layers,
  Plus,
  Trash2,
  TrendingUp,
  Wallet,
} from "lucide-react";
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
import { dashboardApi, projectsApi } from "../api/services";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type { DashboardSummary, Project, ProjectStatus, QualityTier } from "../types";
import { formatCurrency, formatDate, formatNumber, titleCase } from "../utils/formatters";

const CHART_COLORS = ["#0F172A", "#F97316", "#334155", "#0EA5E9", "#10B981"];

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const [newProject, setNewProject] = useState({
    name: "",
    location: "",
    plot_area_sqft: 1500,
    built_up_area_sqft: 1200,
    quality_tier: "standard" as QualityTier,
    estimated_budget: 2500000,
  });
  const [creating, setCreating] = useState(false);

  const loadDashboard = async () => {
    setLoading(true);
    setError(null);
    try {
      const [data, projList] = await Promise.all([dashboardApi.getSummary(), projectsApi.list()]);
      setSummary(data);
      setProjects(projList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDashboard();
  }, []);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await projectsApi.create({
        ...newProject,
        status: "in_progress",
        initialize_default_stages: true,
      });
      setShowCreateModal(false);
      setNewProject({
        name: "",
        location: "",
        plot_area_sqft: 1500,
        built_up_area_sqft: 1200,
        quality_tier: "standard",
        estimated_budget: 2500000,
      });
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create project.");
    } finally {
      setCreating(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading BuildWise AI command center..." />;

  const moduleCards = [
    {
      title: "Smart House Planner",
      desc: "Generate preliminary 2D room layouts & floor dimensions.",
      to: "/planner",
      icon: Compass,
    },
    {
      title: "3D Construction Studio",
      desc: "Inspect 3D site & building models and simulate 12 construction stages.",
      to: "/studio",
      icon: Box,
    },
    {
      title: "Cost Estimator",
      desc: "Calculate BOQ quantities with editable regional pricing & PDF export.",
      to: "/estimator",
      icon: Calculator,
    },
    {
      title: "Material Advisor",
      desc: "Compare construction materials by budget, durability & suitability.",
      to: "/materials",
      icon: Layers,
    },
    {
      title: "BuildWise AI Assistant",
      desc: "Ask construction engineering, budgeting & sequencing questions.",
      to: "/assistant",
      icon: Bot,
    },
    {
      title: "Construction Monitor",
      desc: "Track stages, tasks, milestones, expenses & site photographs.",
      to: "/monitoring",
      icon: HardHat,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Dashboard"
        subtitle="Portfolio overview of active builds, budgets, expenses, and site progress."
        actions={
          <button onClick={() => setShowCreateModal(true)} className="bw-btn-primary">
            <Plus className="h-4 w-4" />
            New Construction Project
          </button>
        }
      />

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="bw-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Active Projects
            </span>
            <div className="rounded-xl bg-navy-900 p-2 text-white">
              <FolderKanban className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold text-navy-900">
            {summary?.active_projects_count ?? 0}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Out of {summary?.total_projects_count ?? 0} total projects
          </div>
        </div>

        <div className="bw-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Estimated Budget
            </span>
            <div className="rounded-xl bg-accent-50 p-2 text-accent-600">
              <TrendingUp className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold text-navy-900">
            {formatCurrency(summary?.total_estimated_budget ?? 0)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Combined planned allocation</div>
        </div>

        <div className="bw-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Expenses
            </span>
            <div className="rounded-xl bg-slate-100 p-2 text-navy-800">
              <Wallet className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold text-navy-900">
            {formatCurrency(summary?.total_expenses ?? 0)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Recorded across site ledgers</div>
        </div>

        <div className="bw-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Avg. Completion
            </span>
            <div className="rounded-xl bg-emerald-50 p-2 text-emerald-600">
              <CheckCircle2 className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 text-3xl font-bold text-navy-900">
            {(summary?.overall_completion_pct ?? 0).toFixed(1)}%
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-accent-500 transition-all duration-500"
              style={{ width: `${Math.min(100, summary?.overall_completion_pct ?? 0)}%` }}
            />
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="bw-card p-6 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-navy-900">Budget vs. Recorded Expenses</h2>
              <p className="text-xs text-slate-500">Project-level financial tracking and completion</p>
            </div>
            <Badge variant="navy">Live Ledger</Badge>
          </div>
          {summary && summary.budget_vs_expense.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.budget_vs_expense}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="project_name" tick={{ fontSize: 12, fill: "#475569" }} />
                  <YAxis tick={{ fontSize: 12, fill: "#475569" }} />
                  <Tooltip formatter={(val: number) => formatCurrency(val)} />
                  <Bar dataKey="estimated_budget" name="Estimated Budget" fill="#0F172A" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="actual_expenses" name="Actual Expenses" fill="#F97316" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 text-center text-sm text-slate-500">
              <p>Create your first construction project to visualize budget vs. expense analytics.</p>
              <button onClick={() => setShowCreateModal(true)} className="bw-btn-secondary mt-3">
                <Plus className="h-4 w-4" /> Create Project
              </button>
            </div>
          )}
        </div>

        <div className="bw-card p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-navy-900">Expense Distribution</h2>
            <p className="text-xs text-slate-500">Spend breakdown by category</p>
          </div>
          {summary && summary.expense_by_category.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={summary.expense_by_category}
                    dataKey="amount"
                    nameKey="category"
                    innerRadius={52}
                    outerRadius={88}
                    paddingAngle={4}
                  >
                    {summary.expense_by_category.map((entry, idx) => (
                      <Cell key={entry.category} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val: number) => formatCurrency(val)} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center rounded-xl border border-dashed border-slate-200 px-4 text-center text-sm text-slate-500">
              No recorded expenses yet. Add expenses in Site Monitoring.
            </div>
          )}
        </div>
      </div>

      {/* Quick Access Modules + Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          <h2 className="text-base font-bold text-navy-900">Quick Access to Core Modules</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {moduleCards.map(({ title, desc, to, icon: Icon }) => (
              <Link
                key={to}
                to={to}
                className="bw-card group flex items-start gap-4 p-5 hover:border-accent-500/50 hover:shadow-md"
              >
                <div className="rounded-xl bg-navy-900 p-3 text-white transition group-hover:bg-accent-500">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-navy-900 group-hover:text-accent-600">{title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">{desc}</p>
                </div>
              </Link>
            ))}
          </div>
        </div>

        <div className="bw-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Activity className="h-4 w-4 text-accent-500" />
            <h2 className="text-base font-bold text-navy-900">Recent Activities</h2>
          </div>
          {summary && summary.recent_activities.length > 0 ? (
            <ul className="space-y-3.5">
              {summary.recent_activities.map((item) => (
                <li key={item.id} className="border-l-2 border-accent-500/40 pl-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-navy-900">{item.title}</span>
                    <span className="text-[11px] text-slate-400">{formatDate(item.timestamp)}</span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">{item.subtitle}</p>
                  <span className="mt-1 inline-block text-[10px] font-semibold uppercase tracking-wide text-accent-600">
                    {titleCase(item.kind)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">
              Activity updates appear automatically as you generate plans, save estimates, and track site work.
            </p>
          )}
        </div>
      </div>

      {/* Project Portfolio Management */}
      <div className="bw-card p-6">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-navy-900">Your Construction Projects</h2>
            <p className="text-xs text-slate-500">Update project status or open in Site Monitoring</p>
          </div>
          <Badge variant="slate">{projects.length} Total</Badge>
        </div>
        {projects.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2.5 pr-4 font-semibold">Project</th>
                  <th className="py-2.5 pr-4 font-semibold">Location</th>
                  <th className="py-2.5 pr-4 font-semibold">Built-up</th>
                  <th className="py-2.5 pr-4 font-semibold">Tier</th>
                  <th className="py-2.5 pr-4 font-semibold">Budget</th>
                  <th className="py-2.5 pr-4 font-semibold">Status</th>
                  <th className="py-2.5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {projects.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3 pr-4 font-bold text-navy-900">{p.name}</td>
                    <td className="py-3 pr-4 text-slate-600">{p.location || "—"}</td>
                    <td className="py-3 pr-4 text-slate-600">{formatNumber(p.built_up_area_sqft)} sq ft</td>
                    <td className="py-3 pr-4 capitalize text-slate-700">{p.quality_tier}</td>
                    <td className="py-3 pr-4 font-semibold text-navy-900">{formatCurrency(p.estimated_budget)}</td>
                    <td className="py-3 pr-4">
                      <select
                        value={p.status}
                        onChange={async (e) => {
                          await projectsApi.update(p.id, { status: e.target.value as ProjectStatus });
                          await loadDashboard();
                        }}
                        className="bw-input w-36 py-1 text-xs"
                      >
                        <option value="planning">Planning</option>
                        <option value="in_progress">In Progress</option>
                        <option value="on_hold">On Hold</option>
                        <option value="completed">Completed</option>
                      </select>
                    </td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        onClick={async () => {
                          await projectsApi.remove(p.id);
                          await loadDashboard();
                        }}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        title="Delete project"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
            <p className="text-sm font-medium text-navy-900">No construction projects created yet.</p>
            <p className="mt-1 text-xs text-slate-500">
              Your workspace is private and ready. Create your first construction project to track budgets, house plans, materials, 3D views, and site progress.
            </p>
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="bw-btn-primary mt-4 text-xs"
            >
              <Plus className="h-3.5 w-3.5" />
              Create Your First Project
            </button>
          </div>
        )}
      </div>

      {/* Create Project Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
            <h2 className="text-lg font-bold text-navy-900">Create New Construction Project</h2>
            <p className="mt-1 text-xs text-slate-500">
              Automatically initializes standard residential construction stages for monitoring.
            </p>
            <form onSubmit={handleCreateProject} className="mt-5 space-y-4">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Project Name</label>
                <input
                  required
                  value={newProject.name}
                  onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
                  className="bw-input"
                  placeholder="e.g., Greenview Duplex Residence"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Location</label>
                  <input
                    required
                    value={newProject.location}
                    onChange={(e) => setNewProject({ ...newProject, location: e.target.value })}
                    className="bw-input"
                    placeholder="Bengaluru, KA"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Quality Tier</label>
                  <select
                    value={newProject.quality_tier}
                    onChange={(e) =>
                      setNewProject({ ...newProject, quality_tier: e.target.value as QualityTier })
                    }
                    className="bw-input"
                  >
                    <option value="basic">Basic</option>
                    <option value="standard">Standard</option>
                    <option value="premium">Premium</option>
                  </select>
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Plot Area (sq ft)</label>
                  <input
                    type="number"
                    min={200}
                    required
                    value={newProject.plot_area_sqft}
                    onChange={(e) =>
                      setNewProject({ ...newProject, plot_area_sqft: Number(e.target.value) })
                    }
                    className="bw-input"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Built-up (sq ft)</label>
                  <input
                    type="number"
                    min={200}
                    required
                    value={newProject.built_up_area_sqft}
                    onChange={(e) =>
                      setNewProject({ ...newProject, built_up_area_sqft: Number(e.target.value) })
                    }
                    className="bw-input"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Est. Budget</label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={newProject.estimated_budget}
                    onChange={(e) =>
                      setNewProject({ ...newProject, estimated_budget: Number(e.target.value) })
                    }
                    className="bw-input"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="bw-btn-secondary"
                >
                  Cancel
                </button>
                <button type="submit" disabled={creating} className="bw-btn-primary">
                  {creating ? "Creating..." : "Create Project"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
