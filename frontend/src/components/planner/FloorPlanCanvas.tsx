import React, { useState } from "react";
import type { FloorLayout } from "../../types";

const ROOM_COLORS: Record<string, { fill: string; stroke: string; text: string }> = {
  living: { fill: "#EFF6FF", stroke: "#1E3A8A", text: "#1E3A8A" },
  bedroom: { fill: "#FFF7ED", stroke: "#EA580C", text: "#9A3412" },
  kitchen: { fill: "#ECFDF5", stroke: "#047857", text: "#065F46" },
  bathroom: { fill: "#F1F5F9", stroke: "#475569", text: "#334155" },
  circulation: { fill: "#F8FAFC", stroke: "#94A3B8", text: "#475569" },
};

export const FloorPlanCanvas: React.FC<{
  plotWidthFt: number;
  plotLengthFt: number;
  buildableWidthFt: number;
  buildableLengthFt: number;
  setbacksFt: { front: number; rear: number; left: number; right: number };
  orientation?: string;
  floors: FloorLayout[];
}> = ({ plotWidthFt, plotLengthFt, setbacksFt, orientation = "north", floors }) => {
  const [activeFloorIdx, setActiveFloorIdx] = useState(0);
  const floor = floors[activeFloorIdx] ?? floors[0];

  if (!floor) return null;

  const padding = 32;
  const maxSvgW = 620;
  const maxSvgH = 440;
  const scale = Math.min(
    (maxSvgW - padding * 2) / Math.max(plotWidthFt, 1),
    (maxSvgH - padding * 2) / Math.max(plotLengthFt, 1)
  );

  const svgW = plotWidthFt * scale + padding * 2;
  const svgH = plotLengthFt * scale + padding * 2;

  const plotX = padding;
  const plotY = padding;
  const plotW = plotWidthFt * scale;
  const plotH = plotLengthFt * scale;

  const buildX = plotX + setbacksFt.left * scale;
  const buildY = plotY + setbacksFt.rear * scale;
  const buildW = Math.max(0, (plotWidthFt - setbacksFt.left - setbacksFt.right) * scale);
  const buildH = Math.max(0, (plotLengthFt - setbacksFt.front - setbacksFt.rear) * scale);

  return (
    <div className="space-y-4">
      {floors.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {floors.map((f, idx) => (
            <button
              key={f.floor_number}
              type="button"
              onClick={() => setActiveFloorIdx(idx)}
              className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                idx === activeFloorIdx
                  ? "bg-navy-900 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {f.label} ({f.allocated_sqft.toFixed(0)} sq ft)
            </button>
          ))}
        </div>
      )}

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <svg
          viewBox={`0 0 ${svgW} ${svgH}`}
          className="mx-auto max-h-[460px] w-full max-w-[660px]"
          role="img"
          aria-label={`Preliminary 2D layout for ${floor.label}`}
        >
          {/* Plot Boundary */}
          <rect
            x={plotX}
            y={plotY}
            width={plotW}
            height={plotH}
            fill="#FFFFFF"
            stroke="#0F172A"
            strokeWidth={2}
            strokeDasharray="6 4"
          />
          <text
            x={plotX + plotW / 2}
            y={plotY - 10}
            textAnchor="middle"
            fontSize={11}
            fontWeight={600}
            fill="#334155"
          >
            Plot: {plotWidthFt} ft × {plotLengthFt} ft (Rear Setback {setbacksFt.rear} ft)
          </text>

          {/* Buildable Envelope */}
          <rect
            x={buildX}
            y={buildY}
            width={buildW}
            height={buildH}
            fill="#F8FAFC"
            stroke="#94A3B8"
            strokeWidth={1.2}
          />

          {/* Rooms */}
          {floor.rooms.map((room, idx) => {
            const palette = ROOM_COLORS[room.room_type] ?? ROOM_COLORS.circulation;
            const rx = buildX + room.x_ft * scale;
            const ry = buildY + room.y_ft * scale;
            const rw = Math.max(8, room.width_ft * scale);
            const rh = Math.max(8, room.length_ft * scale);

            return (
              <g key={`${room.name}-${idx}`}>
                <rect
                  x={rx}
                  y={ry}
                  width={rw}
                  height={rh}
                  fill={palette.fill}
                  stroke={palette.stroke}
                  strokeWidth={1.5}
                  rx={3}
                />
                {rw > 48 && rh > 28 && (
                  <>
                    <text
                      x={rx + rw / 2}
                      y={ry + rh / 2 - 4}
                      textAnchor="middle"
                      fontSize={10}
                      fontWeight={700}
                      fill={palette.text}
                    >
                      {room.name}
                    </text>
                    <text
                      x={rx + rw / 2}
                      y={ry + rh / 2 + 10}
                      textAnchor="middle"
                      fontSize={9}
                      fill="#475569"
                    >
                      {room.width_ft.toFixed(1)}′ × {room.length_ft.toFixed(1)}′
                    </text>
                  </>
                )}
              </g>
            );
          })}

          <text
            x={plotX + plotW / 2}
            y={plotY + plotH + 18}
            textAnchor="middle"
            fontSize={10}
            fontWeight={600}
            fill="#EA580C"
          >
            Front / Entry ({orientation.toUpperCase()}-Facing • Setback {setbacksFt.front} ft) — Conceptual Schematic Only
          </text>
        </svg>
      </div>
    </div>
  );
};
