"""Named editing style presets.

Each preset maps to a partial EditingParams override dict.
The prompt parser maps detected intents to one or more presets, then merges.
"""

from __future__ import annotations

from typing import TypedDict


class ParamOverride(TypedDict, total=False):
    min_shot_sec: float
    max_shot_sec: float
    high_energy_threshold: float
    low_energy_threshold: float
    analysis_fps: float
    # vision weights (injected into pipeline_runner)
    w_face: float
    w_person: float
    w_motion: float


PRESETS: dict[str, ParamOverride] = {
    # ── Rhythm ──────────────────────────────────────────────────────────────
    "fast_cut": ParamOverride(
        min_shot_sec=0.7,
        max_shot_sec=2.0,
        high_energy_threshold=0.45,
    ),
    "slow_cut": ParamOverride(
        min_shot_sec=2.5,
        max_shot_sec=7.0,
        low_energy_threshold=0.55,
    ),
    "dynamic": ParamOverride(
        min_shot_sec=0.8,
        max_shot_sec=3.0,
        high_energy_threshold=0.50,
    ),
    "cinematic": ParamOverride(
        min_shot_sec=3.0,
        max_shot_sec=10.0,
        low_energy_threshold=0.60,
    ),

    # ── Focus ────────────────────────────────────────────────────────────────
    "vocal_focus": ParamOverride(w_face=0.60, w_person=0.25, w_motion=0.15),
    "drum_focus": ParamOverride(
        min_shot_sec=0.6,
        max_shot_sec=2.5,
        high_energy_threshold=0.40,
        w_face=0.20,
        w_person=0.30,
        w_motion=0.50,
    ),
    "guitar_focus": ParamOverride(w_face=0.35, w_person=0.45, w_motion=0.20),
    "audience_reaction": ParamOverride(
        w_face=0.55,
        w_person=0.35,
        w_motion=0.10,
        min_shot_sec=1.5,
    ),

    # ── Energy ───────────────────────────────────────────────────────────────
    "high_energy": ParamOverride(
        high_energy_threshold=0.40,
        min_shot_sec=0.8,
        max_shot_sec=2.5,
    ),
    "low_energy": ParamOverride(
        low_energy_threshold=0.60,
        min_shot_sec=2.0,
        max_shot_sec=8.0,
    ),
}


def merge_overrides(*overrides: ParamOverride) -> ParamOverride:
    """Merge multiple preset overrides left-to-right (later wins)."""
    result: ParamOverride = {}
    for ov in overrides:
        result.update(ov)
    return result
