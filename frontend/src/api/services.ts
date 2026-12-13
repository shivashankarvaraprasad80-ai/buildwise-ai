import { apiRequest, downloadAuthenticatedBlob } from "./client";
import type {
  AssistantStatus,
  ChatMessage,
  ChatSessionSummary,
  CostEstimateResult,
  DashboardSummary,
  HousePlanResult,
  KnowledgeCategoriesResponse,
  KnowledgeEntry,
  KnowledgeSearchResponse,
  MaterialRecommendationItem,
  MonitoringOverview,
  PhotoAnalysis,
  PhotoComparison,
  Project,
  QualityTier,
  RegionalPreset,
  UploadedPhotograph,
} from "../types";

export const dashboardApi = {
  getSummary: () => apiRequest<DashboardSummary>("/dashboard/summary"),
};

export const projectsApi = {
  list: () => apiRequest<Project[]>("/projects"),
  create: (payload: Partial<Project> & { initialize_default_stages?: boolean }) =>
    apiRequest<Project>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  update: (id: string, payload: Partial<Project>) =>
    apiRequest<Project>(`/projects/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  remove: (id: string) => apiRequest<void>(`/projects/${id}`, { method: "DELETE" }),
};

export const housePlansApi = {
  generate: (payload: {
    title: string;
    project_id?: string | null;
    plot_width_ft: number;
    plot_length_ft: number;
    num_floors: number;
    bedrooms: number;
    bathrooms: number;
    kitchens: number;
    living_areas: number;
    orientation: string;
    save?: boolean;
  }) => apiRequest<HousePlanResult>("/house-plans/generate", { method: "POST", body: JSON.stringify(payload) }),
  list: (projectId?: string) =>
    apiRequest<HousePlanResult[]>(projectId ? `/house-plans?project_id=${projectId}` : "/house-plans"),
  remove: (id: string) => apiRequest<void>(`/house-plans/${id}`, { method: "DELETE" }),
};

export const costEstimatesApi = {
  presets: () => apiRequest<RegionalPreset[]>("/cost-estimates/presets"),
  calculate: (payload: {
    title: string;
    project_id?: string | null;
    plot_area_sqft: number;
    built_up_area_sqft: number;
    quality_tier: QualityTier;
    region_label: string;
    currency: string;
    target_budget?: number | null;
    unit_rates: Record<string, number | undefined>;
    quantity_overrides?: Record<string, number | undefined>;
    phase_overrides?: Array<{
      phase: string;
      quantity?: number;
      unit_rate?: number;
      labour_cost?: number;
    }>;
    additional_expenses?: {
      architectural_fees_pct: number;
      permits_and_approvals_pct: number;
      mep_and_utilities_pct: number;
      contingency_pct: number;
    };
    save?: boolean;
  }) => apiRequest<CostEstimateResult>("/cost-estimates/calculate", { method: "POST", body: JSON.stringify(payload) }),
  list: (projectId?: string) =>
    apiRequest<CostEstimateResult[]>(projectId ? `/cost-estimates?project_id=${projectId}` : "/cost-estimates"),
  downloadPdf: (id: string, title: string) =>
    downloadAuthenticatedBlob(`/cost-estimates/${id}/pdf`, `${title.replace(/\s+/g, "_")}_estimate.pdf`),
  remove: (id: string) => apiRequest<void>(`/cost-estimates/${id}`, { method: "DELETE" }),
};

export const materialsApi = {
  recommend: (payload: {
    project_id?: string | null;
    cost_estimate_id?: string | null;
    budget_tier: QualityTier;
    built_up_area_sqft: number;
    climate_zone?: string;
    priority?: "durability" | "cost" | "eco";
    categories?: string[];
    save?: boolean;
  }) => apiRequest<{ items: MaterialRecommendationItem[]; comparison_summary: Record<string, unknown> }>(
    "/materials/recommend",
    { method: "POST", body: JSON.stringify(payload) }
  ),
  compare: (payload: { category: string; built_up_area_sqft: number }) =>
    apiRequest<{ category: string; tiers: MaterialRecommendationItem[] }>("/materials/compare", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  list: (projectId?: string) =>
    apiRequest<MaterialRecommendationItem[]>(projectId ? `/materials?project_id=${projectId}` : "/materials"),
  toggleSelect: (id: string, is_selected: boolean) =>
    apiRequest<MaterialRecommendationItem>(`/materials/${id}/select`, {
      method: "PATCH",
      body: JSON.stringify({ is_selected }),
    }),
  remove: (id: string) => apiRequest<void>(`/materials/${id}`, { method: "DELETE" }),
};

export const assistantApi = {
  status: () => apiRequest<AssistantStatus>("/assistant/status"),
  chat: (payload: { message: string; session_id?: string; project_id?: string | null }) =>
    apiRequest<{ session_id: string; user_message: ChatMessage; assistant_message: ChatMessage }>(
      "/assistant/chat",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  sessions: () => apiRequest<ChatSessionSummary[]>("/assistant/sessions"),
  messages: (sessionId: string) => apiRequest<ChatMessage[]>(`/assistant/sessions/${sessionId}`),
  deleteSession: (sessionId: string) =>
    apiRequest<void>(`/assistant/sessions/${sessionId}`, { method: "DELETE" }),
  deleteAllSessions: () =>
    apiRequest<{ deleted_sessions: number; deleted_messages: number }>("/assistant/sessions", {
      method: "DELETE",
    }),
};

export const knowledgeApi = {
  categories: () => apiRequest<KnowledgeCategoriesResponse>("/knowledge/categories"),
  search: (params: {
    q?: string;
    category?: string;
    stage_name?: string;
    region?: string;
    limit?: number;
    project_id?: string;
  }) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.category) query.set("category", params.category);
    if (params.stage_name) query.set("stage_name", params.stage_name);
    if (params.region) query.set("region", params.region);
    if (params.limit) query.set("limit", String(params.limit));
    if (params.project_id) query.set("project_id", params.project_id);
    return apiRequest<KnowledgeSearchResponse>(`/knowledge/search?${query.toString()}`);
  },
  getEntry: (slugOrId: string) =>
    apiRequest<KnowledgeEntry>(`/knowledge/entries/${encodeURIComponent(slugOrId)}`),
};

export const monitoringApi = {
  overview: (projectId: string) => apiRequest<MonitoringOverview>(`/projects/${projectId}/monitoring`),
  createStage: (
    projectId: string,
    payload: { name: string; order_index: number; planned_start_date?: string | null; planned_end_date?: string | null }
  ) => apiRequest(`/projects/${projectId}/stages`, { method: "POST", body: JSON.stringify(payload) }),
  updateStage: (stageId: string, payload: { status?: string; completion_pct?: number }) =>
    apiRequest(`/stages/${stageId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  createTask: (
    projectId: string,
    payload: { stage_id: string; title: string; description?: string; is_milestone?: boolean; due_date?: string | null }
  ) => apiRequest(`/projects/${projectId}/tasks`, { method: "POST", body: JSON.stringify(payload) }),
  updateTask: (taskId: string, payload: { status?: string; is_milestone?: boolean }) =>
    apiRequest(`/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteTask: (taskId: string) => apiRequest<void>(`/tasks/${taskId}`, { method: "DELETE" }),
  createExpense: (
    projectId: string,
    payload: {
      stage_id?: string | null;
      category: string;
      vendor_name?: string;
      description: string;
      amount: number;
      expense_date: string;
    }
  ) => apiRequest(`/projects/${projectId}/expenses`, { method: "POST", body: JSON.stringify(payload) }),
  deleteExpense: (expenseId: string) => apiRequest<void>(`/expenses/${expenseId}`, { method: "DELETE" }),
  createProgress: (
    projectId: string,
    payload: { stage_id?: string | null; completion_pct: number; summary: string; blockers?: string }
  ) => apiRequest(`/projects/${projectId}/progress`, { method: "POST", body: JSON.stringify(payload) }),
  uploadPhoto: (projectId: string, formData: FormData) =>
    apiRequest<UploadedPhotograph>(`/projects/${projectId}/photos`, { method: "POST", body: formData }),
  uploadPhotosBatch: (projectId: string, formData: FormData) =>
    apiRequest<UploadedPhotograph[]>(`/projects/${projectId}/photos/batch`, { method: "POST", body: formData }),
  listPhotos: (
    projectId: string,
    params?: { stage_id?: string; date_from?: string; date_to?: string; analysis_status?: string }
  ) => {
    const query = new URLSearchParams();
    if (params?.stage_id) query.set("stage_id", params.stage_id);
    if (params?.date_from) query.set("date_from", params.date_from);
    if (params?.date_to) query.set("date_to", params.date_to);
    if (params?.analysis_status) query.set("analysis_status", params.analysis_status);
    const qs = query.toString();
    return apiRequest<UploadedPhotograph[]>(`/projects/${projectId}/photos${qs ? `?${qs}` : ""}`);
  },
  analysePhoto: (photoId: string) =>
    apiRequest<PhotoAnalysis>(`/photos/${photoId}/analyse`, { method: "POST" }),
  photoAnalyses: (photoId: string) => apiRequest<PhotoAnalysis[]>(`/photos/${photoId}/analyses`),
  projectPhotoAnalyses: (projectId: string) =>
    apiRequest<PhotoAnalysis[]>(`/projects/${projectId}/photo-analyses`),
  reviewPhotoAnalysis: (
    analysisId: string,
    payload: {
      decision: "approved" | "rejected";
      approved_stage_id?: string | null;
      approved_completion_pct?: number | null;
      engineer_notes?: string;
    }
  ) =>
    apiRequest<PhotoAnalysis>(`/photo-analyses/${analysisId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  comparePhotos: (projectId: string, payload: { earlier_photo_id: string; recent_photo_id: string }) =>
    apiRequest<PhotoComparison>(`/projects/${projectId}/photos/compare`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listPhotoComparisons: (projectId: string) =>
    apiRequest<PhotoComparison[]>(`/projects/${projectId}/photo-comparisons`),
  deletePhoto: (photoId: string) => apiRequest<void>(`/photos/${photoId}`, { method: "DELETE" }),
  downloadReportPdf: (
    projectId: string,
    projectName: string,
    params?: { date_from?: string; date_to?: string; photo_ids?: string[] }
  ) => {
    const query = new URLSearchParams();
    if (params?.date_from) query.set("date_from", params.date_from);
    if (params?.date_to) query.set("date_to", params.date_to);
    params?.photo_ids?.forEach((id) => query.append("photo_ids", id));
    const qs = query.toString();
    return downloadAuthenticatedBlob(
      `/projects/${projectId}/report/pdf${qs ? `?${qs}` : ""}`,
      `${projectName.replace(/\s+/g, "_")}_progress_report.pdf`
    );
  },
};

export const authApi = {
  forgotPassword: (email: string) =>
    apiRequest<{ message: string }>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  validateResetToken: (token: string) =>
    apiRequest<{ valid: boolean; message: string; expires_in_minutes?: number | null }>(
      `/auth/reset-password/validate?token=${encodeURIComponent(token)}`
    ),
  resetPassword: (payload: { token: string; new_password: string; confirm_password: string }) =>
    apiRequest<{ message: string }>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
