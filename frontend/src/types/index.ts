export type UserRole = "homeowner" | "builder" | "architect";
export type QualityTier = "basic" | "standard" | "premium";
export type ProjectStatus = "planning" | "in_progress" | "on_hold" | "completed";
export type TaskStatus = "pending" | "in_progress" | "completed" | "blocked";
export type StageStatus = "not_started" | "in_progress" | "completed";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  user_id: string;
  name: string;
  location: string;
  description: string;
  status: ProjectStatus;
  plot_area_sqft: number;
  built_up_area_sqft: number;
  quality_tier: QualityTier;
  estimated_budget: number;
  start_date: string | null;
  target_end_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface DashboardActivity {
  id: string;
  kind: string;
  title: string;
  subtitle: string;
  timestamp: string;
  project_id?: string | null;
}

export interface DashboardSummary {
  active_projects_count: number;
  total_projects_count: number;
  total_estimated_budget: number;
  total_expenses: number;
  overall_completion_pct: number;
  budget_vs_expense: Array<{
    project_name: string;
    estimated_budget: number;
    actual_expenses: number;
    completion_pct: number;
  }>;
  expense_by_category: Array<{
    category: string;
    amount: number;
  }>;
  recent_activities: DashboardActivity[];
}

export interface RoomLayout {
  name: string;
  room_type: string;
  width_ft: number;
  length_ft: number;
  area_sqft: number;
  x_ft: number;
  y_ft: number;
  notes: string;
}

export interface FloorLayout {
  floor_number: number;
  label: string;
  allocated_sqft: number;
  footprint_width_ft: number;
  footprint_length_ft: number;
  rooms: RoomLayout[];
}

export interface HousePlanResult {
  id?: string;
  project_id?: string | null;
  title: string;
  plot_width_ft: number;
  plot_length_ft: number;
  plot_area_sqft: number;
  num_floors: number;
  bedrooms: number;
  bathrooms: number;
  kitchens: number;
  living_areas: number;
  orientation: string;
  total_built_up_sqft: number;
  is_preliminary: boolean;
  disclaimer: string;
  layout_json: {
    setbacks_ft: { front: number; rear: number; left: number; right: number };
    buildable_width_ft: number;
    buildable_length_ft: number;
    ground_coverage_pct: number;
    warnings?: string[];
    floors: FloorLayout[];
  };
  assumptions_json: Record<string, string | number>;
  created_at?: string;
}

export interface RegionalPreset {
  region_key: string;
  region_label: string;
  currency: string;
  is_baseline_reference: boolean;
  note: string;
  unit_rates: {
    cement_per_bag: number;
    steel_per_kg: number;
    sand_per_cft: number;
    aggregate_per_cft: number;
    bricks_per_unit: number;
    labour_per_sqft: number;
    finishing_per_sqft?: number;
    finishing_multiplier: number;
  };
}

export interface PhaseBoqItem {
  phase: string;
  primary_materials: string;
  quantity: number;
  unit: string;
  unit_rate: number;
  material_cost: number;
  labour_cost: number;
  total_cost: number;
  share_pct: number;
}

export interface CostEstimateResult {
  id?: string;
  project_id?: string | null;
  title: string;
  plot_area_sqft: number;
  built_up_area_sqft: number;
  quality_tier: QualityTier;
  region_label: string;
  currency: string;
  unit_rates_json: Record<string, number>;
  assumptions_json: Record<string, string | number>;
  quantities_json: {
    cement_bags: number;
    steel_kg: number;
    sand_cft: number;
    aggregate_cft: number;
    bricks_count: number;
    other_materials?: Record<string, number>;
  };
  material_cost: number;
  labour_cost: number;
  additional_cost: number;
  total_cost: number;
  breakdown_json: {
    line_items: Array<{
      item: string;
      category: string;
      quantity: number;
      unit: string;
      unit_rate: number;
      amount: number;
      share_pct: number;
    }>;
    phase_boq?: PhaseBoqItem[];
    construction_subtotal?: number;
    budget_comparison?: {
      target_budget: number;
      estimated_total: number;
      variance: number;
      utilization_pct: number;
      status: "within_budget" | "over_budget";
    } | null;
    cost_per_sqft: number;
  };
  created_at?: string;
}

export interface MaterialRecommendationItem {
  id?: string;
  project_id?: string | null;
  budget_tier: QualityTier;
  category: string;
  material_name: string;
  grade_or_spec: string;
  estimated_quantity: number;
  unit: string;
  estimated_unit_cost: number;
  estimated_total_cost?: number;
  suitability_score: number;
  pros_json: string[];
  cons_json: string[];
  recommendation_reason: string;
  is_selected: boolean;
  created_at?: string;
}

export interface ConstructionStage {
  id: string;
  project_id: string;
  name: string;
  order_index: number;
  planned_start_date: string | null;
  planned_end_date: string | null;
  status: StageStatus;
  completion_pct: number;
}

export interface ConstructionTask {
  id: string;
  project_id: string;
  stage_id: string;
  title: string;
  description: string;
  status: TaskStatus;
  is_milestone: boolean;
  due_date: string | null;
  completed_at: string | null;
}

export interface Expense {
  id: string;
  project_id: string;
  stage_id: string | null;
  category: string;
  vendor_name: string;
  description: string;
  amount: number;
  expense_date: string;
}

export interface ProgressUpdate {
  id: string;
  project_id: string;
  stage_id: string | null;
  completion_pct: number;
  summary: string;
  blockers: string;
  recorded_at: string;
}

export interface PhotoAnalysis {
  id: string;
  project_id: string;
  photograph_id: string;
  suggested_stage_id: string | null;
  suggested_stage_name: string;
  model_name: string;
  confidence_level: "high" | "medium" | "low" | "unclear" | string;
  is_image_unclear: boolean;
  uncertainty_note: string;
  detected_activities_json: string[];
  materials_equipment_json: string[];
  visual_observations_json: string[];
  concerns_json: string[];
  suggested_next_actions_json: string[];
  progress_summary: string;
  analyzed_at: string;
  approval_status: "pending" | "approved" | "rejected" | string;
  approved_stage_id: string | null;
  approved_completion_pct: number | null;
  engineer_notes: string;
  reviewed_at: string | null;
}

export interface PhotoComparison {
  id: string;
  project_id: string;
  earlier_photo_id: string;
  recent_photo_id: string;
  model_name: string;
  confidence_level: string;
  visible_changes_json: string[];
  unchanged_or_unclear_json: string[];
  assumptions_limitations_json: string[];
  potential_concerns_json: string[];
  recommended_actions_json: string[];
  comparison_summary: string;
  compared_at: string;
}

export interface PhotoAnalyticsSummary {
  total_photos: number;
  awaiting_analysis_count: number;
  analysed_count: number;
  approved_observations_count: number;
  issues_flagged_count: number;
  comparisons_count: number;
  latest_activity: string;
  recent_visual_progress: Array<{
    analysis_id: string;
    photograph_id: string;
    suggested_stage_name: string;
    confidence_level: string;
    approval_status: string;
    summary: string;
    concerns: string[];
    analyzed_at: string;
  }>;
}

export interface UploadedPhotograph {
  id: string;
  project_id: string;
  stage_id: string | null;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  caption: string;
  location_note?: string;
  taken_at: string | null;
  created_at: string;
  file_url: string;
  latest_analysis?: PhotoAnalysis | null;
}

export interface MonitoringOverview {
  project: Project;
  overall_completion_pct: number;
  total_expenses: number;
  budget_utilization_pct: number;
  completed_tasks_count: number;
  pending_tasks_count: number;
  stages: ConstructionStage[];
  tasks: ConstructionTask[];
  expenses: Expense[];
  progress_updates: ProgressUpdate[];
  photographs: UploadedPhotograph[];
  photo_analyses?: PhotoAnalysis[];
  photo_comparisons?: PhotoComparison[];
  photo_analytics?: PhotoAnalyticsSummary;
}

export interface KnowledgeSourceRef {
  slug: string;
  topic: string;
  category: string;
  source_reference: string;
  verification_status: string;
  relevance_score?: number;
}

export interface ChatMessageMetadata {
  source_mode?: "deterministic_calculation" | "database_retrieval" | "rag_internal" | "insufficient_data" | string;
  provider?: string;
  model?: string;
  engine?: string;
  retrieval_mode?: string;
  knowledge_sources?: KnowledgeSourceRef[];
  missing_inputs?: string[];
  [key: string]: unknown;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  project_id: string | null;
  role: "user" | "assistant";
  content: string;
  metadata_json: ChatMessageMetadata;
  created_at: string;
}

export interface ChatSessionSummary {
  session_id: string;
  project_id: string | null;
  last_message: string;
  message_count: number;
  updated_at: string;
}

export interface AssistantStatus {
  configured: boolean;
  external_llm_configured?: boolean;
  llm_free_mode?: boolean;
  independent_mode_ready?: boolean;
  knowledge_base_ready?: boolean;
  deterministic_engines_ready?: boolean;
  provider: string;
  model: string;
}

export interface KnowledgeEntry {
  id: string;
  slug: string;
  category: string;
  topic: string;
  stage_name: string;
  applicable_region: string;
  summary: string;
  detailed_guidance: string;
  checklist_items_json: string[];
  keywords_json: string[];
  assumptions_json: string[];
  source_reference: string;
  verification_status: string;
  engineering_disclaimer: string;
  requires_professional_verification: boolean;
  relevance_score: number;
}

export interface KnowledgeSearchResponse {
  query: string;
  retrieval_mode: string;
  sufficient: boolean;
  total_matches: number;
  missing_information_note?: string | null;
  disclaimer: string;
  results: KnowledgeEntry[];
}

export interface KnowledgeCategoriesResponse {
  categories: Array<{
    category: string;
    entry_count: number;
    sample_topics: string[];
  }>;
  stages: string[];
  regions: string[];
}
