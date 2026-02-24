"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Clapperboard, Download, RefreshCw, Zap } from "lucide-react";
import UploadDropzone from "@/components/UploadDropzone";
import ParamsPanel from "@/components/ParamsPanel";
import ProgressSteps from "@/components/ProgressSteps";
import TimelineTrack from "@/components/TimelineTrack";
import { createJob, getTimeline, getVideoDownloadUrl, getTimelineDownloadUrl, connectJobWs } from "@/lib/api";
import type { EditingParams, JobStatus, PipelineStage, Segment, TimelineResponse, WsMessage } from "@/types";

const DEFAULT_PARAMS: EditingParams = {
  min_shot_sec: 1.2,
  max_shot_sec: 4.0,
  high_energy_threshold: 0.65,
  low_energy_threshold: 0.35,
  analysis_fps: 10,
  prompt: "",
};

type AppStage = "upload" | "running" | "done" | "failed";

export default function Home() {
  const [cams, setCams] = useState<File[]>([]);
  const [audio, setAudio] = useState<File[]>([]);
  const [params, setParams] = useState<EditingParams>(DEFAULT_PARAMS);

  const [appStage, setAppStage] = useState<AppStage>("upload");
  const [jobId, setJobId] = useState<string>("");
  const [pipelineStage, setPipelineStage] = useState<PipelineStage | null>(null);
  const [percent, setPercent] = useState(0);
  const [progressMsg, setProgressMsg] = useState("");
  const [error, setError] = useState("");

  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [selectedSeg, setSelectedSeg] = useState<Segment | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  const handleWsMessage = useCallback((msg: WsMessage) => {
    if (msg.type === "heartbeat") return;
    if (msg.type === "progress") {
      setPipelineStage((msg.stage as PipelineStage) || null);
      setPercent(msg.percent ?? 0);
      setProgressMsg(msg.message ?? "");
    } else if (msg.type === "done") {
      setPercent(100);
      setPipelineStage("done");
      setProgressMsg("완료!");
      setAppStage("done");
    } else if (msg.type === "error") {
      setError(msg.error ?? "Unknown error");
      setAppStage("failed");
    }
  }, []);

  // Load timeline once done
  useEffect(() => {
    if (appStage === "done" && jobId) {
      getTimeline(jobId)
        .then(setTimeline)
        .catch((e) => console.error("timeline fetch failed", e));
    }
  }, [appStage, jobId]);

  const handleRun = async () => {
    if (!cams.length || !audio[0]) return;
    setError("");
    setAppStage("running");
    setPercent(0);
    setPipelineStage("beat");
    setProgressMsg("Starting…");

    try {
      const { job_id } = await createJob(cams, audio[0], params);
      setJobId(job_id);
      wsRef.current?.close();
      wsRef.current = connectJobWs(job_id, handleWsMessage, () => {
        // WS closed — if not done, poll once
      });
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
      setAppStage("failed");
    }
  };

  const handleReset = () => {
    wsRef.current?.close();
    setCams([]);
    setAudio([]);
    setParams(DEFAULT_PARAMS);
    setAppStage("upload");
    setJobId("");
    setTimeline(null);
    setSelectedSeg(null);
    setError("");
    setPercent(0);
  };

  const canRun = cams.length > 0 && audio.length > 0;

  return (
    <div className="min-h-screen bg-surface-DEFAULT text-gray-200">
      {/* Header */}
      <header className="border-b border-surface-border px-6 py-4 flex items-center gap-3">
        <Clapperboard className="text-brand" size={24} />
        <h1 className="text-lg font-bold tracking-tight">LiveCut Agent</h1>
        <span className="text-xs text-gray-600 bg-surface-card px-2 py-0.5 rounded-full border border-surface-border">
          MVP v0.1
        </span>
        {appStage !== "upload" && (
          <button
            onClick={handleReset}
            className="ml-auto flex items-center gap-1.5 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <RefreshCw size={14} /> New Project
          </button>
        )}
      </header>

      <div className="max-w-7xl mx-auto px-4 py-8 flex gap-6">
        {/* Left column */}
        <main className="flex-1 min-w-0 space-y-6">

          {/* ── Upload stage ── */}
          {appStage === "upload" && (
            <div className="space-y-6">
              <div className="bg-surface-card border border-surface-border rounded-2xl p-6 space-y-5">
                <h2 className="font-semibold text-gray-200">1. Upload Files</h2>
                <UploadDropzone
                  label="Camera Videos (multiple)"
                  accept={{ "video/*": [".mp4", ".mov", ".avi", ".mkv"] }}
                  multiple
                  files={cams}
                  onChange={setCams}
                />
                <UploadDropzone
                  label="Master Audio"
                  accept={{ "audio/*": [".wav", ".mp3", ".aac", ".flac"] }}
                  multiple={false}
                  files={audio}
                  onChange={setAudio}
                />
              </div>

              <button
                onClick={handleRun}
                disabled={!canRun}
                className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-brand hover:bg-brand-dark disabled:opacity-40 disabled:cursor-not-allowed font-semibold transition-colors"
              >
                <Zap size={18} /> Run LiveCut
              </button>
            </div>
          )}

          {/* ── Running stage ── */}
          {appStage === "running" && (
            <div className="bg-surface-card border border-surface-border rounded-2xl p-8">
              <h2 className="font-semibold text-gray-200 mb-6">Processing…</h2>
              <ProgressSteps
                currentStage={pipelineStage}
                percent={percent}
                message={progressMsg}
              />
            </div>
          )}

          {/* ── Done stage ── */}
          {appStage === "done" && timeline && (
            <div className="space-y-6">
              {/* Stats */}
              <div className="grid grid-cols-3 gap-4">
                {[
                  { label: "BPM", value: timeline.bpm?.toFixed(0) ?? "—" },
                  { label: "Cuts", value: String(timeline.segments.length) },
                  {
                    label: "Avg Shot",
                    value: timeline.total_duration
                      ? `${(timeline.total_duration / timeline.segments.length).toFixed(1)}s`
                      : "—",
                  },
                ].map((s) => (
                  <div key={s.label} className="bg-surface-card border border-surface-border rounded-xl p-4 text-center">
                    <p className="text-2xl font-bold text-brand">{s.value}</p>
                    <p className="text-xs text-gray-500 mt-1">{s.label}</p>
                  </div>
                ))}
              </div>

              {/* Timeline */}
              <div className="bg-surface-card border border-surface-border rounded-2xl p-6 space-y-4">
                <h2 className="font-semibold text-gray-200">Timeline</h2>
                <TimelineTrack
                  segments={timeline.segments}
                  totalDuration={timeline.total_duration ?? 0}
                  onSelect={setSelectedSeg}
                  selectedIdx={selectedSeg ? timeline.segments.indexOf(selectedSeg) : undefined}
                />
                {selectedSeg && (
                  <div className="text-xs text-gray-400 bg-surface-DEFAULT rounded-lg p-3">
                    <span className="text-brand font-mono">{selectedSeg.camera}</span>
                    {" · "}
                    {selectedSeg.start.toFixed(2)}s → {selectedSeg.end.toFixed(2)}s
                    {" · "}
                    reason: {selectedSeg.reason}
                    {selectedSeg.effects.length > 0 && ` · effects: ${selectedSeg.effects.join(", ")}`}
                  </div>
                )}
              </div>

              {/* Downloads */}
              <div className="flex gap-3">
                <a
                  href={getVideoDownloadUrl(jobId)}
                  download
                  className="flex-1 flex items-center justify-center gap-2 py-3 rounded-xl bg-brand hover:bg-brand-dark font-semibold transition-colors"
                >
                  <Download size={18} /> Download MP4
                </a>
                <a
                  href={getTimelineDownloadUrl(jobId)}
                  download
                  className="flex items-center justify-center gap-2 px-6 py-3 rounded-xl border border-surface-border hover:border-brand text-gray-300 hover:text-brand transition-colors"
                >
                  <Download size={16} /> timeline.json
                </a>
              </div>
            </div>
          )}

          {/* ── Failed ── */}
          {appStage === "failed" && (
            <div className="bg-red-950/40 border border-red-800 rounded-2xl p-6 space-y-3">
              <p className="font-semibold text-red-400">Pipeline failed</p>
              <p className="text-sm text-red-300 font-mono">{error}</p>
              <button onClick={handleReset} className="text-sm text-gray-400 hover:text-white underline">
                Try again
              </button>
            </div>
          )}
        </main>

        {/* Right column — Params panel (always visible) */}
        <aside className="w-72 shrink-0">
          <ParamsPanel params={params} onChange={setParams} />
        </aside>
      </div>
    </div>
  );
}
