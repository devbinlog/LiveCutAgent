"use client";

import { clsx } from "clsx";
import type { PipelineStage } from "@/types";

const STAGES: { key: PipelineStage; label: string }[] = [
  { key: "beat",     label: "Beat Analysis" },
  { key: "vision",   label: "Vision" },
  { key: "decision", label: "Decision" },
  { key: "render",   label: "Render" },
  { key: "done",     label: "Done" },
];

interface Props {
  currentStage: PipelineStage | null;
  percent: number;
  message: string;
}

export default function ProgressSteps({ currentStage, percent, message }: Props) {
  const currentIdx = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <div className="space-y-4">
      {/* Step indicators */}
      <div className="flex items-center gap-0">
        {STAGES.map((s, i) => {
          const done = currentIdx > i;
          const active = currentIdx === i;
          return (
            <div key={s.key} className="flex items-center flex-1 last:flex-none">
              <div className="flex flex-col items-center">
                <div
                  className={clsx(
                    "w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold border-2 transition-all",
                    done && "bg-brand border-brand text-white",
                    active && "border-brand text-brand bg-brand/10 animate-pulse",
                    !done && !active && "border-surface-border text-gray-600"
                  )}
                >
                  {done ? "✓" : i + 1}
                </div>
                <span className={clsx(
                  "text-xs mt-1 whitespace-nowrap",
                  active ? "text-brand" : done ? "text-gray-400" : "text-gray-600"
                )}>
                  {s.label}
                </span>
              </div>
              {i < STAGES.length - 1 && (
                <div className={clsx(
                  "flex-1 h-0.5 mx-1 mb-5 transition-all",
                  done ? "bg-brand" : "bg-surface-border"
                )} />
              )}
            </div>
          );
        })}
      </div>

      {/* Progress bar */}
      <div className="w-full bg-surface-border rounded-full h-2">
        <div
          className="bg-brand h-2 rounded-full transition-all duration-500"
          style={{ width: `${percent}%` }}
        />
      </div>

      <p className="text-sm text-gray-400 text-center">{message || "Waiting…"}</p>
    </div>
  );
}
