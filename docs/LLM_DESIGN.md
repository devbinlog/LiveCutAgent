# LiveCut Agent — LLM 구현 원리

## 1. LLM이 하는 역할

LiveCut Agent에서 LLM(Claude)은 **편집 의도 파서**로 동작합니다.
사용자가 자연어로 입력한 편집 지시를 구조화된 파라미터로 변환하는 것이 핵심 역할입니다.

```
사용자 입력: "드럼 솔로 강조해줘, 빠르게"
        ↓
   LLM / 키워드 매처
        ↓
{
  "min_shot_sec": 0.6,
  "high_energy_threshold": 0.40,
  "w_motion": 0.50          ← 드럼 = 모션 가중치 상승
}
        ↓
   EditingRules + AttentionWeights 주입
        ↓
   자동 편집 파이프라인 실행
```

---

## 2. 2-tier 파싱 아키텍처

```
Prompt
  │
  ├─► [Tier 1] Keyword Matcher  (무료, 즉시, 오프라인)
  │       regex 패턴 → preset 이름 → 파라미터 override
  │
  ├─► [Tier 2] Claude API        (USE_LLM_PARSER=true 일 때만)
  │       system prompt + 사용자 메시지 → JSON override
  │
  └─► merge (Tier 2가 Tier 1을 덮어씀)
          ↓
      최종 파라미터 override dict
```

### Tier 1 — 키워드 매처 (`agent/prompt_parser.py`)

정규식 패턴으로 편집 의도를 감지하고 사전 정의된 프리셋과 매핑합니다.

```python
_KEYWORD_MAP = [
    (re.compile(r"빠른?\s*컷|fast\s*cut|dynamic", re.I), "fast_cut"),
    (re.compile(r"드럼\s*강조|drum",               re.I), "drum_focus"),
    (re.compile(r"보컬\s*강조|vocal",              re.I), "vocal_focus"),
    ...
]
```

**장점:** API 비용 없음, 응답 즉시, 오프라인 동작
**단점:** 명시적 키워드 없는 복잡한 문장 처리 불가

### Tier 2 — Claude API (`claude-haiku-4-5-20251001`)

```python
# system prompt (LLM에게 역할 부여)
SYSTEM = """
You are an editing assistant.
Respond with a JSON object of parameter overrides.
Valid keys: min_shot_sec, max_shot_sec, high_energy_threshold,
            low_energy_threshold, w_face, w_person, w_motion.
Return ONLY the JSON object.
"""

# 호출
response = client.messages.create(
    model="claude-haiku-4-5-20251001",   # 빠르고 저렴한 모델
    max_tokens=256,                       # 응답은 짧은 JSON
    system=SYSTEM_PROMPT,
    messages=[{"role": "user", "content": prompt}],
)
```

**claude-haiku를 선택한 이유:**
- JSON 반환은 작은 모델로 충분
- Sonnet/Opus 대비 10배 빠름 / 25배 저렴
- 파라미터 override는 고도의 추론 불필요

---

## 3. 프리셋 시스템 (`agent/style_presets.py`)

키워드 매처가 감지한 의도를 미리 조율된 파라미터 묶음으로 변환합니다.

| 프리셋 | 파라미터 변화 | 효과 |
|--------|-------------|------|
| `fast_cut` | min_shot=0.7, max_shot=2.0, high_energy_thr=0.45 | 컷 빈도 증가 |
| `slow_cut` | min_shot=2.5, max_shot=7.0 | 롱테이크 |
| `drum_focus` | min_shot=0.6, w_motion=0.50 | 비트 강조 + 움직임 집중 |
| `vocal_focus` | w_face=0.60, w_person=0.25 | 얼굴(보컬리스트) 우선 |
| `audience_reaction` | w_face=0.55, min_shot=1.5 | 관객 표정 집중 |
| `cinematic` | min_shot=3.0, max_shot=10.0 | 느리고 웅장 |

복수 프리셋은 **left-to-right merge** — 나중 값이 이전 값을 덮어씀.

---

## 4. Vision 가중치가 파이프라인에 적용되는 경로

```
parse_prompt("드럼 강조")
    └─► {"w_motion": 0.50, "w_face": 0.20, ...}
            │
            ▼
    apply_prompt_overrides(params, prompt)
            │
            ▼
    pipeline_runner.run_pipeline_job(params)
            │  params["w_motion"] = 0.50
            ▼
    score_camera(cam, w_face=0.20, w_person=0.30, w_motion=0.50)
            │
            ▼
    attention_score = 0.20*face + 0.30*person + 0.50*motion
            │
            ▼
    plan_timeline(attention_scores_per_cam=...)
            │  드럼 움직임이 많은 카메라가 더 자주 선택됨
            ▼
    rendered.mp4
```

---

## 5. LLM 호출 조건 및 비용

| 조건 | 동작 |
|------|------|
| `ANTHROPIC_API_KEY` 없음 | Tier 1(키워드)만 동작 |
| `USE_LLM_PARSER=false` (기본값) | Tier 1만 동작 |
| `USE_LLM_PARSER=true` + API 키 있음 | Tier 1 + Tier 2 병행 |

**예상 비용 (claude-haiku-4-5):**
- 입력: ~200 tokens (system + prompt)
- 출력: ~50 tokens (JSON)
- 요청당 약 **$0.00003** (3/1000센트)

---

## 6. LLM 응답 안정성 처리

```python
try:
    raw = response.content[0].text.strip()
    # 마크다운 코드 블록 제거 (```json ... ```)
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    parsed = json.loads(raw)
except Exception as exc:
    logger.warning(f"LLM parse failed ({exc}) — keyword fallback only")
    return {}   # 실패해도 Tier 1 결과는 유지
```

LLM 응답이 실패하거나 JSON이 깨져도 **키워드 매처 결과는 항상 유지**됩니다.

---

## 7. 향후 확장

| 확장 | 방법 |
|------|------|
| 편집 스타일 학습 | 사용자 피드백 → fine-tuning 데이터 수집 |
| 다국어 지원 | Claude의 다국어 처리 능력 그대로 활용 |
| 더 복잡한 지시 | "2분부터 3분은 드럼, 나머지는 보컬" → 구간별 파라미터 분리 |
| 자동 프리셋 추천 | 오디오 분석 결과 기반 → "이 곡은 드럼 포커스 추천" |
