"""Tests for the prompt parser (keyword matching, no API key needed)."""

import pytest
from livecut.agent.prompt_parser import parse_prompt, apply_prompt_overrides


def test_empty_prompt():
    assert parse_prompt("") == {}


def test_fast_cut_keyword():
    result = parse_prompt("빠른 컷으로 편집해줘")
    assert "min_shot_sec" in result
    assert result["min_shot_sec"] < 1.2


def test_drum_focus():
    result = parse_prompt("드럼 강조해줘")
    assert "w_motion" in result
    assert result.get("w_motion", 0) > 0.3


def test_vocal_focus():
    result = parse_prompt("보컬 중심으로 편집")
    assert "w_face" in result
    assert result.get("w_face", 0) > 0.4


def test_cinematic():
    result = parse_prompt("시네마틱하게 느린 편집")
    assert "min_shot_sec" in result
    assert result["min_shot_sec"] > 1.2


def test_apply_overrides():
    params = {
        "min_shot_sec": 1.2,
        "max_shot_sec": 4.0,
        "prompt": "빠른 컷",
    }
    result = apply_prompt_overrides(params, "빠른 컷")
    # Should have overridden min_shot_sec
    assert result["min_shot_sec"] < 1.2
    # Original keys preserved
    assert "max_shot_sec" in result


def test_apply_overrides_no_prompt():
    params = {"min_shot_sec": 1.2}
    result = apply_prompt_overrides(params, "")
    assert result == {"min_shot_sec": 1.2}
