import axios from "axios";
import type { EditingParams, JobStatusResponse, TimelineResponse } from "@/types";

const BASE = process.env.NEXT_PUBLIC_API_URL || "";

export async function createJob(
  cams: File[],
  audio: File,
  params: EditingParams
): Promise<{ job_id: string }> {
  const form = new FormData();
  cams.forEach((f) => form.append("cams", f));
  form.append("audio", audio);
  form.append("prompt", params.prompt);
  form.append("min_shot_sec", String(params.min_shot_sec));
  form.append("max_shot_sec", String(params.max_shot_sec));
  form.append("high_energy_threshold", String(params.high_energy_threshold));
  form.append("low_energy_threshold", String(params.low_energy_threshold));
  form.append("analysis_fps", String(params.analysis_fps));

  const res = await axios.post(`${BASE}/api/jobs`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function getJobStatus(jobId: string): Promise<JobStatusResponse> {
  const res = await axios.get(`${BASE}/api/jobs/${jobId}`);
  return res.data;
}

export async function getTimeline(jobId: string): Promise<TimelineResponse> {
  const res = await axios.get(`${BASE}/api/jobs/${jobId}/timeline`);
  return res.data;
}

export function getVideoDownloadUrl(jobId: string): string {
  return `${BASE}/api/jobs/${jobId}/download/video`;
}

export function getTimelineDownloadUrl(jobId: string): string {
  return `${BASE}/api/jobs/${jobId}/download/timeline`;
}

export function connectJobWs(
  jobId: string,
  onMessage: (msg: import("@/types").WsMessage) => void,
  onClose?: () => void
): WebSocket {
  // Next.js rewrites don't proxy WebSockets — connect directly to the backend WS URL.
  // NEXT_PUBLIC_WS_URL = ws://localhost:8000  (set in .env.local)
  const wsBase =
    process.env.NEXT_PUBLIC_WS_URL ||
    (typeof window !== "undefined"
      ? window.location.origin.replace(/^http/, "ws")
      : "ws://localhost:8000");
  const ws = new WebSocket(`${wsBase}/ws/${jobId}`);
  ws.onmessage = (e) => {
    try {
      onMessage(JSON.parse(e.data));
    } catch {
      /* ignore malformed */
    }
  };
  ws.onclose = () => onClose?.();
  return ws;
}
