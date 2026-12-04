import React, { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Grid, Html, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { GLTFExporter } from "three/examples/jsm/exporters/GLTFExporter.js";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import type {
  StudioComponent,
  StudioModelResponse,
  ViewPreset,
  VisualMode,
} from "../../types/studio3d";

export interface StudioViewportHandle {
  resetCamera: () => void;
  captureScreenshot: () => string | null;
  exportModel: (binary: boolean) => Promise<Blob>;
}

interface ViewerOptions {
  model: StudioModelResponse;
  activeStage: number;
  compareStage: number | null;
  viewPreset: ViewPreset;
  visualMode: VisualMode;
  selectedFloor: number | "all";
  showWalls: boolean;
  showRoof: boolean;
  showLabels: boolean;
  showGrid: boolean;
  cutawayMode: boolean;
  progressOverlay: boolean;
  lowPerfMode: boolean;
  selectedComponentIdx: number | null;
  onSelectComponent: (comp: StudioComponent | null, index: number | null) => void;
}

function formatLen(ft: number, unitSystem: "feet" | "meters"): string {
  if (unitSystem === "meters") {
    return `${(ft * 0.3048).toFixed(1)} m`;
  }
  return `${ft.toFixed(1)} ft`;
}

const PitchedRoofMesh: React.FC<{
  w: number;
  h: number;
  d: number;
  roofType: string;
  color: string;
  wireframe: boolean;
  opacity: number;
  onClick: (e: { stopPropagation: () => void }) => void;
}> = ({ w, h, d, roofType, color, wireframe, opacity, onClick }) => {
  const geom = useMemo(() => {
    const g = new THREE.ConeGeometry(Math.max(w, d) * 0.72, h, roofType === "hip" ? 4 : 4);
    g.rotateY(Math.PI / 4);
    g.scale(w / Math.max(w, d), 1, d / Math.max(w, d));
    return g;
  }, [w, h, d, roofType]);

  useEffect(() => () => geom.dispose(), [geom]);

  return (
    <mesh geometry={geom} position={[0, h / 2, 0]} castShadow receiveShadow onClick={onClick}>
      <meshStandardMaterial
        color={color}
        roughness={0.72}
        metalness={0.12}
        wireframe={wireframe}
        transparent={opacity < 1}
        opacity={opacity}
      />
    </mesh>
  );
};

const AnimatedComponentMesh: React.FC<{
  comp: StudioComponent;
  index: number;
  activeStage: number;
  visualMode: VisualMode;
  progressOverlay: boolean;
  completedStages: number[];
  isSelected: boolean;
  materials: StudioModelResponse["materials"];
  exteriorStyle: string;
  lowPerfMode: boolean;
  onSelect: () => void;
}> = ({
  comp,
  activeStage,
  visualMode,
  progressOverlay,
  completedStages,
  isSelected,
  materials,
  exteriorStyle,
  lowPerfMode,
  onSelect,
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const isVisible = comp.stage_number <= activeStage;
  const isNewlyActive = comp.stage_number === activeStage;

  useFrame((_, delta) => {
    if (!groupRef.current) return;
    const targetScale = isVisible ? 1 : 0.01;
    groupRef.current.scale.y = THREE.MathUtils.lerp(
      groupRef.current.scale.y,
      targetScale,
      Math.min(1, delta * 10)
    );
  });

  if (!isVisible && !progressOverlay) return null;

  const g = comp.geometry_json;
  const matDef = materials[comp.material_key] ?? {
    label: comp.material_key,
    color: "#94A3B8",
    roughness: 0.75,
    metalness: 0.08,
  };

  const styleTint =
    comp.component_type === "exterior_wall" && exteriorStyle === "classic"
      ? "#FDE68A"
      : comp.component_type === "exterior_wall" && exteriorStyle === "minimal"
      ? "#F1F5F9"
      : comp.component_type === "exterior_wall" && exteriorStyle === "tropical"
      ? "#FED7AA"
      : matDef.color;

  let color = styleTint;
  let opacity = matDef.opacity ?? 1.0;
  let wireframe = visualMode === "wireframe";

  if (visualMode === "architectural") {
    if (comp.component_type === "exterior_wall" || comp.component_type === "interior_wall") {
      color = "#F8FAFC";
    } else if (comp.component_type === "roof" || comp.component_type === "parapet") {
      color = "#334155";
    }
  } else if (visualMode === "structural") {
    const isStruct = ["foundation", "plinth", "slab", "column", "beam", "staircase"].includes(
      comp.component_type
    );
    if (!isStruct) {
      opacity = 0.16;
      wireframe = true;
    } else {
      color = "#F97316";
    }
  }

  if (progressOverlay) {
    if (completedStages.includes(comp.stage_number) || comp.stage_number < activeStage) {
      color = "#10B981";
    } else if (comp.stage_number === activeStage) {
      color = "#F97316";
    } else {
      color = "#94A3B8";
      opacity = 0.2;
      wireframe = true;
    }
  }

  if (isSelected) {
    color = "#FB923C";
  } else if (isNewlyActive && !progressOverlay && visualMode !== "wireframe") {
    // Subtle warm highlight on currently building components
    color = comp.component_type === "window" ? matDef.color : color;
  }

  return (
    <group ref={groupRef} position={[g.x, g.y, g.z]} name={comp.label}>
      {g.shape === "pitched_roof" ? (
        <PitchedRoofMesh
          w={g.w}
          h={g.h}
          d={g.d}
          roofType={g.roof_type ?? "gable"}
          color={color}
          wireframe={wireframe}
          opacity={opacity}
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
        />
      ) : (
        <mesh
          castShadow={!lowPerfMode}
          receiveShadow={!lowPerfMode}
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
        >
          <boxGeometry args={[g.w, g.h, g.d]} />
          <meshStandardMaterial
            color={color}
            roughness={matDef.roughness}
            metalness={matDef.metalness}
            wireframe={wireframe}
            transparent={opacity < 1}
            opacity={opacity}
          />
        </mesh>
      )}
    </group>
  );
};

const CameraRig: React.FC<{
  viewPreset: ViewPreset;
  selectedFloor: number | "all";
  plotW: number;
  plotL: number;
  totalH: number;
  controlsRef: React.RefObject<OrbitControlsImpl>;
}> = ({ viewPreset, selectedFloor, plotW, plotL, totalH, controlsRef }) => {
  const { camera } = useThree();
  const span = Math.max(plotW, plotL, 45);

  useEffect(() => {
    const targetY =
      selectedFloor !== "all" ? 2 + selectedFloor * 10 + 4 : Math.max(4, totalH * 0.35);
    const presets: Record<ViewPreset, [number, number, number]> = {
      isometric: [span * 0.95, span * 0.72, span * 0.95],
      exterior: [span * 0.8, totalH * 0.65 + 8, span * 1.05],
      interior: [0, targetY + 2, span * 0.28],
      top: [0, span * 1.45, 0.01],
      front: [0, Math.max(8, totalH * 0.45), span * 1.15],
      side: [span * 1.15, Math.max(8, totalH * 0.45), 0],
    };
    const [cx, cy, cz] = presets[viewPreset];
    camera.position.set(cx, cy, cz);
    if (controlsRef.current) {
      controlsRef.current.target.set(0, targetY, 0);
      controlsRef.current.update();
    }
  }, [viewPreset, selectedFloor, span, totalH, camera, controlsRef]);

  return null;
};

const SceneContents: React.FC<
  ViewerOptions & {
    controlsRef: React.RefObject<OrbitControlsImpl>;
    exportGroupRef: React.RefObject<THREE.Group>;
  }
> = (props) => {
  const {
    model,
    activeStage,
    viewPreset,
    visualMode,
    selectedFloor,
    showWalls,
    showRoof,
    showLabels,
    showGrid,
    cutawayMode,
    progressOverlay,
    lowPerfMode,
    selectedComponentIdx,
    onSelectComponent,
    controlsRef,
    exportGroupRef,
  } = props;

  const site = model.site_geometry_json;
  const plotW = site.plot_width_ft;
  const plotL = site.plot_length_ft;
  const wallH = site.boundary_wall_height_ft;
  const unit = model.unit_system;
  const totalH = model.building_metadata.total_height_ft || 24;

  const filteredComponents = useMemo(() => {
    return model.components.filter((comp) => {
      if (selectedFloor !== "all" && comp.floor_number > selectedFloor) {
        return false;
      }
      if (!showWalls && ["exterior_wall", "interior_wall"].includes(comp.component_type)) {
        return false;
      }
      if (!showRoof && ["roof", "parapet"].includes(comp.component_type)) {
        return false;
      }
      if (cutawayMode && comp.component_type === "exterior_wall" && comp.label.includes("South")) {
        return false;
      }
      if (cutawayMode && ["roof", "parapet"].includes(comp.component_type)) {
        return false;
      }
      return true;
    });
  }, [model.components, selectedFloor, showWalls, showRoof, cutawayMode]);

  return (
    <>
      <color attach="background" args={["#0B1324"]} />
      <ambientLight intensity={lowPerfMode ? 0.85 : 0.65} />
      <directionalLight
        position={[plotW, totalH + 40, plotL]}
        intensity={1.15}
        castShadow={!lowPerfMode}
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />

      <CameraRig
        viewPreset={viewPreset}
        selectedFloor={selectedFloor}
        plotW={plotW}
        plotL={plotL}
        totalH={totalH}
        controlsRef={controlsRef}
      />

      <OrbitControls
        ref={controlsRef}
        makeDefault
        enableDamping
        dampingFactor={0.08}
        maxPolarAngle={Math.PI / 2 - 0.02}
        minDistance={8}
        maxDistance={Math.max(plotW, plotL) * 4}
      />

      {showGrid && (
        <Grid
          args={[Math.max(plotW, plotL) * 2.5, Math.max(plotW, plotL) * 2.5]}
          cellSize={5}
          sectionSize={20}
          sectionColor="#334155"
          cellColor="#1E293B"
          position={[0, -0.04, 0]}
        />
      )}

      <group ref={exportGroupRef} onPointerMissed={() => onSelectComponent(null, null)}>
        {/* Surrounding terrain & Plot ground */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.06, 0]} receiveShadow={!lowPerfMode}>
          <planeGeometry args={[plotW + 40, plotL + 40]} />
          <meshStandardMaterial color="#1E293B" roughness={0.95} />
        </mesh>

        <mesh position={[0, -0.02, 0]} receiveShadow={!lowPerfMode}>
          <boxGeometry args={[plotW, 0.08, plotL]} />
          <meshStandardMaterial color={activeStage >= 12 ? "#CBD5E1" : "#64748B"} roughness={0.9} />
        </mesh>

        {/* Access Road */}
        {site.access_road && (
          <mesh
            position={[site.access_road.x, 0.01, site.access_road.z]}
            receiveShadow={!lowPerfMode}
          >
            <boxGeometry args={[site.access_road.w, 0.08, site.access_road.d]} />
            <meshStandardMaterial color="#334155" roughness={0.85} />
          </mesh>
        )}

        {/* Parking Zone */}
        {site.parking_zone && (
          <mesh position={[site.parking_zone.x, 0.05, site.parking_zone.z]}>
            <boxGeometry args={[site.parking_zone.w, 0.12, site.parking_zone.d]} />
            <meshStandardMaterial color="#475569" roughness={0.75} />
          </mesh>
        )}

        {/* Garden & Landscape Zone (Stages 1 & 12) */}
        {site.garden_zone && (
          <group position={[site.garden_zone.x, 0.05, site.garden_zone.z]}>
            <mesh>
              <boxGeometry args={[site.garden_zone.w, 0.12, site.garden_zone.d]} />
              <meshStandardMaterial color="#15803D" roughness={0.9} />
            </mesh>
            {activeStage >= 12 && (
              <group position={[0, 2.2, 0]}>
                <mesh position={[0, -0.8, 0]}>
                  <cylinderGeometry args={[0.35, 0.45, 2.2, 8]} />
                  <meshStandardMaterial color="#78350F" />
                </mesh>
                <mesh position={[0, 1.0, 0]}>
                  <coneGeometry args={[2.2, 3.8, 8]} />
                  <meshStandardMaterial color="#16A34A" />
                </mesh>
              </group>
            )}
          </group>
        )}

        {/* Construction Staging Area (Stages 2..11) */}
        {activeStage >= 2 && activeStage < 12 && site.construction_staging_zone && (
          <mesh
            position={[
              site.construction_staging_zone.x,
              0.3,
              site.construction_staging_zone.z,
            ]}
          >
            <boxGeometry
              args={[site.construction_staging_zone.w, 0.5, site.construction_staging_zone.d]}
            />
            <meshStandardMaterial color="#F97316" roughness={0.7} transparent opacity={0.45} />
          </mesh>
        )}

        {/* Boundary Walls (Stage 12 or wireframe outline earlier) */}
        {wallH > 0 && activeStage >= 12 && (
          <group>
            <mesh position={[0, wallH / 2, -plotL / 2]}>
              <boxGeometry args={[plotW, wallH, 0.5]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.85} />
            </mesh>
            <mesh position={[-plotW / 2, wallH / 2, 0]}>
              <boxGeometry args={[0.5, wallH, plotL]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.85} />
            </mesh>
            <mesh position={[plotW / 2, wallH / 2, 0]}>
              <boxGeometry args={[0.5, wallH, plotL]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.85} />
            </mesh>
            {/* Front wall split for entrance gate */}
            <mesh position={[-plotW * 0.28, wallH / 2, plotL / 2]}>
              <boxGeometry args={[plotW * 0.42, wallH, 0.5]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.85} />
            </mesh>
            <mesh position={[plotW * 0.28, wallH / 2, plotL / 2]}>
              <boxGeometry args={[plotW * 0.42, wallH, 0.5]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.85} />
            </mesh>
          </group>
        )}

        {/* Procedural Building Components */}
        {filteredComponents.map((comp, idx) => (
          <AnimatedComponentMesh
            key={`${comp.label}-${comp.floor_number}-${idx}`}
            comp={comp}
            index={idx}
            activeStage={activeStage}
            visualMode={visualMode}
            progressOverlay={progressOverlay}
            completedStages={model.progress.completed_stages}
            isSelected={selectedComponentIdx === idx}
            materials={model.materials}
            exteriorStyle={model.building_metadata.exterior_style}
            lowPerfMode={lowPerfMode}
            onSelect={() => onSelectComponent(comp, idx)}
          />
        ))}
      </group>

      {/* Dimension & Room Labels */}
      {showLabels && (
        <>
          <Html position={[0, 1.2, plotL / 2 + 2.5]} center distanceFactor={55}>
            <div className="whitespace-nowrap rounded-md bg-navy-900/90 px-2 py-0.5 text-[10px] font-semibold text-white shadow">
              Plot Width: {formatLen(plotW, unit)} ({site.road_facing_direction.toUpperCase()} Road)
            </div>
          </Html>
          <Html position={[plotW / 2 + 3, 1.2, 0]} center distanceFactor={55}>
            <div className="whitespace-nowrap rounded-md bg-navy-900/90 px-2 py-0.5 text-[10px] font-semibold text-white shadow">
              Length: {formatLen(plotL, unit)}
            </div>
          </Html>
          {activeStage >= 6 &&
            model.floors
              .filter((fl) => selectedFloor === "all" || fl.floor_number === selectedFloor)
              .slice(0, 1)
              .flatMap((fl) =>
                fl.rooms.map((rm) => (
                  <Html
                    key={`${fl.floor_number}-${rm.name}`}
                    position={[rm.position_x_ft, fl.elevation_ft + 4.5, rm.position_y_ft]}
                    center
                    distanceFactor={48}
                  >
                    <div className="pointer-events-none whitespace-nowrap rounded bg-white/90 px-1.5 py-0.5 text-[9px] font-bold text-navy-900 shadow ring-1 ring-slate-300">
                      {rm.name} ({formatLen(rm.width_ft, unit)} × {formatLen(rm.length_ft, unit)})
                    </div>
                  </Html>
                ))
              )}
        </>
      )}
    </>
  );
};

export const StudioScene3D = forwardRef<StudioViewportHandle, ViewerOptions>((props, ref) => {
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const exportGroupRef = useRef<THREE.Group>(null);
  const canvasDomRef = useRef<HTMLCanvasElement | null>(null);

  useImperativeHandle(ref, () => ({
    resetCamera: () => {
      if (controlsRef.current) {
        controlsRef.current.reset();
      }
    },
    captureScreenshot: () => {
      if (!canvasDomRef.current) return null;
      return canvasDomRef.current.toDataURL("image/png");
    },
    exportModel: (binary: boolean) =>
      new Promise<Blob>((resolve, reject) => {
        if (!exportGroupRef.current) {
          reject(new Error("3D scene is not ready for export."));
          return;
        }
        const exporter = new GLTFExporter();
        exporter.parse(
          exportGroupRef.current,
          (result) => {
            if (result instanceof ArrayBuffer) {
              resolve(new Blob([result], { type: "model/gltf-binary" }));
            } else {
              resolve(new Blob([JSON.stringify(result, null, 2)], { type: "model/gltf+json" }));
            }
          },
          (err) => reject(err),
          { binary }
        );
      }),
  }));

  return (
    <Canvas
      shadows={!props.lowPerfMode}
      dpr={props.lowPerfMode ? [1, 1] : [1, 2]}
      gl={{ preserveDrawingBuffer: true, antialias: !props.lowPerfMode }}
      camera={{ fov: 45, near: 0.5, far: 1200, position: [60, 45, 60] }}
      onCreated={({ gl }) => {
        canvasDomRef.current = gl.domElement;
      }}
      className="h-full w-full"
    >
      <SceneContents
        {...props}
        controlsRef={controlsRef}
        exportGroupRef={exportGroupRef}
      />
    </Canvas>
  );
});
StudioScene3D.displayName = "StudioScene3D";
