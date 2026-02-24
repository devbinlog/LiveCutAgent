"""Unit tests for the decision agent (no I/O required)."""

import pytest
from livecut.audio.energy import EnergyCurve
from livecut.decision.planner import plan_timeline
from livecut.decision.rules import EditingRules
from livecut.vision.attention import AttentionPoint


def _make_energy(n: int = 200, val: float = 0.5) -> EnergyCurve:
    return EnergyCurve(
        times=[round(i * 0.1, 4) for i in range(n)],
        values=[val] * n,
    )


def _make_attention(n: int = 200, val: float = 0.5) -> list[AttentionPoint]:
    return [AttentionPoint(time=round(i * 0.1, 4), score=val) for i in range(n)]


# ── EditingRules ────────────────────────────────────────────────────────────

def test_effective_min_shot_high_energy():
    rules = EditingRules(min_shot_sec=1.2, high_energy_threshold=0.65)
    assert rules.effective_min_shot(0.8) < 1.2


def test_effective_max_shot_low_energy():
    rules = EditingRules(max_shot_sec=4.0, low_energy_threshold=0.35)
    assert rules.effective_max_shot(0.2) > 4.0


def test_onset_snappable():
    rules = EditingRules(onset_snap_window=0.08)
    assert rules.is_onset_snappable(1.0, [1.05])
    assert not rules.is_onset_snappable(1.0, [1.2])


# ── plan_timeline ────────────────────────────────────────────────────────────

@pytest.fixture
def basic_inputs():
    beats = [i * 0.5 for i in range(40)]         # 120 BPM, 20s
    onsets = [i * 0.5 + 0.01 for i in range(0, 40, 2)]
    ec = _make_energy(200, 0.5)
    att = {
        "cam01": _make_attention(200, 0.6),
        "cam02": _make_attention(200, 0.4),
    }
    return beats, onsets, ec, att


def test_plan_returns_list(basic_inputs):
    beats, onsets, ec, att = basic_inputs
    segs = plan_timeline(beats, onsets, ec, att, ["cam01", "cam02"])
    assert isinstance(segs, list)
    assert len(segs) > 0


def test_plan_covers_full_duration(basic_inputs):
    beats, onsets, ec, att = basic_inputs
    total = 20.0
    segs = plan_timeline(beats, onsets, ec, att, ["cam01", "cam02"], total_duration=total)
    assert segs[0]["start"] == pytest.approx(0.0, abs=1e-3)
    assert segs[-1]["end"] == pytest.approx(total, abs=1e-3)


def test_plan_no_gaps(basic_inputs):
    beats, onsets, ec, att = basic_inputs
    segs = plan_timeline(beats, onsets, ec, att, ["cam01", "cam02"], total_duration=20.0)
    for a, b in zip(segs[:-1], segs[1:]):
        assert abs(a["end"] - b["start"]) < 1e-3, f"Gap between {a} and {b}"


def test_plan_respects_min_shot(basic_inputs):
    beats, onsets, ec, att = basic_inputs
    rules = EditingRules(min_shot_sec=1.5, max_shot_sec=6.0)
    segs = plan_timeline(beats, onsets, ec, att, ["cam01", "cam02"], rules=rules, total_duration=20.0)
    lengths = [s["end"] - s["start"] for s in segs]
    # Allow tiny float tolerance
    assert all(l >= rules.min_shot_sec - 0.01 for l in lengths), f"Short shot found: {min(lengths):.3f}s"


def test_plan_respects_max_shot(basic_inputs):
    beats, onsets, ec, att = basic_inputs
    rules = EditingRules(min_shot_sec=0.5, max_shot_sec=2.0)
    segs = plan_timeline(beats, onsets, ec, att, ["cam01", "cam02"], rules=rules, total_duration=20.0)
    lengths = [s["end"] - s["start"] for s in segs]
    assert all(l <= rules.max_shot_sec + 0.01 for l in lengths), f"Long shot found: {max(lengths):.3f}s"


def test_plan_empty_beats():
    ec = _make_energy()
    att = {"cam01": _make_attention()}
    segs = plan_timeline([], [], ec, att, ["cam01"])
    assert segs == []


def test_plan_single_cam_always_selected():
    beats = [i * 1.0 for i in range(10)]
    ec = _make_energy(100, 0.5)
    att = {"only": _make_attention(100, 0.9)}
    segs = plan_timeline(beats, [], ec, att, ["only"], total_duration=10.0)
    assert all(s["camera"] == "only" for s in segs)
