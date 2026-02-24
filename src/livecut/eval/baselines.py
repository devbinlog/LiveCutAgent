"""Baseline timeline generators for evaluation comparison.

Baselines
---------
1. single_cam_baseline   — entire video from the first camera, no cuts.
2. random_cut_baseline   — random cuts at avg_shot_sec intervals.
3. beat_sync_baseline    — cut every k_beats beats.
"""

from __future__ import annotations

import random


def single_cam_baseline(
    total_duration: float,
    cam_name: str = "cam01",
) -> list[dict]:
    """Return a single-segment timeline using *cam_name* for the whole video."""
    return [
        {
            "start": 0.0,
            "end": round(total_duration, 4),
            "camera": cam_name,
            "reason": "single_cam",
            "effects": [],
        }
    ]


def random_cut_baseline(
    total_duration: float,
    cam_names: list[str],
    avg_shot_sec: float = 2.0,
    seed: int = 42,
) -> list[dict]:
    """Return a timeline with uniformly random cut intervals and random cameras.

    Parameters
    ----------
    total_duration:
        Video length in seconds.
    cam_names:
        Available camera names.
    avg_shot_sec:
        Mean shot length; actual lengths drawn from Uniform[avg/2, avg*2].
    seed:
        RNG seed for reproducibility.
    """
    rng = random.Random(seed)
    segments: list[dict] = []
    t = 0.0
    while t < total_duration:
        duration = rng.uniform(avg_shot_sec / 2, avg_shot_sec * 2)
        end = min(round(t + duration, 4), round(total_duration, 4))
        cam = rng.choice(cam_names)
        segments.append(
            {"start": round(t, 4), "end": end, "camera": cam, "reason": "random", "effects": []}
        )
        t = end
        if end >= total_duration:
            break
    return segments


def beat_sync_baseline(
    beat_times: list[float],
    total_duration: float,
    cam_names: list[str],
    k_beats: int = 2,
) -> list[dict]:
    """Cut every *k_beats* beats, cycling through cameras in order.

    Parameters
    ----------
    beat_times:
        Beat timestamps in seconds.
    total_duration:
        Video length in seconds.
    cam_names:
        Available camera names; cycled deterministically.
    k_beats:
        Number of beats per shot.
    """
    if not beat_times or not cam_names:
        return single_cam_baseline(total_duration, cam_names[0] if cam_names else "cam01")

    cut_times = [beat_times[i] for i in range(0, len(beat_times), k_beats)]
    segments: list[dict] = []

    for idx, start in enumerate(cut_times):
        end = cut_times[idx + 1] if idx + 1 < len(cut_times) else total_duration
        cam = cam_names[idx % len(cam_names)]
        segments.append(
            {
                "start": round(start, 4),
                "end": round(end, 4),
                "camera": cam,
                "reason": "beat_sync",
                "effects": [],
            }
        )

    return segments
