"""End-to-end LiveCut pipeline.

Orchestrates:
1. Audio Beat Analyzer  → bpm, beat_times, onset_times, energy_curve
2. Visual Attention     → attention_scores_per_cam
3. Decision Planner     → segments
4. Export / Render      → timeline.json + rendered.mp4
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from loguru import logger

from livecut.audio.beat import estimate_bpm_and_beats
from livecut.audio.energy import compute_energy_curve
from livecut.config import settings
from livecut.decision.planner import plan_timeline
from livecut.decision.rules import EditingRules
from livecut.render.export import export_run
from livecut.vision.attention import score_all_cameras
from livecut.vision.frames import get_video_duration


def run_pipeline(
    cam_paths: list[str | Path],
    audio_path: str | Path,
    out_dir: str | Path,
    *,
    min_shot_sec: float = settings.min_shot_sec,
    max_shot_sec: float = settings.max_shot_sec,
    analysis_fps: float = settings.analysis_fps,
    high_energy_threshold: float = settings.high_energy_threshold,
    low_energy_threshold: float = settings.low_energy_threshold,
    window_sec: float = 0.5,
    keep_temp: bool = settings.keep_temp_files,
    render: bool = True,
) -> dict[str, Any]:
    """Run the full LiveCut pipeline.

    Parameters
    ----------
    cam_paths:
        Ordered list of camera video paths.
    audio_path:
        Master audio WAV.
    out_dir:
        Root directory for all outputs.
    min_shot_sec / max_shot_sec:
        Shot length constraints in seconds.
    analysis_fps:
        Frame sampling rate for vision analysis.
    high_energy_threshold / low_energy_threshold:
        Normalised RMS thresholds that modulate editing rhythm.
    window_sec:
        Energy analysis window length in seconds.
    keep_temp:
        Whether to preserve intermediate FFmpeg clips.
    render:
        Set ``False`` to skip FFmpeg (produces timeline.json only).

    Returns
    -------
    dict with keys: ``bpm``, ``beat_times``, ``onset_times``, ``energy_curve``,
    ``attention_scores``, ``segments``, ``artefacts``.
    """
    cam_paths = [Path(p) for p in cam_paths]
    audio_path = Path(audio_path)
    out_dir = Path(out_dir)

    cam_names = [p.stem for p in cam_paths]
    logger.info(f"=== LiveCut Pipeline START  cams={cam_names} ===")

    # ── Step 1: Audio analysis ─────────────────────────────────────────────
    logger.info("[pipeline] Step 1/4: Audio Beat Analysis")
    beat_result = estimate_bpm_and_beats(audio_path, sr=settings.audio_sr)
    energy_curve = compute_energy_curve(audio_path, sr=settings.audio_sr, window_sec=window_sec)

    logger.info(
        f"[pipeline] BPM={beat_result['bpm']}  "
        f"beats={len(beat_result['beat_times'])}  "
        f"onsets={len(beat_result['onset_times'])}"
    )

    # ── Step 2: Visual attention ───────────────────────────────────────────
    logger.info("[pipeline] Step 2/4: Visual Attention Scoring")
    attention_scores = score_all_cameras(cam_paths, fps=analysis_fps)

    # ── Step 3: Decision planning ──────────────────────────────────────────
    logger.info("[pipeline] Step 3/4: Decision Planning")
    rules = EditingRules(
        min_shot_sec=min_shot_sec,
        max_shot_sec=max_shot_sec,
        high_energy_threshold=high_energy_threshold,
        low_energy_threshold=low_energy_threshold,
    )

    # Use the longest camera duration as total_duration
    total_duration = max(get_video_duration(p) for p in cam_paths)

    segments = plan_timeline(
        beat_times=beat_result["beat_times"],
        onset_times=beat_result["onset_times"],
        energy_curve=energy_curve,
        attention_scores_per_cam=attention_scores,
        cam_names=cam_names,
        rules=rules,
        total_duration=total_duration,
    )
    logger.info(f"[pipeline] Segments planned: {len(segments)}")

    # ── Step 4: Export / render ────────────────────────────────────────────
    logger.info("[pipeline] Step 4/4: Export & Render")
    params: dict[str, Any] = {
        "bpm": beat_result["bpm"],
        "min_shot_sec": min_shot_sec,
        "max_shot_sec": max_shot_sec,
        "analysis_fps": analysis_fps,
        "high_energy_threshold": high_energy_threshold,
        "low_energy_threshold": low_energy_threshold,
    }
    artefacts = export_run(
        segments=segments,
        cam_paths=cam_paths,
        audio_path=audio_path,
        out_dir=out_dir,
        params=params,
        keep_temp=keep_temp,
        render=render,
    )

    logger.info(f"=== LiveCut Pipeline DONE  out={out_dir} ===")

    return {
        "bpm": beat_result["bpm"],
        "beat_times": beat_result["beat_times"],
        "onset_times": beat_result["onset_times"],
        "energy_curve": energy_curve,
        "attention_scores": attention_scores,
        "segments": segments,
        "artefacts": artefacts,
    }
