import React, { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  Box,
  Camera,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  FolderOpen,
  Grid as GridIcon,
  Layers,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  Save,
  Scissors,
  SkipBack,
  SkipForward,
  Sparkles,
  Trash2,
  Zap,
} from "lucide-react";
import { housePlansApi, projectsApi } from "../api/services";
import { studio3dApi } from "../api/studio3d";
import { StudioScene3D, type StudioViewportHandle } from "../components/studio/StudioScene3D";
import { Badge, LoadingSpinner, StatusAlert } from "../components/ui/Common";
import { ErrorBoundary } from "../components/ui/ErrorBoundary";
import type { HousePlanResult, Project } from "../types";
import type {
  BuildingConfigInput,
  Direction,
  ExteriorStyle,
  RoofType,
  StaircaseLoc,
  StudioComponent,
  StudioModelListItem,
  StudioModelResponse,
  StudioTab,
  ViewPreset,
  VisualMode,
  WindowDensity,
} from "../types/studio3d";
import { formatDate, formatNumber } from "../utils/formatters";

const DEFAULT_CONFIG: BuildingConfigInput = {
  title: "BuildWise 3D Residence Concept",
  project_id: null,
  house_plan_id: null,
  unit_system: "feet",
  num_floors: 2,
  floor_height_ft: 10,
  bedrooms: 3,
  bathrooms: 3,
  kitchens: 1,
  living_areas: 2,
  bedroom_width_ft: 12,
  bedroom_length_ft: 13,
  living_width_ft: 16,
  living_length_ft: 18,
  kitchen_width_ft: 10,
  kitchen_length_ft: 12,
  bathroom_width_ft: 6,
  bathroom_length_ft: 8,
  staircase_location: "center",
  door_side: "south",
  window_density: "standard",
  has_balcony: true,
  balcony_depth_ft: 4.5,
  roof_type: "flat",
  exterior_style: "modern",
  site: {
    plot_length_ft: 60,
    plot_width_ft: 40,
    orientation: "north",
    road_facing_direction: "south",
    boundary_wall_height_ft: 5.5,
    building_offset_x_ft: 0,
    building_offset_z_ft: 0,
    parking_spaces: 1,
    parking_width_ft: 11,
    parking_length_ft: 18,
    garden_area_sqft: 240,
    entrance_side: "south",
  },
};

export const Studio3DPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const viewportRef = useRef<StudioViewportHandle | null>(null);
  const viewportWrapRef = useRef<HTMLDivElement | null>(null);

  const [config, setConfig] = useState<BuildingConfigInput>(DEFAULT_CONFIG);
  const [model, setModel] = useState<StudioModelResponse | null>(null);
  const [savedModels, setSavedModels] = useState<StudioModelListItem[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [housePlans, setHousePlans] = useState<HousePlanResult[]>([]);

  const [activeTab, setActiveTab] = useState<StudioTab>("site");
  const [viewPreset, setViewPreset] = useState<ViewPreset>("isometric");
  const [visualMode, setVisualMode] = useState<VisualMode>("material");
  const [selectedFloor, setSelectedFloor] = useState<number | "all">("all");
  const [showWalls, setShowWalls] = useState(true);
  const [showRoof, setShowRoof] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [showGrid, setShowGrid] = useState(true);
  const [cutawayMode, setCutawayMode] = useState(false);
  const [progressOverlay, setProgressOverlay] = useState(false);
  const [lowPerfMode, setLowPerfMode] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const [activeStage, setActiveStage] = useState(12);
  const [compareStage, setCompareStage] = useState<number | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [simSpeed, setSimSpeed] = useState<0.5 | 1 | 2>(1);

  const [selectedComp, setSelectedComp] = useState<StudioComponent | null>(null);
  const [selectedCompIdx, setSelectedCompIdx] = useState<number | null>(null);
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiRunning, setAiRunning] = useState(false);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const planIdParam = searchParams.get("planId");
        const [projList, planList, modelList] = await Promise.all([
          projectsApi.list(),
          housePlansApi.list(),
          studio3dApi.listModels(),
        ]);
        setProjects(projList);
        setHousePlans(planList);
        setSavedModels(modelList);
        if (planIdParam) {
          const imported = await studio3dApi.importFromHousePlan(planIdParam);
          setModel(imported);
          setConfig(imported.config);
          setSavedModels(await studio3dApi.listModels());
          setSuccess("Imported House Plan into 3D Construction Studio.");
        } else {
          const preview = await studio3dApi.generate({ config: DEFAULT_CONFIG, save: false });
          setModel(preview);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to initialize 3D Construction Studio.");
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, [searchParams]);

  // Animation loop for 12-stage construction simulator
  useEffect(() => {
    if (!isPlaying) return;
    const intervalMs = Math.round(1400 / simSpeed);
    const timer = window.setInterval(() => {
      setActiveStage((prev) => {
        if (prev >= 12) {
          setIsPlaying(false);
          return 12;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, simSpeed]);

  const handleGenerate = async (save: boolean) => {
    setGenerating(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await studio3dApi.generate({
        config,
        save,
        change_summary: save ? "Saved 3D studio configuration" : "Preview update",
      });
      setModel(res);
      setSelectedComp(null);
      setSelectedCompIdx(null);
      if (save) {
        setSuccess("3D site and building model saved to database.");
        setSavedModels(await studio3dApi.listModels());
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to generate 3D model.");
    } finally {
      setGenerating(false);
    }
  };

  const handleImportPlan = async (planId: string) => {
    if (!planId) return;
    setGenerating(true);
    setError(null);
    try {
      const loaded = await studio3dApi.importFromHousePlan(planId);
      setModel(loaded);
      setConfig(loaded.config);
      setSavedModels(await studio3dApi.listModels());
      setSuccess("Imported Smart House Plan directly into 3D Construction Studio.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to import house plan.");
    } finally {
      setGenerating(false);
    }
  };

  const handleLoadSaved = async (modelId: string) => {
    setGenerating(true);
    setError(null);
    try {
      const loaded = await studio3dApi.getModel(modelId);
      setModel(loaded);
      setConfig(loaded.config);
      setActiveStage(loaded.progress.current_stage_number || 12);
      setSelectedComp(null);
      setSelectedCompIdx(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load saved 3D model.");
    } finally {
      setGenerating(false);
    }
  };

  const handleAiModify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiPrompt.trim() || aiRunning) return;
    setAiRunning(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await studio3dApi.aiModify({
        config,
        instruction: aiPrompt.trim(),
        building_model_id: model?.id ?? null,
        save_version: Boolean(model?.id),
      });
      setConfig(res.config);
      setModel((prev) => ({
        ...(prev ?? res),
        ...res,
        id: res.model_id ?? prev?.id ?? null,
      }));
      if (res.model_id) {
        const refreshed = await studio3dApi.getModel(res.model_id);
        setModel(refreshed);
      }
      setAiPrompt("");
      setSuccess(`AI modification applied: ${String(res.patch?.summary ?? "Updated 3D model")}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI design modification failed.");
    } finally {
      setAiRunning(false);
    }
  };

  const handleSyncProgress = async (stageNum: number, completed: number[]) => {
    if (!model?.id) {
      setError("Save the 3D model first to sync stage progress with PostgreSQL & Monitoring.");
      return;
    }
    try {
      const updated = await studio3dApi.updateProgress(model.id, {
        current_stage_number: stageNum,
        completed_stages: completed,
        notes: `Updated via 3D Studio to Stage ${stageNum}`,
        sync_project_monitoring: true,
      });
      setModel(updated);
      setActiveStage(stageNum);
      setSuccess(`Synced Stage ${stageNum} progress with project monitoring.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to sync progress.");
    }
  };

  const handleExport = async (binary: boolean) => {
    if (!viewportRef.current) return;
    try {
      const blob = await viewportRef.current.exportModel(binary);
      const ext = binary ? "glb" : "gltf";
      const filename = `${config.title.replace(/\s+/g, "_")}.${ext}`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);

      if (model?.id) {
        await studio3dApi.recordAsset(model.id, {
          asset_format: ext,
          filename,
          file_size_bytes: blob.size,
          metadata_json: { stage: activeStage, unit_system: config.unit_system },
        });
        setModel(await studio3dApi.getModel(model.id));
      }
      setSuccess(`Exported ${filename} (${(blob.size / 1024).toFixed(1)} KB).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "3D export failed.");
    }
  };

  const handleScreenshot = async () => {
    const dataUrl = viewportRef.current?.captureScreenshot();
    if (!dataUrl) return;
    const filename = `${config.title.replace(/\s+/g, "_")}_stage${activeStage}.png`;
    const a = document.createElement("a");
    a.href = dataUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();

    if (model?.id) {
      await studio3dApi.recordAsset(model.id, {
        asset_format: "png",
        filename,
        file_size_bytes: Math.round((dataUrl.length * 3) / 4),
        metadata_json: { view_preset: viewPreset, stage: activeStage },
      });
      setModel(await studio3dApi.getModel(model.id));
    }
  };

  const toggleFullscreen = async () => {
    if (!viewportWrapRef.current) return;
    if (!document.fullscreenElement) {
      await viewportWrapRef.current.requestFullscreen();
      setIsFullscreen(true);
    } else {
      await document.exitFullscreen();
      setIsFullscreen(false);
    }
  };

  if (loading || !model) {
    return <LoadingSpinner label="Initializing BuildWise 3D Construction Studio..." />;
  }

  const currentStageMeta =
    model.simulation_stages.find((s) => s.stage_number === activeStage) ??
    model.simulation_stages[0];
  const compareStageMeta = compareStage
    ? model.simulation_stages.find((s) => s.stage_number === compareStage)
    : null;

  return (
    <div className="space-y-4">
      {/* Header + Disclaimer */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-navy-900">
              3D Construction Studio
            </h1>
            <Badge variant="orange">Interactive BIM-Style Visualization</Badge>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            Procedural 3D site & building generator, 12-stage construction simulator, material visualizer, and GLB export.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleGenerate(false)}
            disabled={generating}
            className="bw-btn-secondary py-2 text-xs"
          >
            <Box className="h-3.5 w-3.5" />
            {generating ? "Updating..." : "Refresh 3D"}
          </button>
          <button
            type="button"
            onClick={() => void handleGenerate(true)}
            disabled={generating}
            className="bw-btn-primary py-2 text-xs"
          >
            <Save className="h-3.5 w-3.5" />
            Save 3D Model
          </button>
          <button
            type="button"
            onClick={() => void handleExport(true)}
            className="bw-btn-secondary py-2 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Export .GLB
          </button>
          <button
            type="button"
            onClick={() => void handleExport(false)}
            className="bw-btn-secondary py-2 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            .GLTF
          </button>
          {model.id && (
            <button
              type="button"
              onClick={() => void studio3dApi.downloadReportPdf(model.id!, model.title)}
              className="bw-btn-secondary py-2 text-xs"
            >
              <FileText className="h-3.5 w-3.5" />
              PDF Report
            </button>
          )}
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-amber-300/80 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <span>
          <strong>Preliminary Architectural Visualization:</strong> {model.disclaimer}
        </span>
      </div>

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {success && <StatusAlert type="success" message={success} onDismiss={() => setSuccess(null)} />}

      {/* Studio 3-Column Workspace */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* LEFT PANEL: Config & Sub-modules */}
        <div className="bw-card flex flex-col overflow-hidden lg:col-span-3">
          <div className="grid grid-cols-3 gap-1 border-b border-slate-200 bg-navy-900 p-2 text-[11px] font-semibold">
            {(
              [
                { id: "site", label: "Site" },
                { id: "building", label: "Building" },
                { id: "simulation", label: "Simulate" },
                { id: "floors", label: "Floors" },
                { id: "materials", label: "Materials" },
                { id: "progress", label: "Sync & AI" },
              ] as Array<{ id: StudioTab; label: string }>
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-lg px-2 py-1.5 transition ${
                  activeTab === tab.id
                    ? "bg-accent-500 text-white"
                    : "text-slate-300 hover:bg-white/10 hover:text-white"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="max-h-[540px] flex-1 space-y-3.5 overflow-y-auto p-4 text-xs">
            {activeTab === "site" && (
              <>
                <div className="font-bold text-navy-900">Module A — Construction Site</div>
                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Model Title</label>
                  <input
                    value={config.title}
                    onChange={(e) => setConfig({ ...config, title: e.target.value })}
                    className="bw-input py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Plot Width (ft)</label>
                    <input
                      type="number"
                      min={15}
                      max={400}
                      value={config.site.plot_width_ft}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, plot_width_ft: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Plot Length (ft)</label>
                    <input
                      type="number"
                      min={20}
                      max={400}
                      value={config.site.plot_length_ft}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, plot_length_ft: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                </div>
                <div className="rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600">
                  Plot Area:{" "}
                  <strong>
                    {formatNumber(config.site.plot_width_ft * config.site.plot_length_ft)} sq ft
                  </strong>{" "}
                  • Open Space:{" "}
                  <strong>{formatNumber(model.site_geometry_json.open_space_sqft)} sq ft</strong>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Orientation</label>
                    <select
                      value={config.site.orientation}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, orientation: e.target.value as Direction },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="north">North</option>
                      <option value="south">South</option>
                      <option value="east">East</option>
                      <option value="west">West</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Road Facing</label>
                    <select
                      value={config.site.road_facing_direction}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: {
                            ...config.site,
                            road_facing_direction: e.target.value as Direction,
                          },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="south">South</option>
                      <option value="north">North</option>
                      <option value="east">East</option>
                      <option value="west">West</option>
                    </select>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Parking Bays</label>
                    <input
                      type="number"
                      min={0}
                      max={6}
                      value={config.site.parking_spaces}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, parking_spaces: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Garden (sq ft)</label>
                    <input
                      type="number"
                      min={0}
                      max={10000}
                      value={config.site.garden_area_sqft}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, garden_area_sqft: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Offset X (ft)</label>
                    <input
                      type="number"
                      step={1}
                      value={config.site.building_offset_x_ft}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, building_offset_x_ft: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Offset Z (ft)</label>
                    <input
                      type="number"
                      step={1}
                      value={config.site.building_offset_z_ft}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          site: { ...config.site, building_offset_z_ft: Number(e.target.value) },
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void handleGenerate(false)}
                  className="bw-btn-primary w-full py-2 text-xs"
                >
                  Apply Site Geometry
                </button>
              </>
            )}

            {activeTab === "building" && (
              <>
                <div className="font-bold text-navy-900">Module B — Building Generator</div>
                {housePlans.length > 0 && (
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">
                      Import from House Planner
                    </label>
                    <select
                      defaultValue=""
                      onChange={(e) => void handleImportPlan(e.target.value)}
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="">Select saved house plan...</option>
                      {housePlans.map((pl) => (
                        <option key={pl.id} value={pl.id}>
                          {pl.title} ({pl.bedrooms} BHK)
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Floors</label>
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={config.num_floors}
                      onChange={(e) => setConfig({ ...config, num_floors: Number(e.target.value) })}
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Floor Ht (ft)</label>
                    <input
                      type="number"
                      min={8.5}
                      max={14}
                      step={0.5}
                      value={config.floor_height_ft}
                      onChange={(e) =>
                        setConfig({ ...config, floor_height_ft: Number(e.target.value) })
                      }
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Bedrooms</label>
                    <input
                      type="number"
                      min={1}
                      max={12}
                      value={config.bedrooms}
                      onChange={(e) => setConfig({ ...config, bedrooms: Number(e.target.value) })}
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Bathrooms</label>
                    <input
                      type="number"
                      min={1}
                      max={12}
                      value={config.bathrooms}
                      onChange={(e) => setConfig({ ...config, bathrooms: Number(e.target.value) })}
                      className="bw-input py-1.5 text-xs"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Roof Type</label>
                    <select
                      value={config.roof_type}
                      onChange={(e) =>
                        setConfig({ ...config, roof_type: e.target.value as RoofType })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="flat">Flat Parapet</option>
                      <option value="gable">Gable Pitched</option>
                      <option value="hip">Hip Pitched</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Exterior Style</label>
                    <select
                      value={config.exterior_style}
                      onChange={(e) =>
                        setConfig({ ...config, exterior_style: e.target.value as ExteriorStyle })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="modern">Modern</option>
                      <option value="classic">Classic Warm</option>
                      <option value="minimal">Minimalist</option>
                      <option value="tropical">Tropical Timber</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Staircase</label>
                    <select
                      value={config.staircase_location}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          staircase_location: e.target.value as StaircaseLoc,
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="center">Center</option>
                      <option value="left">Left</option>
                      <option value="right">Right</option>
                      <option value="rear">Rear</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Windows</label>
                    <select
                      value={config.window_density}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          window_density: e.target.value as WindowDensity,
                        })
                      }
                      className="bw-input py-1.5 text-xs"
                    >
                      <option value="low">Low</option>
                      <option value="standard">Standard</option>
                      <option value="high">High</option>
                    </select>
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2">
                  <span className="font-semibold text-slate-700">Upper Balconies</span>
                  <input
                    type="checkbox"
                    checked={config.has_balcony}
                    onChange={(e) => setConfig({ ...config, has_balcony: e.target.checked })}
                  />
                </div>

                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Display Units</label>
                  <select
                    value={config.unit_system}
                    onChange={(e) =>
                      setConfig({ ...config, unit_system: e.target.value as "feet" | "meters" })
                    }
                    className="bw-input py-1.5 text-xs"
                  >
                    <option value="feet">Feet (ft / sq ft)</option>
                    <option value="meters">Meters (m)</option>
                  </select>
                </div>

                <button
                  type="button"
                  onClick={() => void handleGenerate(false)}
                  className="bw-btn-primary w-full py-2 text-xs"
                >
                  Rebuild 3D Building
                </button>
              </>
            )}

            {activeTab === "simulation" && (
              <>
                <div className="font-bold text-navy-900">Module C — 12-Stage Simulator</div>
                <p className="text-[11px] text-slate-500">
                  Step through the unified 3D building from raw plot to handover finish.
                </p>
                <div className="space-y-1.5">
                  {model.simulation_stages.map((st) => (
                    <button
                      key={st.stage_number}
                      type="button"
                      onClick={() => {
                        setIsPlaying(false);
                        setActiveStage(st.stage_number);
                      }}
                      className={`flex w-full items-center justify-between rounded-xl border px-3 py-2 text-left transition ${
                        activeStage === st.stage_number
                          ? "border-accent-500 bg-accent-50 font-bold text-navy-900"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <span>
                        {st.stage_number}. {st.name}
                      </span>
                      <span className="text-[10px] text-slate-400">
                        {st.visual_state_json.progress_weight}%
                      </span>
                    </button>
                  ))}
                </div>
                <div>
                  <label className="mb-1 block font-semibold text-slate-600">
                    Compare With Stage
                  </label>
                  <select
                    value={compareStage ?? ""}
                    onChange={(e) =>
                      setCompareStage(e.target.value ? Number(e.target.value) : null)
                    }
                    className="bw-input py-1.5 text-xs"
                  >
                    <option value="">None (Single Stage View)</option>
                    {model.simulation_stages.map((s) => (
                      <option key={s.stage_number} value={s.stage_number}>
                        Stage {s.stage_number}: {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

            {activeTab === "floors" && (
              <>
                <div className="font-bold text-navy-900">Floor & Room Explorer</div>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => setSelectedFloor("all")}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                      selectedFloor === "all"
                        ? "bg-navy-900 text-white"
                        : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    All Floors
                  </button>
                  {model.floors.map((fl) => (
                    <button
                      key={fl.floor_number}
                      type="button"
                      onClick={() => setSelectedFloor(fl.floor_number)}
                      className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                        selectedFloor === fl.floor_number
                          ? "bg-accent-500 text-white"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {fl.label}
                    </button>
                  ))}
                </div>
                <div className="space-y-2">
                  {model.floors
                    .filter((fl) => selectedFloor === "all" || fl.floor_number === selectedFloor)
                    .map((fl) => (
                      <div key={fl.floor_number} className="rounded-xl border border-slate-200 p-2.5">
                        <div className="font-bold text-navy-900">
                          {fl.label} ({formatNumber(fl.slab_area_sqft)} sq ft)
                        </div>
                        <ul className="mt-1.5 space-y-1 text-[11px] text-slate-600">
                          {fl.rooms.map((rm) => (
                            <li key={rm.name} className="flex justify-between">
                              <span>{rm.name}</span>
                              <span className="font-semibold text-navy-900">
                                {rm.width_ft.toFixed(1)}×{rm.length_ft.toFixed(1)} ft
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                </div>
              </>
            )}

            {activeTab === "materials" && (
              <>
                <div className="font-bold text-navy-900">Module E — Material Visualizer</div>
                <div className="grid grid-cols-2 gap-1.5">
                  {(
                    [
                      { id: "material", label: "Material PBR" },
                      { id: "architectural", label: "Architectural" },
                      { id: "structural", label: "Structural" },
                      { id: "wireframe", label: "Wireframe" },
                    ] as Array<{ id: VisualMode; label: string }>
                  ).map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setVisualMode(m.id)}
                      className={`rounded-lg border px-2.5 py-2 font-semibold ${
                        visualMode === m.id
                          ? "border-accent-500 bg-accent-50 text-accent-600"
                          : "border-slate-200 text-slate-700"
                      }`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
                <div className="space-y-1.5">
                  {Object.entries(model.materials).map(([key, mat]) => (
                    <div
                      key={key}
                      className="flex items-center justify-between rounded-lg border border-slate-200 px-2.5 py-1.5"
                    >
                      <div className="flex items-center gap-2">
                        <span
                          className="h-3.5 w-3.5 rounded border border-slate-300"
                          style={{ backgroundColor: mat.color }}
                        />
                        <span className="text-[11px] font-medium text-navy-900">{mat.label}</span>
                      </div>
                      <span className="text-[10px] text-slate-400">R:{mat.roughness}</span>
                    </div>
                  ))}
                </div>
                <p className="text-[10px] text-slate-500">
                  Visual material assignments illustrate appearance only and do not certify structural suitability.
                </p>
              </>
            )}

            {activeTab === "progress" && (
              <>
                <div className="font-bold text-navy-900">Module F & G — Progress & AI</div>
                <div>
                  <label className="mb-1 block font-semibold text-slate-600">
                    Link Construction Project
                  </label>
                  <select
                    value={config.project_id ?? ""}
                    onChange={(e) =>
                      setConfig({ ...config, project_id: e.target.value || null })
                    }
                    className="bw-input py-1.5 text-xs"
                  >
                    <option value="">Standalone 3D Concept</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2">
                  <span className="font-semibold text-slate-700">3D Progress Overlay</span>
                  <input
                    type="checkbox"
                    checked={progressOverlay}
                    onChange={(e) => setProgressOverlay(e.target.checked)}
                  />
                </div>

                <div className="rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600">
                  <div>
                    Active Stage: <strong>Stage {activeStage}</strong> • Completion:{" "}
                    <strong>{model.progress.completion_pct.toFixed(0)}%</strong>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      void handleSyncProgress(
                        activeStage,
                        Array.from({ length: activeStage }, (_, i) => i + 1)
                      )
                    }
                    className="bw-btn-secondary mt-2 w-full py-1.5 text-[11px]"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                    Mark Stages 1–{activeStage} Completed
                  </button>
                </div>

                <form onSubmit={handleAiModify} className="space-y-2 border-t border-slate-200 pt-3">
                  <div className="flex items-center gap-1.5 font-bold text-navy-900">
                    <Bot className="h-4 w-4 text-accent-500" />
                    AI Design Modification
                  </div>
                  <textarea
                    rows={3}
                    value={aiPrompt}
                    onChange={(e) => setAiPrompt(e.target.value)}
                    placeholder='e.g., "Add another bedroom, change roof to gable, and add 2 parking spaces"'
                    className="bw-input text-xs"
                  />
                  <button
                    type="submit"
                    disabled={aiRunning || !aiPrompt.trim()}
                    className="bw-btn-primary w-full py-2 text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {aiRunning ? "Applying AI Patch..." : "Modify 3D Model with AI"}
                  </button>
                </form>
              </>
            )}
          </div>
        </div>

        {/* CENTER PANEL: Toolbar + 3D Viewport */}
        <div
          ref={viewportWrapRef}
          className="bw-card flex flex-col overflow-hidden bg-navy-950 lg:col-span-6"
        >
          {/* 3D Viewport Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 bg-navy-900 px-3 py-2 text-xs text-slate-200">
            <div className="flex flex-wrap items-center gap-1">
              {(["isometric", "exterior", "interior", "top", "front", "side"] as ViewPreset[]).map(
                (preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setViewPreset(preset)}
                    className={`rounded-lg px-2 py-1 text-[11px] font-semibold capitalize transition ${
                      viewPreset === preset
                        ? "bg-accent-500 text-white"
                        : "text-slate-300 hover:bg-white/10"
                    }`}
                  >
                    {preset}
                  </button>
                )
              )}
            </div>

            <div className="flex flex-wrap items-center gap-1">
              <button
                type="button"
                onClick={() => setCutawayMode(!cutawayMode)}
                className={`rounded-lg p-1.5 ${
                  cutawayMode ? "bg-accent-500 text-white" : "hover:bg-white/10"
                }`}
                title="Cutaway / Interior Inspection"
              >
                <Scissors className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setShowWalls(!showWalls)}
                className={`rounded-lg px-2 py-1 text-[11px] ${
                  showWalls ? "bg-white/15 text-white" : "text-slate-400"
                }`}
                title="Toggle Walls"
              >
                Walls
              </button>
              <button
                type="button"
                onClick={() => setShowRoof(!showRoof)}
                className={`rounded-lg px-2 py-1 text-[11px] ${
                  showRoof ? "bg-white/15 text-white" : "text-slate-400"
                }`}
                title="Toggle Roof"
              >
                Roof
              </button>
              <button
                type="button"
                onClick={() => setShowLabels(!showLabels)}
                className={`rounded-lg p-1.5 ${
                  showLabels ? "bg-white/15 text-white" : "text-slate-400"
                }`}
                title="Toggle Dimension & Room Labels"
              >
                <Eye className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setShowGrid(!showGrid)}
                className={`rounded-lg p-1.5 ${
                  showGrid ? "bg-white/15 text-white" : "text-slate-400"
                }`}
                title="Toggle Grid"
              >
                <GridIcon className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setLowPerfMode(!lowPerfMode)}
                className={`rounded-lg p-1.5 ${
                  lowPerfMode ? "bg-amber-500 text-white" : "hover:bg-white/10"
                }`}
                title="Simplified Low-Performance Rendering Mode"
              >
                <Zap className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => viewportRef.current?.resetCamera()}
                className="rounded-lg p-1.5 hover:bg-white/10"
                title="Reset Camera"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => void handleScreenshot()}
                className="rounded-lg p-1.5 hover:bg-white/10"
                title="Capture PNG Screenshot"
              >
                <Camera className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => void toggleFullscreen()}
                className="rounded-lg p-1.5 hover:bg-white/10"
                title="Fullscreen"
              >
                {isFullscreen ? (
                  <Minimize2 className="h-3.5 w-3.5" />
                ) : (
                  <Maximize2 className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          </div>

          {/* 3D WebGL Canvas */}
          <div className="relative h-[490px] w-full flex-1">
            <ErrorBoundary fallbackTitle="WebGL 3D Viewport unavailable on this device">
              <StudioScene3D
                ref={viewportRef}
                model={model}
                activeStage={activeStage}
                compareStage={compareStage}
                viewPreset={viewPreset}
                visualMode={visualMode}
                selectedFloor={selectedFloor}
                showWalls={showWalls}
                showRoof={showRoof}
                showLabels={showLabels}
                showGrid={showGrid}
                cutawayMode={cutawayMode}
                progressOverlay={progressOverlay}
                lowPerfMode={lowPerfMode}
                selectedComponentIdx={selectedCompIdx}
                onSelectComponent={(comp, idx) => {
                  setSelectedComp(comp);
                  setSelectedCompIdx(idx);
                }}
              />
            </ErrorBoundary>
            <div className="pointer-events-none absolute left-3 top-3 rounded-lg bg-navy-950/80 px-2.5 py-1.5 text-[11px] text-slate-200 backdrop-blur">
              <span className="font-bold text-accent-400">Stage {activeStage}/12:</span>{" "}
              {currentStageMeta?.name}
            </div>
            {compareStageMeta && (
              <div className="pointer-events-none absolute right-3 top-3 rounded-lg bg-navy-950/85 px-2.5 py-1.5 text-[11px] text-slate-200 ring-1 ring-accent-500/40">
                Compare Stage {compareStageMeta.stage_number} ({compareStageMeta.visual_state_json.progress_weight}%):{" "}
                {compareStageMeta.name} vs. Stage {activeStage} ({currentStageMeta?.visual_state_json.progress_weight}%)
              </div>
            )}
          </div>
        </div>

        {/* RIGHT PANEL: Properties Inspector, Saved Models & Versions */}
        <div className="bw-card flex max-h-[595px] flex-col space-y-4 overflow-y-auto p-4 text-xs lg:col-span-3">
          <div>
            <h2 className="text-sm font-bold text-navy-900">Properties Inspector</h2>
            {selectedComp ? (
              <div className="mt-2 space-y-1.5 rounded-xl border border-accent-500/40 bg-accent-50/40 p-3">
                <div className="font-bold text-navy-900">{selectedComp.label}</div>
                <div className="text-slate-600">
                  Type: <span className="font-semibold">{selectedComp.component_type}</span>
                </div>
                <div className="text-slate-600">
                  Material:{" "}
                  <span className="font-semibold">
                    {model.materials[selectedComp.material_key]?.label ?? selectedComp.material_key}
                  </span>
                </div>
                <div className="text-slate-600">
                  Stage Introduced: <strong>Stage {selectedComp.stage_number}</strong>
                </div>
                <div className="text-slate-600">
                  Dimensions (W×H×D):{" "}
                  <strong>
                    {selectedComp.geometry_json.w} × {selectedComp.geometry_json.h} ×{" "}
                    {selectedComp.geometry_json.d} ft
                  </strong>
                </div>
              </div>
            ) : (
              <p className="mt-1.5 text-slate-500">
                Click any element in the 3D scene to inspect its dimensions, stage, and material.
              </p>
            )}
          </div>

          <div className="border-t border-slate-200 pt-3">
            <div className="font-bold text-navy-900">Building Summary</div>
            <div className="mt-1.5 grid grid-cols-2 gap-2 text-[11px]">
              <div className="rounded-lg bg-slate-50 p-2">
                <span className="text-slate-500">Footprint</span>
                <div className="font-bold text-navy-900">
                  {model.building_metadata.building_width_ft} ×{" "}
                  {model.building_metadata.building_length_ft} ft
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <span className="text-slate-500">Built-up Area</span>
                <div className="font-bold text-navy-900">
                  {formatNumber(model.building_metadata.total_built_up_sqft)} sq ft
                </div>
              </div>
            </div>
          </div>

          <div className="border-t border-slate-200 pt-3">
            <div className="mb-2 flex items-center gap-1.5 font-bold text-navy-900">
              <FolderOpen className="h-3.5 w-3.5 text-accent-500" />
              Saved 3D Models
            </div>
            {savedModels.length > 0 ? (
              <div className="space-y-1.5">
                {savedModels.map((item) => (
                  <div
                    key={item.id}
                    className={`flex items-center justify-between rounded-xl border p-2 ${
                      model.id === item.id ? "border-accent-500 bg-accent-50/40" : "border-slate-200"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void handleLoadSaved(item.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="truncate font-semibold text-navy-900">{item.title}</div>
                      <div className="text-[10px] text-slate-400">
                        {item.num_floors}F • {item.roof_type} • {formatDate(item.updated_at)}
                      </div>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await studio3dApi.deleteModel(item.id);
                        setSavedModels((prev) => prev.filter((x) => x.id !== item.id));
                      }}
                      className="ml-1 rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-slate-500">Click "Save 3D Model" to store in database.</p>
            )}
          </div>

          {model.versions.length > 0 && (
            <div className="border-t border-slate-200 pt-3">
              <div className="mb-1.5 flex items-center gap-1.5 font-bold text-navy-900">
                <Layers className="h-3.5 w-3.5 text-accent-500" />
                Model Versions
              </div>
              <ul className="space-y-1 text-[11px] text-slate-600">
                {model.versions.slice(0, 5).map((v) => (
                  <li key={v.id} className="rounded bg-slate-50 px-2 py-1">
                    <strong>v{v.version_number}:</strong> {v.change_summary}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {/* BOTTOM CONSTRUCTION SIMULATION TIMELINE */}
      <div className="bw-card p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setIsPlaying(false);
                setActiveStage((s) => Math.max(1, s - 1));
              }}
              className="bw-btn-secondary p-2"
              title="Previous Stage"
            >
              <SkipBack className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => {
                if (!isPlaying && activeStage >= 12) setActiveStage(1);
                setIsPlaying(!isPlaying);
              }}
              className="bw-btn-primary px-4 py-2 text-xs"
            >
              {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
              {isPlaying ? "Pause" : activeStage === 12 ? "Replay Simulation" : "Play / Resume"}
            </button>
            <button
              type="button"
              onClick={() => {
                setIsPlaying(false);
                setActiveStage((s) => Math.min(12, s + 1));
              }}
              className="bw-btn-secondary p-2"
              title="Next Stage"
            >
              <SkipForward className="h-4 w-4" />
            </button>
            <select
              value={simSpeed}
              onChange={(e) => setSimSpeed(Number(e.target.value) as 0.5 | 1 | 2)}
              className="bw-input w-24 py-1.5 text-xs font-semibold"
              aria-label="Simulation Speed"
            >
              <option value={0.5}>0.5× Speed</option>
              <option value={1}>1× Speed</option>
              <option value={2}>2× Speed</option>
            </select>
          </div>

          <div className="text-xs text-slate-600">
            <strong className="text-navy-900">
              Stage {activeStage}: {currentStageMeta?.name}
            </strong>{" "}
            — {currentStageMeta?.description}
          </div>
        </div>

        <input
          type="range"
          min={1}
          max={12}
          value={activeStage}
          onChange={(e) => {
            setIsPlaying(false);
            setActiveStage(Number(e.target.value));
          }}
          className="mt-3 w-full accent-accent-500"
        />

        <div className="mt-2 grid grid-cols-4 gap-1.5 sm:grid-cols-6 lg:grid-cols-12">
          {model.simulation_stages.map((st) => (
            <button
              key={st.stage_number}
              type="button"
              onClick={() => {
                setIsPlaying(false);
                setActiveStage(st.stage_number);
              }}
              className={`rounded-lg px-2 py-1.5 text-center text-[11px] font-semibold transition ${
                st.stage_number === activeStage
                  ? "bg-accent-500 text-white shadow-sm"
                  : st.stage_number < activeStage
                  ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-500/20"
                  : "bg-slate-100 text-slate-500 hover:bg-slate-200"
              }`}
              title={st.name}
            >
              S{st.stage_number}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
