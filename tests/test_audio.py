"""Unit tests for audio helpers (no actual audio files needed)."""

import numpy as np
import pytest
from livecut.audio.energy import EnergyCurve, energy_at


def test_energy_at_interpolation():
    curve = EnergyCurve(times=[0.0, 1.0, 2.0], values=[0.0, 0.5, 1.0])
    assert energy_at(curve, 0.0) == pytest.approx(0.0)
    assert energy_at(curve, 1.0) == pytest.approx(0.5)
    assert energy_at(curve, 0.5) == pytest.approx(0.25, abs=1e-6)
    assert energy_at(curve, 2.0) == pytest.approx(1.0)


def test_energy_at_clamps_extrapolation():
    curve = EnergyCurve(times=[0.0, 1.0], values=[0.2, 0.8])
    # np.interp clamps to boundary values
    assert energy_at(curve, -1.0) == pytest.approx(0.2)
    assert energy_at(curve, 5.0) == pytest.approx(0.8)


def test_energy_at_empty():
    from livecut.audio.energy import energy_at as _ea
    # Should not raise
    curve = EnergyCurve(times=[], values=[])
    # np.interp returns 0 when xp is empty
    result = _ea(curve, 1.0)
    assert isinstance(result, float)
