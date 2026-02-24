"""Quantitative metrics for timeline evaluation.

Metrics
-------
shot_length_stats           — mean / std / min / max of shot lengths
onset_alignment_rate        — fraction of cuts within ±0.08 s of an onset
camera_entropy              — Shannon entropy of camera selection distribution
top_attention_selection_rate — fraction of cuts where the highest-attention cam was chosen
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np

from livecut.vision.attention import AttentionPoint, attention_at


ONSET_WINDOW = 0.08   # seconds


def shot_length_stats(segments: list[dict]) -> dict[str, float]:
    """Descriptive statistics for shot lengths in *segments*."""
    lengths = [s["end"] - s["start"] for s in segments]
    if not lengths:
        return {"mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0, "count": 0}
    arr = np.asarray(lengths, dtype=float)
    return {
        "mean": round(float(arr.mean()), 4),
        "std": round(float(arr.std()), 4),
        "min": round(float(arr.min()), 4),
        "max": round(float(arr.max()), 4),
        "count": len(lengths),
    }


def onset_alignment_rate(
    segments: list[dict],
    onset_times: list[float],
    window: float = ONSET_WINDOW,
) -> float:
    """Return the fraction of cuts (segment starts) within *window* of any onset."""
    if not segments or not onset_times:
        return 0.0
    aligned = 0
    for seg in segments:
        t = seg["start"]
        if any(abs(t - o) <= window for o in onset_times):
            aligned += 1
    return round(aligned / len(segments), 4)


def camera_entropy(segments: list[dict]) -> float:
    """Shannon entropy (bits) of the camera distribution.

    Higher = more diverse camera usage; 0 = single camera.
    """
    if not segments:
        return 0.0
    counts = Counter(s["camera"] for s in segments)
    total = len(segments)
    entropy = -sum((c / total) * math.log2(c / total) for c in counts.values() if c > 0)
    return round(entropy, 4)


def top_attention_selection_rate(
    segments: list[dict],
    attention_scores_per_cam: dict[str, list[AttentionPoint]],
) -> float:
    """Fraction of segments where the chosen camera had the highest attention score.

    Compares at the mid-point of each segment.
    """
    if not segments or not attention_scores_per_cam:
        return 0.0
    cam_names = list(attention_scores_per_cam.keys())
    if len(cam_names) < 2:
        return 1.0  # trivially always top if single camera

    correct = 0
    for seg in segments:
        t_mid = (seg["start"] + seg["end"]) / 2
        scores = {
            cam: attention_at(attention_scores_per_cam[cam], t_mid)
            for cam in cam_names
        }
        best_cam = max(scores, key=lambda c: scores[c])
        if seg["camera"] == best_cam:
            correct += 1

    return round(correct / len(segments), 4)


def compute_all_metrics(
    segments: list[dict],
    onset_times: list[float],
    attention_scores_per_cam: dict[str, list[AttentionPoint]],
) -> dict[str, object]:
    """Compute and return all metrics as a single dict."""
    stats = shot_length_stats(segments)
    return {
        "shot_length_stats": stats,
        "onset_alignment_rate": onset_alignment_rate(segments, onset_times),
        "camera_entropy": camera_entropy(segments),
        "top_attention_selection_rate": top_attention_selection_rate(
            segments, attention_scores_per_cam
        ),
    }
