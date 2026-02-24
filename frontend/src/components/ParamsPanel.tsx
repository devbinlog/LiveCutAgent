"use client";

import type { EditingParams } from "@/types";

interface Props {
  params: EditingParams;
  onChange: (p: EditingParams) => void;
}

function Slider({
  label, value, min, max, step, onChange,
}: {
  label: string; value: number; min: number; max: number; step: number;
  onChange: (v: number) => void;
}) {
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs text-gray-400">
        <span>{label}</span>
        <span className="font-mono text-brand">{value}</span>
      </div>
      <input
        type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-brand"
      />
      <div className="flex justify-between text-xs text-gray-600">
        <span>{min}</span><span>{max}</span>
      </div>
    </div>
  );
}

const PRESETS = [
  { label: "빠른 컷",    prompt: "빠른 컷, 다이나믹하게" },
  { label: "드럼 강조",  prompt: "드럼 솔로 강조해줘" },
  { label: "보컬 중심",  prompt: "보컬 강조, 감성적으로" },
  { label: "시네마틱",   prompt: "시네마틱하게, 느리게" },
  { label: "관객 반응",  prompt: "관객 반응 자주 보여줘" },
];

export default function ParamsPanel({ params, onChange }: Props) {
  const set = <K extends keyof EditingParams>(k: K, v: EditingParams[K]) =>
    onChange({ ...params, [k]: v });

  return (
    <div className="bg-surface-card border border-surface-border rounded-2xl p-5 space-y-5">
      <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">Params</h2>

      {/* Prompt */}
      <div className="space-y-2">
        <label className="text-xs text-gray-400">Editing Prompt</label>
        <textarea
          rows={3}
          placeholder="예: 드럼 솔로 강조해줘, 빠른 컷으로 편집"
          value={params.prompt}
          onChange={(e) => set("prompt", e.target.value)}
          className="w-full bg-surface-DEFAULT border border-surface-border rounded-lg p-2 text-sm text-gray-200 placeholder-gray-600 resize-none focus:outline-none focus:border-brand"
        />
        {/* Style presets */}
        <div className="flex flex-wrap gap-1">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => set("prompt", p.prompt)}
              className="text-xs px-2 py-1 rounded-full bg-surface-DEFAULT border border-surface-border text-gray-400 hover:border-brand hover:text-brand transition-colors"
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <hr className="border-surface-border" />

      {/* Sliders */}
      <Slider label="Min Shot (sec)" value={params.min_shot_sec} min={0.3} max={5} step={0.1}
        onChange={(v) => set("min_shot_sec", v)} />
      <Slider label="Max Shot (sec)" value={params.max_shot_sec} min={1} max={15} step={0.5}
        onChange={(v) => set("max_shot_sec", v)} />
      <Slider label="High Energy Threshold" value={params.high_energy_threshold} min={0} max={1} step={0.05}
        onChange={(v) => set("high_energy_threshold", v)} />
      <Slider label="Low Energy Threshold" value={params.low_energy_threshold} min={0} max={1} step={0.05}
        onChange={(v) => set("low_energy_threshold", v)} />
      <Slider label="Analysis FPS" value={params.analysis_fps} min={1} max={30} step={1}
        onChange={(v) => set("analysis_fps", v)} />
    </div>
  );
}
