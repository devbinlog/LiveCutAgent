"""Timeline planner: converts beat/onset/energy/attention signals into segments.

Public API
----------
plan_timeline(beat_times, onset_times, energy_curve, attention_scores_per_cam,
              cam_names, rules) -> list[dict]
"""

from __future__ import annotations

from loguru import logger

from livecut.audio.energy import EnergyCurve, energy_at
from livecut.decision.rules import EditingRules
from livecut.decision.scorer import build_recent_history, score_cameras, select_best_camera
from livecut.vision.attention import AttentionPoint


def _is_onset_priority(t: float, onset_times: list[float], window: float) -> bool:
    """True if *t* is within *window* seconds of any onset."""
    return any(abs(t - o) <= window for o in onset_times)


def plan_timeline(
    beat_times: list[float],
    onset_times: list[float],
    energy_curve: EnergyCurve,
    attention_scores_per_cam: dict[str, list[AttentionPoint]],
    cam_names: list[str],
    rules: EditingRules | None = None,
    total_duration: float | None = None,
) -> list[dict]:
    """Generate an editing timeline from multi-modal signals.

    Parameters
    ----------
    beat_times:
        Beat timestamps in seconds (from :func:`livecut.audio.beat.estimate_bpm_and_beats`).
    onset_times:
        Onset timestamps in seconds.
    energy_curve:
        Normalised energy time-series from :func:`livecut.audio.energy.compute_energy_curve`.
    attention_scores_per_cam:
        ``{cam_name: [AttentionPoint, ...]}`` from :func:`livecut.vision.attention.score_all_cameras`.
    cam_names:
        Ordered list of camera names (determines default fallback order).
    rules:
        :class:`EditingRules` instance; defaults to ``EditingRules()``.
    total_duration:
        Total video duration in seconds.  If ``None``, inferred from the last
        beat + one beat interval.

    Returns
    -------
    List of segment dicts::

        {
            "start": float,
            "end": float,
            "camera": str,
            "reason": str,       # "beat" | "onset" | "forced" | "initial"
            "effects": list[str],
        }
    """
    if rules is None:
        rules = EditingRules()

    if not beat_times:
        logger.warning("[planner] No beat times provided — returning empty timeline")
        return []

    # Build candidate cut list: onset-snapped beats take priority
    candidates: list[tuple[float, str]] = []  # (time, reason)
    for bt in sorted(beat_times):
        if _is_onset_priority(bt, onset_times, rules.onset_snap_window):
            candidates.append((bt, "onset"))
        else:
            candidates.append((bt, "beat"))

    # Infer total duration
    if total_duration is None:
        if len(beat_times) >= 2:
            avg_interval = (beat_times[-1] - beat_times[0]) / max(1, len(beat_times) - 1)
        else:
            avg_interval = 2.0
        total_duration = beat_times[-1] + avg_interval

    logger.info(
        f"[planner] candidates={len(candidates)}  cams={cam_names}  "
        f"duration={total_duration:.1f}s"
    )

    segments: list[dict] = []
    last_cut_time: float = 0.0
    prev_cam: str | None = None

    def _make_segment(start: float, end: float, camera: str, reason: str) -> dict:
        energy = energy_at(energy_curve, (start + end) / 2)
        effects: list[str] = []
        if energy >= rules.high_energy_threshold:
            effects.append("fast_cut")
        elif energy <= rules.low_energy_threshold:
            effects.append("long_take")
        return {
            "start": round(start, 4),
            "end": round(end, 4),
            "camera": camera,
            "reason": reason,
            "effects": effects,
        }

    def _pick_camera(t: float) -> str:
        if not cam_names:
            return "cam01"
        recent = build_recent_history(segments)
        scores = score_cameras(
            t=t,
            cam_names=cam_names,
            attention_scores=attention_scores_per_cam,
            prev_cam=prev_cam,
            recent_cams=recent,
            rules=rules,
        )
        return select_best_camera(scores)

    # ── Initial segment: 0.0 → first valid cut ────────────────────────────
    # Added retroactively once the first real cut is placed.
    # We defer it to avoid an empty leading segment.

    for cut_time, reason in candidates:
        energy = energy_at(energy_curve, cut_time)
        eff_min = rules.effective_min_shot(energy)
        eff_max = rules.effective_max_shot(energy)

        elapsed = cut_time - last_cut_time

        # Forced cuts: keep inserting until the gap is within max_shot.
        # Loop handles cases where gap > 2 × max_shot (multiple forced cuts).
        while elapsed > eff_max:
            forced_time = round(last_cut_time + eff_max, 4)
            cam = _pick_camera(forced_time)
            if not segments:
                # Very first segment: open from 0.0
                segments.append(_make_segment(0.0, forced_time, cam, "initial"))
            else:
                segments[-1]["end"] = forced_time
                segments.append(_make_segment(forced_time, forced_time, cam, "forced"))
            last_cut_time = forced_time
            prev_cam = cam
            elapsed = round(cut_time - last_cut_time, 6)

        # Guard: too soon since last cut
        if elapsed < eff_min:
            continue

        # Tail guard: skip cut if the remaining tail would be shorter than min_shot.
        # This prevents a tiny final segment (e.g. last beat 0.5s before end).
        tail = total_duration - cut_time
        if tail < eff_min:
            continue

        cam = _pick_camera(cut_time)
        if not segments:
            # First segment: cover from 0.0
            segments.append(_make_segment(0.0, cut_time, cam, "initial"))
        else:
            segments[-1]["end"] = round(cut_time, 4)
        segments.append(_make_segment(cut_time, total_duration, cam, reason))
        last_cut_time = cut_time
        prev_cam = cam

    # Patch final segment end
    if segments:
        segments[-1]["end"] = round(total_duration, 4)
    else:
        # Degenerate: no candidates passed min_shot guard
        cam = cam_names[0] if cam_names else "cam01"
        segments.append(_make_segment(0.0, total_duration, cam, "initial"))

    logger.info(f"[planner] Segments generated: {len(segments)}")
    return segments


# ── Quick self-test ────────────────────────────────────────────────────────
if __name__ == "__main__":
    import json

    from livecut.audio.energy import EnergyCurve
    from livecut.decision.rules import EditingRules

    # Synthetic data
    _beats = [i * 0.5 for i in range(40)]   # 120 BPM
    _onsets = [i * 0.5 + 0.01 for i in range(0, 40, 2)]
    _ec = EnergyCurve(
        times=[i * 0.1 for i in range(200)],
        values=[0.5 + 0.3 * (i % 10 < 5) for i in range(200)],
    )
    _att = {
        "cam01": [AttentionPoint(i * 0.1, 0.6) for i in range(200)],
        "cam02": [AttentionPoint(i * 0.1, 0.4) for i in range(200)],
    }
    segs = plan_timeline(_beats, _onsets, _ec, _att, ["cam01", "cam02"])
    print(json.dumps(segs[:5], indent=2))
    print(f"Total segments: {len(segs)}")
