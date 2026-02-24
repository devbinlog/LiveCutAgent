"""Baseline vs LiveCut comparison.

Generates timelines for all 4 methods using the same inputs and prints a
Markdown table of quantitative metrics.

Public API
----------
run_comparison(cam_paths, audio_path, out_dir) -> str
    Returns the Markdown table string (also writes it to out_dir/comparison.md).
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
from livecut.eval.baselines import beat_sync_baseline, random_cut_baseline, single_cam_baseline
from livecut.eval.metrics import compute_all_metrics
from livecut.vision.attention import score_all_cameras
from livecut.vision.frames import get_video_duration


def _format_markdown_table(rows: list[dict[str, Any]]) -> str:
    """Render a list of flat dicts as a GitHub-flavoured Markdown table."""
    if not rows:
        return ""
    headers = list(rows[0].keys())
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        cells = []
        for h in headers:
            v = row[h]
            cells.append(str(v) if not isinstance(v, float) else f"{v:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def run_comparison(
    cam_paths: list[str | Path],
    audio_path: str | Path,
    out_dir: str | Path,
) -> str:
    """Run all baselines + LiveCut Agent and produce a Markdown comparison table.

    Parameters
    ----------
    cam_paths:
        Camera video files.
    audio_path:
        Master audio WAV.
    out_dir:
        Directory where ``comparison.md`` is written.

    Returns
    -------
    Markdown table string.
    """
    cam_paths = [Path(p) for p in cam_paths]
    audio_path = Path(audio_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cam_names = [p.stem for p in cam_paths]
    total_duration = max(get_video_duration(p) for p in cam_paths)

    logger.info("[compare] Analysing audio …")
    beat_result = estimate_bpm_and_beats(audio_path, sr=settings.audio_sr)
    energy_curve = compute_energy_curve(audio_path, sr=settings.audio_sr)

    logger.info("[compare] Analysing vision …")
    attention_scores = score_all_cameras(cam_paths, fps=settings.analysis_fps)

    beat_times = beat_result["beat_times"]
    onset_times = beat_result["onset_times"]

    # ── Build timelines ────────────────────────────────────────────────────
    logger.info("[compare] Generating timelines …")

    timelines: dict[str, list[dict]] = {
        "single_cam": single_cam_baseline(total_duration, cam_names[0]),
        "random_cut": random_cut_baseline(total_duration, cam_names),
        "beat_sync": beat_sync_baseline(beat_times, total_duration, cam_names, k_beats=2),
        "livecut_agent": plan_timeline(
            beat_times=beat_times,
            onset_times=onset_times,
            energy_curve=energy_curve,
            attention_scores_per_cam=attention_scores,
            cam_names=cam_names,
            rules=EditingRules(),
            total_duration=total_duration,
        ),
    }

    # ── Compute metrics ────────────────────────────────────────────────────
    rows: list[dict[str, Any]] = []
    for method, segs in timelines.items():
        m = compute_all_metrics(segs, onset_times, attention_scores)
        sl = m["shot_length_stats"]  # type: ignore[index]
        rows.append(
            {
                "method": method,
                "segments": sl["count"],  # type: ignore[index]
                "shot_mean": sl["mean"],  # type: ignore[index]
                "shot_std": sl["std"],    # type: ignore[index]
                "onset_align": m["onset_alignment_rate"],
                "cam_entropy": m["camera_entropy"],
                "top_att_rate": m["top_attention_selection_rate"],
            }
        )

    table_md = _format_markdown_table(rows)

    # ── Print and save ─────────────────────────────────────────────────────
    print("\n## LiveCut Agent — Baseline Comparison\n")
    print(table_md)
    print()

    out_path = out_dir / "comparison.md"
    out_path.write_text(f"## LiveCut Agent — Baseline Comparison\n\n{table_md}\n", encoding="utf-8")
    logger.info(f"[compare] Comparison saved: {out_path}")

    return table_md
