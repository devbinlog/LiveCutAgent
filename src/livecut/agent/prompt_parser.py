"""Prompt → EditingParams overrides.

Strategy (two-tier):
1. Keyword matching (no API cost, instant): covers most common phrases.
2. Claude API (optional): used when keyword matching is uncertain or
   ANTHROPIC_API_KEY is set and USE_LLM_PARSER=true in env.

Public API
----------
parse_prompt(prompt: str) -> ParamOverride
    Return merged parameter overrides from the prompt.

apply_prompt_overrides(params: dict, prompt: str) -> dict
    Apply prompt-derived overrides to an existing params dict in-place copy.
"""

from __future__ import annotations

import os
import re
from typing import Any

from loguru import logger

from livecut.agent.style_presets import PRESETS, ParamOverride, merge_overrides


# ── Keyword → preset mapping ───────────────────────────────────────────────

_KEYWORD_MAP: list[tuple[re.Pattern, str]] = [
    # Rhythm
    (re.compile(r"빠른?\s*컷|다이나믹|fast\s*cut|dynamic", re.I), "fast_cut"),
    (re.compile(r"느린?\s*컷|감성적|슬로우|slow|cinematic|cinema", re.I), "slow_cut"),
    (re.compile(r"다이나믹|energetic|활기", re.I), "dynamic"),
    (re.compile(r"시네마틱|영화?같|cinematic", re.I), "cinematic"),
    # Focus
    (re.compile(r"보컬\s*강조|보컬\s*중심|vocal|singer", re.I), "vocal_focus"),
    (re.compile(r"드럼\s*강조|드럼\s*중심|drum|타악", re.I), "drum_focus"),
    (re.compile(r"기타\s*강조|기타\s*중심|guitar", re.I), "guitar_focus"),
    (re.compile(r"관객\s*반응|관중|audience|crowd", re.I), "audience_reaction"),
    # Energy
    (re.compile(r"고에너지|high\s*energy|하이\s*에너지|클라이맥스", re.I), "high_energy"),
    (re.compile(r"저에너지|low\s*energy|잔잔|조용|부드", re.I), "low_energy"),
]


def _keyword_parse(prompt: str) -> list[str]:
    """Return list of matched preset names from *prompt*."""
    matched: list[str] = []
    for pattern, preset_name in _KEYWORD_MAP:
        if pattern.search(prompt):
            matched.append(preset_name)
            logger.debug(f"[prompt] keyword match: '{preset_name}' from pattern={pattern.pattern!r}")
    return matched


# ── LLM-based parsing (Claude API) ────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are an editing assistant for a multicam band-performance auto-edit system.
The user will describe how they want the video edited.
Respond with a JSON object of parameter overrides. Valid keys:
  min_shot_sec (float, 0.3–10), max_shot_sec (float, 1–30),
  high_energy_threshold (float, 0–1), low_energy_threshold (float, 0–1),
  w_face (float, 0–1), w_person (float, 0–1), w_motion (float, 0–1).
Only include keys that need to change from defaults.
Return ONLY the JSON object, no explanation.
Examples:
  User: "드럼 솔로 구간 강조해줘"
  → {"min_shot_sec": 0.6, "high_energy_threshold": 0.4, "w_motion": 0.5}

  User: "감성적으로 천천히"
  → {"min_shot_sec": 3.0, "max_shot_sec": 10.0, "w_face": 0.6}
"""


def _llm_parse(prompt: str) -> ParamOverride:
    """Call Claude API to parse the prompt into parameter overrides."""
    import json

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        logger.debug("[prompt] ANTHROPIC_API_KEY not set — skipping LLM parse")
        return {}

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=256,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        # Strip markdown code fences if present
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        parsed: dict = json.loads(raw)
        logger.info(f"[prompt] LLM override: {parsed}")
        return ParamOverride(**{k: v for k, v in parsed.items() if k in ParamOverride.__annotations__})  # type: ignore[misc]
    except Exception as exc:
        logger.warning(f"[prompt] LLM parse failed ({exc}) — using keyword fallback only")
        return {}


# ── Public API ─────────────────────────────────────────────────────────────

def parse_prompt(prompt: str) -> ParamOverride:
    """Derive parameter overrides from a natural-language *prompt*.

    Tries keyword matching first; if ``ANTHROPIC_API_KEY`` is set and
    ``USE_LLM_PARSER=true``, also calls the Claude API and merges results.
    """
    if not prompt.strip():
        return {}

    # Keyword matching
    preset_names = _keyword_parse(prompt)
    keyword_override = merge_overrides(*[PRESETS[n] for n in preset_names])

    # LLM override (optional)
    use_llm = os.environ.get("USE_LLM_PARSER", "false").lower() == "true"
    if use_llm:
        llm_override = _llm_parse(prompt)
        final = merge_overrides(keyword_override, llm_override)
    else:
        final = keyword_override

    logger.info(f"[prompt] '{prompt[:60]}' → overrides={dict(final)}")
    return final


def apply_prompt_overrides(params: dict[str, Any], prompt: str) -> dict[str, Any]:
    """Return a copy of *params* with prompt-derived overrides applied."""
    overrides = parse_prompt(prompt)
    result = dict(params)
    for k, v in overrides.items():
        if k in result or k.startswith("w_"):
            result[k] = v
    return result
