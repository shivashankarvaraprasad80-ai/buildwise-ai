import { apiRequest, downloadAuthenticatedBlob } from "./client";
import type {
  BuildingConfigInput,
  StudioModelListItem,
  StudioModelResponse,
} from "../types/studio3d";

export const studio3dApi = {
  listModels: () => apiRequest<StudioModelListItem[]>("/studio/models"),
  getModel: (modelId: string) => apiRequest<StudioModelResponse>(`/studio/models/${modelId}`),
  generate: (payload: { config: BuildingConfigInput; save: boolean; change_summary?: string }) =>
    apiRequest<StudioModelResponse>("/studio/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  importFromHousePlan: (planId: string) =>
    apiRequest<StudioModelResponse>(`/studio/from-house-plan/${planId}`, { method: "POST" }),
  aiModify: (payload: {
    config: BuildingConfigInput;
    instruction: string;
    building_model_id?: string | null;
    save_version?: boolean;
  }) =>
    apiRequest<StudioModelResponse & { patch: Record<string, unknown>; model_id?: string | null }>(
      "/studio/ai-modify",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  updateProgress: (
    modelId: string,
    payload: {
      current_stage_number: number;
      completed_stages: number[];
      notes?: string;
      sync_project_monitoring?: boolean;
    }
  ) =>
    apiRequest<StudioModelResponse>(`/studio/models/${modelId}/progress`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  recordAsset: (
    modelId: string,
    payload: {
      asset_format: "glb" | "gltf" | "png";
      filename: string;
      file_size_bytes: number;
      metadata_json?: Record<string, unknown>;
    }
  ) =>
    apiRequest(`/studio/models/${modelId}/assets`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  downloadReportPdf: (modelId: string, title: string) =>
    downloadAuthenticatedBlob(
      `/studio/models/${modelId}/report/pdf`,
      `${title.replace(/\s+/g, "_")}_3d_report.pdf`
    ),
  deleteModel: (modelId: string) =>
    apiRequest<void>(`/studio/models/${modelId}`, { method: "DELETE" }),
};
