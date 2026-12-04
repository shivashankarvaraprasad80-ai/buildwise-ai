import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  CheckSquare,
  Download,
  Eye,
  Flag,
  HardHat,
  Plus,
  Sparkles,
  Square,
  Trash2,
  Upload,
  Wallet,
  X,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { monitoringApi, projectsApi } from "../api/services";
import { AuthenticatedPhoto } from "../components/monitoring/AuthenticatedPhoto";
import { PhotoAnalysisModal } from "../components/monitoring/PhotoAnalysisModal";
import { PhotoComparisonSection } from "../components/monitoring/PhotoComparisonSection";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type { MonitoringOverview, PhotoAnalysis, Project, UploadedPhotograph } from "../types";
import { formatCurrency, formatDate, titleCase } from "../utils/formatters";

export const MonitoringPage: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [overview, setOverview] = useState<MonitoringOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [taskForm, setTaskForm] = useState({ stage_id: "", title: "", is_milestone: false, due_date: "" });
  const [expenseForm, setExpenseForm] = useState({
    stage_id: "",
    category: "materials",
    vendor_name: "",
    description: "",
    amount: 0,
    expense_date: new Date().toISOString().slice(0, 10),
  });
  const [progressForm, setProgressForm] = useState({
    stage_id: "",
    completion_pct: 25,
    summary: "",
    blockers: "",
  });
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [photoFiles, setPhotoFiles] = useState<File[]>([]);
  const [photoCaption, setPhotoCaption] = useState("");
  const [photoLocation, setPhotoLocation] = useState("");
  const [photoStageId, setPhotoStageId] = useState("");
  const [photoDate, setPhotoDate] = useState(new Date().toISOString().slice(0, 10));
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [uploadProgressPct, setUploadProgressPct] = useState(0);
  const [analysingPhotoId, setAnalysingPhotoId] = useState<string | null>(null);
  const [activeAnalysisModal, setActiveAnalysisModal] = useState<{
    photo: UploadedPhotograph;
    analysis: PhotoAnalysis;
  } | null>(null);
  const [filterStageId, setFilterStageId] = useState("");
  const [filterDateFrom, setFilterDateFrom] = useState("");
  const [filterDateTo, setFilterDateTo] = useState("");
  const [filterAnalysisStatus, setFilterAnalysisStatus] = useState("");
  const [photoFeedback, setPhotoFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);
  const [previewPhoto, setPreviewPhoto] = useState<UploadedPhotograph | null>(null);
  const [newStageName, setNewStageName] = useState("");

  const photoPreviews = useMemo(
    () =>
      photoFiles.map((file) => ({
        file,
        url: URL.createObjectURL(file),
      })),
    [photoFiles]
  );

  useEffect(() => {
    return () => {
      photoPreviews.forEach((p) => URL.revokeObjectURL(p.url));
    };
  }, [photoPreviews]);

  const loadOverview = async (projectId: string) => {
    try {
      const data = await monitoringApi.overview(projectId);
      setOverview(data);
      if (data.stages.length > 0 && !taskForm.stage_id) {
        setTaskForm((prev) => ({ ...prev, stage_id: data.stages[0].id }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load monitoring data.");
    }
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const projList = await projectsApi.list();
        setProjects(projList);
        if (projList.length > 0) {
          setSelectedProjectId(projList[0].id);
          await loadOverview(projList[0].id);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load projects.");
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, []);

  const handleProjectChange = async (id: string) => {
    setSelectedProjectId(id);
    setPhotoStageId("");
    setPhotoFiles([]);
    setPhotoFeedback(null);
    setActiveAnalysisModal(null);
    setFilterStageId("");
    setFilterDateFrom("");
    setFilterDateTo("");
    setFilterAnalysisStatus("");
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (id) await loadOverview(id);
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId || !taskForm.stage_id) return;
    try {
      await monitoringApi.createTask(selectedProjectId, {
        ...taskForm,
        due_date: taskForm.due_date || null,
      });
      setTaskForm((prev) => ({ ...prev, title: "", is_milestone: false, due_date: "" }));
      await loadOverview(selectedProjectId);
      setSuccess("Task added to construction stage.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add task.");
    }
  };

  const handleCreateExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    try {
      await monitoringApi.createExpense(selectedProjectId, {
        ...expenseForm,
        stage_id: expenseForm.stage_id || null,
      });
      setExpenseForm((prev) => ({ ...prev, vendor_name: "", description: "", amount: 0 }));
      await loadOverview(selectedProjectId);
      setSuccess("Expense recorded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record expense.");
    }
  };

  const handleCreateProgress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId) return;
    try {
      await monitoringApi.createProgress(selectedProjectId, {
        ...progressForm,
        stage_id: progressForm.stage_id || null,
      });
      setProgressForm((prev) => ({ ...prev, summary: "", blockers: "" }));
      await loadOverview(selectedProjectId);
      setSuccess("Progress update logged.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not log progress.");
    }
  };

  const handleUploadPhoto = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setPhotoFeedback(null);

    const domFiles = fileInputRef.current?.files ? Array.from(fileInputRef.current.files) : [];
    const filesToUpload = photoFiles.length > 0 ? photoFiles : domFiles;

    if (!selectedProjectId) {
      const msg = "Please select a project before uploading a site photograph.";
      setPhotoFeedback({ type: "error", message: msg });
      setError(msg);
      return;
    }
    if (filesToUpload.length === 0) {
      const msg = "Please choose one or more PNG, JPEG, or WebP photographs to upload.";
      setPhotoFeedback({ type: "error", message: msg });
      setError(msg);
      return;
    }
    if (filesToUpload.length > 10) {
      const msg = "Please upload up to 10 photographs at a time.";
      setPhotoFeedback({ type: "error", message: msg });
      setError(msg);
      return;
    }

    const allowedMimeTypes = [
      "image/jpeg",
      "image/jpg",
      "image/pjpeg",
      "image/png",
      "image/x-png",
      "image/webp",
    ];

    for (const file of filesToUpload) {
      const fileType = (file.type || "").toLowerCase().trim();
      const hasSupportedExtension = /\.(jpe?g|jfif|png|webp)$/i.test(file.name);
      const isSupportedImage =
        allowedMimeTypes.includes(fileType) ||
        ((fileType === "" || fileType === "application/octet-stream") && hasSupportedExtension);

      if (!isSupportedImage) {
        const msg = `Unsupported file "${file.name}". Please upload PNG, JPEG, or WebP images only.`;
        setPhotoFeedback({ type: "error", message: msg });
        setError(msg);
        return;
      }
      if (file.size === 0 || file.size > 10 * 1024 * 1024) {
        const msg = `"${file.name}" must be between 1 byte and 10 MB.`;
        setPhotoFeedback({ type: "error", message: msg });
        setError(msg);
        return;
      }
    }

    setUploadingPhoto(true);
    setUploadProgressPct(25);
    try {
      if (filesToUpload.length === 1) {
        const formData = new FormData();
        formData.append("file", filesToUpload[0]);
        formData.append("caption", photoCaption.trim());
        formData.append("location_note", photoLocation.trim());
        if (photoStageId) formData.append("stage_id", photoStageId);
        if (photoDate) formData.append("taken_at", photoDate);
        setUploadProgressPct(60);
        await monitoringApi.uploadPhoto(selectedProjectId, formData);
      } else {
        const formData = new FormData();
        filesToUpload.forEach((file) => formData.append("files", file));
        formData.append("caption", photoCaption.trim());
        formData.append("location_note", photoLocation.trim());
        if (photoStageId) formData.append("stage_id", photoStageId);
        if (photoDate) formData.append("taken_at", photoDate);
        setUploadProgressPct(60);
        await monitoringApi.uploadPhotosBatch(selectedProjectId, formData);
      }

      setUploadProgressPct(90);
      setPhotoFiles([]);
      setPhotoCaption("");
      setPhotoLocation("");
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      await loadOverview(selectedProjectId);
      setUploadProgressPct(100);
      const okMsg =
        filesToUpload.length === 1
          ? "Photo uploaded successfully"
          : `${filesToUpload.length} photos uploaded successfully`;
      setPhotoFeedback({ type: "success", message: okMsg });
      setSuccess(okMsg);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to upload photograph.";
      setPhotoFeedback({ type: "error", message: msg });
      setError(msg);
    } finally {
      setUploadingPhoto(false);
      setTimeout(() => setUploadProgressPct(0), 600);
    }
  };

  const handleAnalysePhoto = async (photo: UploadedPhotograph) => {
    if (!selectedProjectId) return;
    setPhotoFeedback(null);
    setError(null);
    setAnalysingPhotoId(photo.id);
    try {
      const analysis = await monitoringApi.analysePhoto(photo.id);
      await loadOverview(selectedProjectId);
      setActiveAnalysisModal({ photo: { ...photo, latest_analysis: analysis }, analysis });
      setPhotoFeedback({
        type: "success",
        message: "AI visual analysis completed. Review and approve observations before updating stage progress.",
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "AI photo analysis failed.";
      setPhotoFeedback({ type: "error", message: msg });
      setError(msg);
    } finally {
      setAnalysingPhotoId(null);
    }
  };

  const handleReviewAnalysis = async (
    analysisId: string,
    payload: {
      decision: "approved" | "rejected";
      approved_stage_id?: string | null;
      approved_completion_pct?: number | null;
      engineer_notes?: string;
    }
  ) => {
    const updated = await monitoringApi.reviewPhotoAnalysis(analysisId, payload);
    if (selectedProjectId) {
      await loadOverview(selectedProjectId);
    }
    if (activeAnalysisModal) {
      setActiveAnalysisModal({
        photo: { ...activeAnalysisModal.photo, latest_analysis: updated },
        analysis: updated,
      });
    }
    setSuccess(
      payload.decision === "approved"
        ? "Engineer observation approved and saved."
        : "AI observation marked as rejected."
    );
  };

  const handleComparePhotos = async (earlierPhotoId: string, recentPhotoId: string) => {
    if (!selectedProjectId) return;
    await monitoringApi.comparePhotos(selectedProjectId, {
      earlier_photo_id: earlierPhotoId,
      recent_photo_id: recentPhotoId,
    });
    await loadOverview(selectedProjectId);
    setSuccess("Photo comparison generated and saved.");
  };

  const filteredPhotos = useMemo(() => {
    if (!overview) return [];
    return overview.photographs.filter((photo) => {
      if (filterStageId && photo.stage_id !== filterStageId) return false;
      const effDate = (photo.taken_at || photo.created_at).slice(0, 10);
      if (filterDateFrom && effDate < filterDateFrom) return false;
      if (filterDateTo && effDate > filterDateTo) return false;
      const statusVal = photo.latest_analysis?.approval_status;
      if (filterAnalysisStatus === "awaiting" && photo.latest_analysis) return false;
      if (filterAnalysisStatus === "analysed" && !photo.latest_analysis) return false;
      if (filterAnalysisStatus === "approved" && statusVal !== "approved") return false;
      if (filterAnalysisStatus === "rejected" && statusVal !== "rejected") return false;
      return true;
    });
  }, [overview, filterStageId, filterDateFrom, filterDateTo, filterAnalysisStatus]);

  if (loading) return <LoadingSpinner label="Loading Construction Monitoring..." />;

  if (projects.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Construction Monitoring"
          subtitle="Create a project from the Executive Dashboard to track stages, expenses, tasks, and site photos."
        />
        <div className="bw-card p-10 text-center text-sm text-slate-500">
          <HardHat className="mx-auto mb-3 h-10 w-10 text-slate-300" />
          No construction projects found yet. Create a project on the Dashboard first.
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Construction Monitoring"
        badge="AI Visual Inspection + Site Tracking"
        subtitle="Track stages, tasks, expenses, AI-analysed construction photographs, engineer approvals, and progress reports."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={selectedProjectId}
              onChange={(e) => void handleProjectChange(e.target.value)}
              className="bw-input w-64"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            {overview && (
              <button
                type="button"
                onClick={() =>
                  void monitoringApi.downloadReportPdf(overview.project.id, overview.project.name, {
                    date_from: filterDateFrom || undefined,
                    date_to: filterDateTo || undefined,
                    photo_ids:
                      filteredPhotos.length > 0 && filteredPhotos.length < overview.photographs.length
                        ? filteredPhotos.map((p) => p.id)
                        : undefined,
                  })
                }
                className="bw-btn-primary"
              >
                <Download className="h-4 w-4" />
                Generate Progress Report
              </button>
            )}
          </div>
        }
      />

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {success && <StatusAlert type="success" message={success} onDismiss={() => setSuccess(null)} />}

      {overview && (
        <>
          {/* KPI Summary */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="bw-card p-5">
              <div className="text-xs font-semibold uppercase text-slate-500">Overall Completion</div>
              <div className="mt-2 text-2xl font-bold text-navy-900">
                {overview.overall_completion_pct.toFixed(1)}%
              </div>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full bg-accent-500"
                  style={{ width: `${Math.min(100, overview.overall_completion_pct)}%` }}
                />
              </div>
            </div>
            <div className="bw-card p-5">
              <div className="text-xs font-semibold uppercase text-slate-500">Expenses vs. Budget</div>
              <div className="mt-2 text-2xl font-bold text-navy-900">
                {formatCurrency(overview.total_expenses)}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {overview.budget_utilization_pct.toFixed(1)}% of{" "}
                {formatCurrency(overview.project.estimated_budget)}
              </div>
            </div>
            <div className="bw-card p-5">
              <div className="text-xs font-semibold uppercase text-slate-500">Tasks Status</div>
              <div className="mt-2 text-2xl font-bold text-navy-900">
                {overview.completed_tasks_count} /{" "}
                {overview.completed_tasks_count + overview.pending_tasks_count}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {overview.pending_tasks_count} pending or active
              </div>
            </div>
            <div className="bw-card p-5">
              <div className="text-xs font-semibold uppercase text-slate-500">Site Photographs</div>
              <div className="mt-2 text-2xl font-bold text-navy-900">{overview.photographs.length}</div>
              <div className="mt-1 text-xs text-slate-500">User-uploaded inspection records</div>
            </div>
          </div>

          {/* Stage Progress Chart & Expense Breakdown */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="bw-card p-6 lg:col-span-4">
              <h2 className="mb-4 text-base font-bold text-navy-900">Stage Completion Chart</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={overview.stages}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#475569" }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip formatter={(val: number) => `${val}%`} />
                    <Bar dataKey="completion_pct" name="Completion %" fill="#F97316" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bw-card p-6 lg:col-span-3">
              <h2 className="mb-4 text-base font-bold text-navy-900">Expense Breakdown</h2>
              {overview.expenses.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={Object.entries(
                          overview.expenses.reduce<Record<string, number>>((acc, e) => {
                            acc[e.category] = (acc[e.category] ?? 0) + e.amount;
                            return acc;
                          }, {})
                        ).map(([category, amount]) => ({ category: titleCase(category), amount }))}
                        dataKey="amount"
                        nameKey="category"
                        innerRadius={42}
                        outerRadius={76}
                        paddingAngle={3}
                      >
                        {["#0F172A", "#F97316", "#0EA5E9", "#10B981", "#64748B"].map((c) => (
                          <Cell key={c} fill={c} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex h-64 items-center justify-center rounded-xl border border-dashed border-slate-200 px-3 text-center text-xs text-slate-500">
                  Record expenses below to view category split.
                </div>
              )}
            </div>

            <div className="bw-card p-6 lg:col-span-5">
              <div className="mb-4 flex items-center justify-between gap-2">
                <h2 className="text-base font-bold text-navy-900">Construction Stages</h2>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!selectedProjectId || !newStageName.trim()) return;
                    await monitoringApi.createStage(selectedProjectId, {
                      name: newStageName.trim(),
                      order_index: (overview.stages.length || 0) + 1,
                    });
                    setNewStageName("");
                    await loadOverview(selectedProjectId);
                    setSuccess("Custom stage added.");
                  }}
                  className="flex items-center gap-1.5"
                >
                  <input
                    value={newStageName}
                    onChange={(e) => setNewStageName(e.target.value)}
                    placeholder="Add stage..."
                    className="bw-input w-36 py-1.5 text-xs"
                  />
                  <button type="submit" className="bw-btn-secondary px-2.5 py-1.5 text-xs">
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </form>
              </div>
              <div className="space-y-3">
                {overview.stages.map((stage) => (
                  <div key={stage.id} className="rounded-xl border border-slate-200 p-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <span className="text-sm font-bold text-navy-900">
                          {stage.order_index}. {stage.name}
                        </span>
                        <div className="mt-0.5 text-xs text-slate-500">
                          Status: {titleCase(stage.status)}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={stage.completion_pct}
                          onChange={async (e) => {
                            const val = Math.min(100, Math.max(0, Number(e.target.value)));
                            await monitoringApi.updateStage(stage.id, {
                              completion_pct: val,
                              status: val === 100 ? "completed" : val > 0 ? "in_progress" : "not_started",
                            });
                            await loadOverview(selectedProjectId);
                          }}
                          className="bw-input w-20 py-1 text-center text-xs font-bold"
                        />
                        <span className="text-xs font-semibold text-slate-500">%</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Tasks/Milestones + Expense Ledger */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Tasks */}
            <div className="bw-card p-6">
              <h2 className="mb-4 text-base font-bold text-navy-900">Tasks & Milestones</h2>
              <form onSubmit={handleCreateTask} className="mb-4 grid gap-2 sm:grid-cols-12">
                <select
                  value={taskForm.stage_id}
                  onChange={(e) => setTaskForm({ ...taskForm, stage_id: e.target.value })}
                  className="bw-input sm:col-span-4"
                  required
                >
                  {overview.stages.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
                <input
                  required
                  placeholder="Task title..."
                  value={taskForm.title}
                  onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })}
                  className="bw-input sm:col-span-5"
                />
                <input
                  type="date"
                  value={taskForm.due_date}
                  onChange={(e) => setTaskForm({ ...taskForm, due_date: e.target.value })}
                  className="bw-input sm:col-span-3"
                />
                <label className="flex items-center gap-1.5 text-xs text-slate-600 sm:col-span-6">
                  <input
                    type="checkbox"
                    checked={taskForm.is_milestone}
                    onChange={(e) => setTaskForm({ ...taskForm, is_milestone: e.target.checked })}
                  />
                  Mark as Milestone
                </label>
                <div className="flex justify-end sm:col-span-6">
                  <button type="submit" className="bw-btn-primary py-2 text-xs">
                    <Plus className="h-3.5 w-3.5" /> Add Task
                  </button>
                </div>
              </form>

              <div className="max-h-72 space-y-2 overflow-y-auto">
                {overview.tasks.map((task) => (
                  <div
                    key={task.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5"
                  >
                    <button
                      type="button"
                      onClick={async () => {
                        await monitoringApi.updateTask(task.id, {
                          status: task.status === "completed" ? "pending" : "completed",
                        });
                        await loadOverview(selectedProjectId);
                      }}
                      className="flex items-center gap-2.5 text-left"
                    >
                      {task.status === "completed" ? (
                        <CheckSquare className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <Square className="h-4 w-4 text-slate-400" />
                      )}
                      <div>
                        <div
                          className={`text-xs font-semibold ${
                            task.status === "completed"
                              ? "text-slate-400 line-through"
                              : "text-navy-900"
                          }`}
                        >
                          {task.title}
                        </div>
                        <div className="flex items-center gap-2 text-[11px] text-slate-400">
                          {task.due_date && <span>Due {formatDate(task.due_date)}</span>}
                          {task.is_milestone && (
                            <span className="inline-flex items-center gap-0.5 font-semibold text-accent-600">
                              <Flag className="h-3 w-3" /> Milestone
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await monitoringApi.deleteTask(task.id);
                        await loadOverview(selectedProjectId);
                      }}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
                {overview.tasks.length === 0 && (
                  <p className="text-xs text-slate-500">No tasks recorded yet.</p>
                )}
              </div>
            </div>

            {/* Expenses */}
            <div className="bw-card p-6">
              <div className="mb-4 flex items-center gap-2">
                <Wallet className="h-4 w-4 text-accent-500" />
                <h2 className="text-base font-bold text-navy-900">Expense Ledger</h2>
              </div>
              <form onSubmit={handleCreateExpense} className="mb-4 grid gap-2 sm:grid-cols-12">
                <select
                  value={expenseForm.category}
                  onChange={(e) => setExpenseForm({ ...expenseForm, category: e.target.value })}
                  className="bw-input sm:col-span-4"
                >
                  <option value="materials">Materials</option>
                  <option value="labour">Labour</option>
                  <option value="permits">Permits</option>
                  <option value="equipment">Equipment</option>
                  <option value="other">Other</option>
                </select>
                <input
                  required
                  placeholder="Description..."
                  value={expenseForm.description}
                  onChange={(e) => setExpenseForm({ ...expenseForm, description: e.target.value })}
                  className="bw-input sm:col-span-5"
                />
                <input
                  type="number"
                  min={1}
                  required
                  placeholder="Amount"
                  value={expenseForm.amount || ""}
                  onChange={(e) => setExpenseForm({ ...expenseForm, amount: Number(e.target.value) })}
                  className="bw-input sm:col-span-3"
                />
                <input
                  placeholder="Vendor (optional)"
                  value={expenseForm.vendor_name}
                  onChange={(e) => setExpenseForm({ ...expenseForm, vendor_name: e.target.value })}
                  className="bw-input sm:col-span-5"
                />
                <input
                  type="date"
                  required
                  value={expenseForm.expense_date}
                  onChange={(e) => setExpenseForm({ ...expenseForm, expense_date: e.target.value })}
                  className="bw-input sm:col-span-4"
                />
                <button type="submit" className="bw-btn-primary py-2 text-xs sm:col-span-3">
                  <Plus className="h-3.5 w-3.5" /> Record
                </button>
              </form>

              <div className="max-h-72 space-y-2 overflow-y-auto">
                {overview.expenses.map((exp) => (
                  <div
                    key={exp.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-navy-900">{exp.description}</div>
                      <div className="text-[11px] text-slate-400">
                        {titleCase(exp.category)} {exp.vendor_name ? `• ${exp.vendor_name}` : ""} •{" "}
                        {formatDate(exp.expense_date)}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-navy-900">{formatCurrency(exp.amount)}</span>
                      <button
                        type="button"
                        onClick={async () => {
                          await monitoringApi.deleteExpense(exp.id);
                          await loadOverview(selectedProjectId);
                        }}
                        className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
                {overview.expenses.length === 0 && (
                  <p className="text-xs text-slate-500">No expenses logged yet.</p>
                )}
              </div>
            </div>
          </div>

          {/* Progress Log & Site Photographs */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="bw-card p-6">
              <h2 className="mb-4 text-base font-bold text-navy-900">Progress Logs</h2>
              <form onSubmit={handleCreateProgress} className="mb-4 space-y-2.5">
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={progressForm.stage_id}
                    onChange={(e) => setProgressForm({ ...progressForm, stage_id: e.target.value })}
                    className="bw-input"
                  >
                    <option value="">General Project Update</option>
                    {overview.stages.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    required
                    value={progressForm.completion_pct}
                    onChange={(e) =>
                      setProgressForm({ ...progressForm, completion_pct: Number(e.target.value) })
                    }
                    className="bw-input"
                    placeholder="Completion %"
                  />
                </div>
                <textarea
                  required
                  rows={2}
                  placeholder="Summary of completed site work..."
                  value={progressForm.summary}
                  onChange={(e) => setProgressForm({ ...progressForm, summary: e.target.value })}
                  className="bw-input"
                />
                <button type="submit" className="bw-btn-primary text-xs">
                  Log Progress Update
                </button>
              </form>

              <div className="max-h-60 space-y-2.5 overflow-y-auto">
                {overview.progress_updates.map((upd) => (
                  <div key={upd.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <Badge variant="orange">{upd.completion_pct}% Complete</Badge>
                      <span className="text-[11px] text-slate-400">{formatDate(upd.recorded_at)}</span>
                    </div>
                    <p className="mt-1.5 text-slate-700">{upd.summary}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="bw-card p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Camera className="h-4 w-4 text-accent-500" />
                  <h2 className="text-base font-bold text-navy-900">
                    Smart Site Photo Upload & AI Timeline
                  </h2>
                </div>
                <Badge variant="slate">
                  {filteredPhotos.length} / {overview.photographs.length} Photos
                </Badge>
              </div>

              {photoFeedback && (
                <div className="mb-3">
                  <StatusAlert
                    type={photoFeedback.type}
                    message={photoFeedback.message}
                    onDismiss={() => setPhotoFeedback(null)}
                  />
                </div>
              )}

              <form noValidate onSubmit={handleUploadPhoto} className="mb-5 rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
                <div className="grid gap-2.5 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                      Construction Stage
                    </label>
                    <select
                      value={photoStageId}
                      onChange={(e) => setPhotoStageId(e.target.value)}
                      className="bw-input"
                    >
                      <option value="">All / General Site</option>
                      {overview.stages.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                      Inspection Date
                    </label>
                    <input
                      type="date"
                      value={photoDate}
                      onChange={(e) => setPhotoDate(e.target.value)}
                      className="bw-input"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                      Location / Zone (Optional)
                    </label>
                    <input
                      placeholder="e.g., North Wall, Plinth Beam B2"
                      value={photoLocation}
                      onChange={(e) => setPhotoLocation(e.target.value)}
                      className="bw-input"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                      Description / Caption
                    </label>
                    <input
                      placeholder="e.g., First floor slab shuttering check"
                      value={photoCaption}
                      onChange={(e) => setPhotoCaption(e.target.value)}
                      className="bw-input"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.jfif,.webp"
                    disabled={uploadingPhoto}
                    onChange={(e) => {
                      const files = e.target.files ? Array.from(e.target.files) : [];
                      setPhotoFiles(files);
                      setPhotoFeedback(null);
                      setError(null);
                      setSuccess(null);
                    }}
                    className="text-xs text-slate-600"
                  />
                  <button
                    type="submit"
                    disabled={uploadingPhoto}
                    className="bw-btn-primary text-xs disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {uploadingPhoto
                      ? "Uploading..."
                      : photoFiles.length > 1
                        ? `Upload Site Photos (${photoFiles.length})`
                        : "Upload Site Photos"}
                  </button>
                </div>

                {uploadingPhoto && uploadProgressPct > 0 && (
                  <div className="space-y-1">
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full bg-accent-500 transition-all duration-200"
                        style={{ width: `${uploadProgressPct}%` }}
                      />
                    </div>
                  </div>
                )}

                {photoPreviews.length > 0 && (
                  <div className="grid grid-cols-3 gap-2 pt-1 sm:grid-cols-4">
                    {photoPreviews.map((item, idx) => (
                      <div
                        key={`${item.file.name}-${idx}`}
                        className="relative overflow-hidden rounded-lg border border-slate-200 bg-white"
                      >
                        <img
                          src={item.url}
                          alt={item.file.name}
                          className="h-20 w-full object-cover"
                        />
                        <button
                          type="button"
                          title="Remove selected image"
                          onClick={() => {
                            const next = photoFiles.filter((_, i) => i !== idx);
                            setPhotoFiles(next);
                            if (next.length === 0 && fileInputRef.current) {
                              fileInputRef.current.value = "";
                            }
                          }}
                          className="absolute right-1 top-1 rounded-full bg-slate-900/75 p-0.5 text-white hover:bg-red-600"
                        >
                          <X className="h-3 w-3" />
                        </button>
                        <div className="truncate px-1.5 py-1 text-[10px] text-slate-600">
                          {item.file.name}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </form>

              {/* Chronological Timeline Filters */}
              <div className="mb-4 grid gap-2 sm:grid-cols-4">
                <select
                  value={filterStageId}
                  onChange={(e) => setFilterStageId(e.target.value)}
                  className="bw-input py-1.5 text-xs"
                  title="Filter by construction stage"
                >
                  <option value="">All Stages</option>
                  {overview.stages.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
                <select
                  value={filterAnalysisStatus}
                  onChange={(e) => setFilterAnalysisStatus(e.target.value)}
                  className="bw-input py-1.5 text-xs"
                  title="Filter by AI review status"
                >
                  <option value="">All AI Statuses</option>
                  <option value="awaiting">Awaiting AI</option>
                  <option value="analysed">Analysed</option>
                  <option value="approved">Engineer Approved</option>
                  <option value="rejected">Rejected</option>
                </select>
                <input
                  type="date"
                  value={filterDateFrom}
                  onChange={(e) => setFilterDateFrom(e.target.value)}
                  className="bw-input py-1.5 text-xs"
                  title="From date"
                />
                <input
                  type="date"
                  value={filterDateTo}
                  onChange={(e) => setFilterDateTo(e.target.value)}
                  className="bw-input py-1.5 text-xs"
                  title="To date"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {filteredPhotos.map((photo) => {
                  const stageName = photo.stage_id
                    ? overview.stages.find((s) => s.id === photo.stage_id)?.name
                    : null;
                  const analysis = photo.latest_analysis;
                  const isAnalysing = analysingPhotoId === photo.id;
                  return (
                    <div
                      key={photo.id}
                      className="flex flex-col justify-between overflow-hidden rounded-xl border border-slate-200 bg-white"
                    >
                      <div>
                        <button
                          type="button"
                          onClick={() => setPreviewPhoto(photo)}
                          className="block w-full text-left transition hover:opacity-95"
                          title="Click to enlarge photograph"
                        >
                          <AuthenticatedPhoto
                            photoId={photo.id}
                            fileUrl={photo.file_url}
                            alt={photo.caption || photo.original_filename}
                          />
                        </button>
                        <div className="p-3 text-xs space-y-1.5">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <p className="truncate font-semibold text-navy-900">
                                {photo.caption || photo.original_filename}
                              </p>
                              <p className="mt-0.5 truncate text-[11px] text-slate-500">
                                {stageName ? `${stageName} · ` : ""}
                                {photo.taken_at ? formatDate(photo.taken_at) : formatDate(photo.created_at)}
                                {photo.location_note ? ` · ${photo.location_note}` : ""}
                              </p>
                            </div>
                            <button
                              type="button"
                              title="Delete photograph"
                              onClick={async () => {
                                setError(null);
                                setSuccess(null);
                                try {
                                  await monitoringApi.deletePhoto(photo.id);
                                  if (previewPhoto?.id === photo.id) setPreviewPhoto(null);
                                  if (activeAnalysisModal?.photo.id === photo.id) {
                                    setActiveAnalysisModal(null);
                                  }
                                  await loadOverview(selectedProjectId);
                                  setSuccess("Site photograph removed.");
                                } catch (err) {
                                  setError(
                                    err instanceof Error ? err.message : "Failed to delete photograph."
                                  );
                                }
                              }}
                              className="shrink-0 text-slate-400 hover:text-red-600"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>

                          <div className="flex flex-wrap items-center gap-1.5">
                            {!analysis ? (
                              <Badge variant="slate">Awaiting AI Analysis</Badge>
                            ) : (
                              <>
                                <Badge
                                  variant={
                                    analysis.approval_status === "approved"
                                      ? "emerald"
                                      : analysis.approval_status === "rejected"
                                        ? "red"
                                        : "orange"
                                  }
                                >
                                  {analysis.approval_status === "approved"
                                    ? "Engineer Approved"
                                    : analysis.approval_status === "rejected"
                                      ? "Rejected"
                                      : "AI Analysed"}
                                </Badge>
                                {analysis.concerns_json.length > 0 && (
                                  <Badge variant="amber">
                                    {analysis.concerns_json.length} Issue(s)
                                  </Badge>
                                )}
                              </>
                            )}
                          </div>

                          {analysis && (
                            <p className="line-clamp-2 text-[11px] text-slate-600">
                              {analysis.progress_summary}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 bg-slate-50 px-3 py-2">
                        <button
                          type="button"
                          disabled={isAnalysing}
                          onClick={() => void handleAnalysePhoto(photo)}
                          className="bw-btn-secondary flex-1 py-1.5 text-[11px]"
                        >
                          <Sparkles className="h-3 w-3 text-accent-500" />
                          {isAnalysing ? "Analysing..." : analysis ? "Re-analyse" : "Analyse with AI"}
                        </button>
                        {analysis && (
                          <button
                            type="button"
                            onClick={() => setActiveAnalysisModal({ photo, analysis })}
                            className="bw-btn-primary flex-1 py-1.5 text-[11px]"
                          >
                            <Eye className="h-3 w-3" />
                            {analysis.approval_status === "pending"
                              ? "Approve Observations"
                              : "View Analysis"}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
                {filteredPhotos.length === 0 && (
                  <p className="col-span-2 py-6 text-center text-xs text-slate-500">
                    {overview.photographs.length === 0
                      ? "No site photos uploaded yet."
                      : "No photographs match the selected timeline filters."}
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* AI Construction Photo Monitoring Dashboard Summary */}
          <div className="bw-card p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-accent-500" />
                <h2 className="text-base font-bold text-navy-900">
                  AI Construction Photo Monitoring Insights
                </h2>
              </div>
              <Badge variant="orange">Gemini Vision · Human Approval Required</Badge>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase text-slate-500">
                  Total Photos
                </div>
                <div className="mt-1 text-xl font-bold text-navy-900">
                  {overview.photo_analytics?.total_photos ?? overview.photographs.length}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase text-slate-500">
                  Awaiting AI
                </div>
                <div className="mt-1 text-xl font-bold text-slate-700">
                  {overview.photo_analytics?.awaiting_analysis_count ?? overview.photographs.length}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase text-slate-500">
                  Analysed
                </div>
                <div className="mt-1 text-xl font-bold text-accent-600">
                  {overview.photo_analytics?.analysed_count ?? 0}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-emerald-50/60 p-3.5">
                <div className="flex items-center gap-1 text-[11px] font-semibold uppercase text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Engineer Approved
                </div>
                <div className="mt-1 text-xl font-bold text-emerald-700">
                  {overview.photo_analytics?.approved_observations_count ?? 0}
                </div>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5">
                <div className="flex items-center gap-1 text-[11px] font-semibold uppercase text-amber-800">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Issues Flagged
                </div>
                <div className="mt-1 text-xl font-bold text-amber-900">
                  {overview.photo_analytics?.issues_flagged_count ?? 0}
                </div>
              </div>
            </div>

            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs">
              <span className="font-bold text-navy-900">Latest Visual Activity: </span>
              <span className="text-slate-700">
                {overview.photo_analytics?.latest_activity ??
                  "Upload site photographs and run AI inspection to track visual progress."}
              </span>
            </div>

            {overview.photo_analytics &&
              overview.photo_analytics.recent_visual_progress.length > 0 && (
                <div className="mt-4 grid gap-3 md:grid-cols-2">
                  {overview.photo_analytics.recent_visual_progress.slice(0, 4).map((item) => {
                    const matchedPhoto = overview.photographs.find(
                      (p) => p.id === item.photograph_id
                    );
                    const matchedAnalysis = matchedPhoto?.latest_analysis;
                    return (
                      <div
                        key={item.analysis_id}
                        className="rounded-xl border border-slate-200 p-3 text-xs space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-navy-900">
                            {item.suggested_stage_name || "Stage Review Pending"}
                          </span>
                          <Badge
                            variant={
                              item.approval_status === "approved"
                                ? "emerald"
                                : item.approval_status === "rejected"
                                  ? "red"
                                  : "orange"
                            }
                          >
                            {titleCase(item.approval_status)}
                          </Badge>
                        </div>
                        <p className="text-slate-600">{item.summary}</p>
                        {item.concerns.length > 0 && (
                          <p className="text-[11px] font-medium text-amber-800">
                            Inspection Note: {item.concerns[0]}
                          </p>
                        )}
                        {matchedPhoto && matchedAnalysis && (
                          <button
                            type="button"
                            onClick={() =>
                              setActiveAnalysisModal({
                                photo: matchedPhoto,
                                analysis: matchedAnalysis,
                              })
                            }
                            className="text-[11px] font-semibold text-accent-600 hover:underline"
                          >
                            View Analysis & Approve Observations →
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
          </div>

          <PhotoComparisonSection
            photos={overview.photographs}
            comparisons={overview.photo_comparisons ?? []}
            onCompare={handleComparePhotos}
          />
        </>
      )}

      {activeAnalysisModal && overview && (
        <PhotoAnalysisModal
          photo={activeAnalysisModal.photo}
          analysis={activeAnalysisModal.analysis}
          stages={overview.stages}
          onClose={() => setActiveAnalysisModal(null)}
          onReviewSubmit={handleReviewAnalysis}
          onReanalyse={async (photoId) => {
            const target = overview.photographs.find((p) => p.id === photoId);
            if (target) await handleAnalysePhoto(target);
          }}
          reanalysing={analysingPhotoId === activeAnalysisModal.photo.id}
        />
      )}

      {previewPhoto && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
          onClick={() => setPreviewPhoto(null)}
        >
          <div
            className="relative max-h-[90vh] w-full max-w-3xl overflow-hidden rounded-2xl bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-navy-900">
                  {previewPhoto.caption || previewPhoto.original_filename}
                </p>
                <p className="text-xs text-slate-500">
                  {previewPhoto.original_filename} · {(previewPhoto.file_size_bytes / 1024).toFixed(1)} KB ·{" "}
                  {previewPhoto.taken_at
                    ? formatDate(previewPhoto.taken_at)
                    : formatDate(previewPhoto.created_at)}
                  {previewPhoto.location_note ? ` · ${previewPhoto.location_note}` : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewPhoto(null)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
                title="Close preview"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="bg-slate-900 p-4">
              <AuthenticatedPhoto
                photoId={previewPhoto.id}
                fileUrl={previewPhoto.file_url}
                alt={previewPhoto.caption || previewPhoto.original_filename}
                className="max-h-[70vh] w-full rounded-lg object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
