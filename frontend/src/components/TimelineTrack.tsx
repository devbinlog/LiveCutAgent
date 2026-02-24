"use client";

import type { Segment } from "@/types";

const CAM_COLORS = [
  "bg-indigo-500",
  "bg-emerald-500",
  "bg-amber-500",
  "bg-rose-500",
  "bg-cyan-500",
  "bg-violet-500",
];

interface Props {
  segments: Segment[];
  totalDuration: number;
  onSelect?: (seg: Segment) => void;
  selectedIdx?: number;
}

export default function TimelineTrack({ segments, totalDuration, onSelect, selectedIdx }: Props) {
  if (!segments.length || !totalDuration) return null;

  // Deduplicate camera names for legend
  const camNames = Array.from(new Set(segments.map((s) => s.camera)));

  return (
    <div className="space-y-3">
      {/* Legend */}
      <div className="flex flex-wrap gap-3">
        {camNames.map((cam, i) => (
          <span key={cam} className="flex items-center gap-1.5 text-xs text-gray-400">
            <span className={`inline-block w-3 h-3 rounded-sm ${CAM_COLORS[i % CAM_COLORS.length]}`} />
            {cam}
          </span>
        ))}
      </div>

      {/* Track */}
      <div className="relative w-full h-12 rounded-lg overflow-hidden bg-surface-card border border-surface-border flex">
        {segments.map((seg, i) => {
          const left = (seg.start / totalDuration) * 100;
          const width = ((seg.end - seg.start) / totalDuration) * 100;
          const camIdx = camNames.indexOf(seg.camera);
          const colorClass = CAM_COLORS[camIdx % CAM_COLORS.length];
          return (
            <button
              key={i}
              onClick={() => onSelect?.(seg)}
              title={`${seg.camera}  ${seg.start.toFixed(2)}s → ${seg.end.toFixed(2)}s  [${seg.reason}]`}
              style={{ left: `${left}%`, width: `${width}%` }}
              className={`absolute h-full ${colorClass} opacity-80 hover:opacity-100 transition-opacity border-r border-black/30 ${
                selectedIdx === i ? "ring-2 ring-white ring-inset" : ""
              }`}
            />
          );
        })}
      </div>

      {/* Time labels */}
      <div className="flex justify-between text-xs text-gray-600 px-1">
        <span>0:00</span>
        <span>{Math.floor(totalDuration / 60)}:{String(Math.round(totalDuration % 60)).padStart(2, "0")}</span>
      </div>

      {/* Stats */}
      <p className="text-xs text-gray-500">
        {segments.length} cuts · avg {((totalDuration / segments.length) || 0).toFixed(1)}s/shot
      </p>
    </div>
  );
}
