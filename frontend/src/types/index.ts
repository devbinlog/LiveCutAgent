export type JobStatus = "pending" | "running" | "done" | "failed";
export type PipelineStage = "upload" | "beat" | "vision" | "decision" | "render" | "done";

export interface JobStatusResponse {
  job_id: string;
  status: JobStatus;
  stage: PipelineStage | null;
  percent: number;
  message: string;
  error: string | null;
  segments_count: number | null;
  bpm: number | null;
}

export interface Segment {
  start: number;
  end: number;
  camera: string;
  reason: string;
  effects: string[];
}

export interface TimelineResponse {
  job_id: string;
  bpm: number | null;
  total_duration: number | null;
  segments: Segment[];
  params: Record<string, unknown>;
}

export interface WsMessage {
  type: "progress" | "done" | "error" | "heartbeat";
  stage?: string;
  percent?: number;
  message?: string;
  error?: string;
}

export interface EditingParams {
  min_shot_sec: number;
  max_shot_sec: number;
  high_energy_threshold: number;
  low_energy_threshold: number;
  analysis_fps: number;
  prompt: string;
}
