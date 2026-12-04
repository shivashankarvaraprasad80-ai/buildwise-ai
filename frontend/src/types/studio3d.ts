export type Direction = "north" | "south" | "east" | "west";
export type RoofType = "flat" | "gable" | "hip";
export type ExteriorStyle = "modern" | "classic" | "minimal" | "tropical";
export type WindowDensity = "low" | "standard" | "high";
export type StaircaseLoc = "center" | "left" | "right" | "rear";
export type ViewPreset = "isometric" | "exterior" | "interior" | "top" | "front" | "side";
export type VisualMode = "architectural" | "material" | "structural" | "wireframe";
export type StudioTab = "site" | "building" | "simulation" | "floors" | "materials" | "progress";

export interface SiteConfigInput {
  plot_length_ft: number;
  plot_width_ft: number;
  orientation: Direction;
  road_facing_direction: Direction;
  boundary_wall_height_ft: number;
  building_offset_x_ft: number;
  building_offset_z_ft: number;
  parking_spaces: number;
  parking_width_ft: number;
  parking_length_ft: number;
  garden_area_sqft: number;
  entrance_side: Direction;
}

export interface BuildingConfigInput {
  title: string;
  project_id?: string | null;
  house_plan_id?: string | null;
  unit_system: "feet" | "meters";
  num_floors: number;
  floor_height_ft: number;
  building_width_ft?: number | null;
  building_length_ft?: number | null;
  bedrooms: number;
  bathrooms: number;
  kitchens: number;
  living_areas: number;
  bedroom_width_ft: number;
  bedroom_length_ft: number;
  living_width_ft: number;
  living_length_ft: number;
  kitchen_width_ft: number;
  kitchen_length_ft: number;
  bathroom_width_ft: number;
  bathroom_length_ft: number;
  staircase_location: StaircaseLoc;
  door_side: Direction;
  window_density: WindowDensity;
  has_balcony: boolean;
  balcony_depth_ft: number;
  roof_type: RoofType;
  exterior_style: ExteriorStyle;
  site: SiteConfigInput;
}

export interface StudioRoom {
  id?: string;
  name: string;
  room_type: string;
  width_ft: number;
  length_ft: number;
  height_ft: number;
  position_x_ft: number;
  position_y_ft: number;
  area_sqft: number;
  floor_number: number;
}

export interface StudioFloor {
  id?: string;
  floor_number: number;
  label: string;
  elevation_ft: number;
  floor_height_ft: number;
  slab_area_sqft: number;
  rooms: StudioRoom[];
}

export interface StudioComponent {
  id?: string;
  floor_number: number;
  component_type: string;
  label: string;
  material_key: string;
  stage_number: number;
  geometry_json: {
    shape: "box" | "pitched_roof";
    roof_type?: RoofType;
    x: number;
    y: number;
    z: number;
    w: number;
    h: number;
    d: number;
  };
}

export interface SimulationStageItem {
  stage_number: number;
  name: string;
  description: string;
  visual_state_json: { active_types: string[]; progress_weight: number };
}

export interface MaterialDef {
  label: string;
  color: string;
  roughness: number;
  metalness: number;
  opacity?: number;
}

export interface StudioModelResponse {
  id: string | null;
  configuration_id?: string;
  project_id: string | null;
  title: string;
  disclaimer: string;
  unit_system: "feet" | "meters";
  config: BuildingConfigInput;
  site_geometry_json: {
    plot_width_ft: number;
    plot_length_ft: number;
    plot_area_sqft: number;
    open_space_sqft: number;
    orientation: Direction;
    road_facing_direction: Direction;
    entrance_side: Direction;
    boundary_wall_height_ft: number;
    setbacks_ft: { front: number; rear: number; left: number; right: number };
    building_footprint: { x: number; z: number; w: number; d: number };
    access_road: { x: number; z: number; w: number; d: number };
    parking_zone: { x: number; z: number; w: number; d: number; spaces: number } | null;
    garden_zone: { x: number; z: number; w: number; d: number; area_sqft: number } | null;
    construction_staging_zone: { x: number; z: number; w: number; d: number; label: string };
  };
  building_metadata: {
    building_width_ft: number;
    building_length_ft: number;
    total_height_ft: number;
    total_built_up_sqft: number;
    roof_type: RoofType;
    exterior_style: ExteriorStyle;
  };
  floors: StudioFloor[];
  components: StudioComponent[];
  simulation_stages: SimulationStageItem[];
  materials: Record<string, MaterialDef>;
  progress: {
    current_stage_number: number;
    completed_stages: number[];
    completion_pct: number;
    notes: string;
  };
  monitoring_stages: Array<{
    id: string;
    name: string;
    order_index: number;
    status: string;
    completion_pct: number;
  }>;
  assets: Array<{
    id: string;
    asset_format: string;
    filename: string;
    file_size_bytes: number;
    created_at: string;
  }>;
  versions: Array<{
    id: string;
    version_number: number;
    change_summary: string;
    created_at: string;
  }>;
}

export interface StudioModelListItem {
  id: string;
  configuration_id: string;
  project_id: string | null;
  title: string;
  num_floors: number;
  building_width_ft: number;
  building_length_ft: number;
  roof_type: string;
  exterior_style: string;
  created_at: string;
  updated_at: string;
}
