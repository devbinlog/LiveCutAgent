"""Camera scoring at a candidate cut point.

Combines attention interpolation with continuity bonuses/penalties.
"""

from __future__ import annotations

import numpy as np
from loguru import logger

from livecut.decision.rules import EditingRules
from livecut.vision.attention import AttentionPoint, attention_at


def score_cameras(
    t: float,
    cam_names: list[str],
    attention_scores: dict[str, list[AttentionPoint]],
    prev_cam: str | None,
    recent_cams: list[str],
    rules: EditingRules,
) -> dict[str, float]:
    """Compute composite scores for each camera at time *t*.

    Parameters
    ----------
    t:
        Candidate cut time in seconds.
    cam_names:
        Ordered list of camera names (keys in *attention_scores*).
    attention_scores:
        Per-camera attention time-series (from :mod:`livecut.vision.attention`).
    prev_cam:
        Name of the last selected camera (for continuity bonus).
    recent_cams:
        Recent camera selection history (last N cuts) for penalty calculation.
    rules:
        :class:`EditingRules` instance.

    Returns
    -------
    ``{cam_name: composite_score, ...}``
    """
    raw: dict[str, float] = {}
    for name in cam_names:
        series = attention_scores.get(name, [])
        raw[name] = attention_at(series, t)

    # Continuity bonus
    if prev_cam and prev_cam in raw:
        raw[prev_cam] = round(raw[prev_cam] + rules.same_cam_bonus, 6)

    # Frequent-change penalty: if the last 3 cuts all switched cameras, penalise the top
    if len(recent_cams) >= 3 and len(set(recent_cams[-3:])) == 3:
        best_cam = max(raw, key=lambda c: raw[c])
        if best_cam != prev_cam:
            raw[best_cam] = round(raw[best_cam] - rules.frequent_change_penalty, 6)

    logger.debug(f"[scorer] t={t:.3f}s  scores={raw}")
    return raw


def select_best_camera(scores: dict[str, float]) -> str:
    """Return the camera name with the highest composite score."""
    return max(scores, key=lambda c: scores[c])


def build_recent_history(segments: list[dict], window: int = 5) -> list[str]:
    """Extract the last *window* camera selections from *segments*."""
    cams = [s["camera"] for s in segments[-window:] if "camera" in s]
    return cams
