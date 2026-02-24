"""Editing rule definitions — pure data / logic, no I/O."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EditingRules:
    """Immutable rule-set for the decision planner.

    All time values are in seconds; scores are normalised to [0, 1].
    """

    # Hard limits
    min_shot_sec: float = 1.2
    max_shot_sec: float = 4.0

    # Energy thresholds
    high_energy_threshold: float = 0.65
    low_energy_threshold: float = 0.35

    # High-energy zone: tighter min_shot
    high_energy_min_shot_factor: float = 0.9

    # Low-energy zone: relaxed max_shot
    low_energy_max_shot_factor: float = 1.5

    # Camera selection bonuses / penalties
    same_cam_bonus: float = 0.05
    frequent_change_penalty: float = 0.05

    # Onset snapping window (seconds)
    onset_snap_window: float = 0.08

    def effective_min_shot(self, energy: float) -> float:
        """Return min_shot adjusted for current energy level."""
        if energy >= self.high_energy_threshold:
            return self.min_shot_sec * self.high_energy_min_shot_factor
        return self.min_shot_sec

    def effective_max_shot(self, energy: float) -> float:
        """Return max_shot adjusted for current energy level."""
        if energy <= self.low_energy_threshold:
            return self.max_shot_sec * self.low_energy_max_shot_factor
        return self.max_shot_sec

    def is_onset_snappable(self, candidate: float, onset_times: list[float]) -> bool:
        """Return True if *candidate* is within the snap window of any onset."""
        return any(abs(candidate - o) <= self.onset_snap_window for o in onset_times)
