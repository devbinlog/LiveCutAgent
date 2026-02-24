# livecut-agent

멀티캠 밴드 공연 영상 자동 컷 편집 시스템

## 개요

오디오 비트/에너지 분석, 비전 기반 어텐션 점수, **자연어 프롬프트 → LLM 파라미터 변환**을 결합하여 멀티캠 영상을 자동으로 편집하는 풀스택 파이프라인입니다.

```
자연어 프롬프트 ("드럼 강조해줘")
        ↓
   AI Agent (키워드 매처 + Claude API)
        ↓  파라미터 override
Audio Beat Analyzer → Visual Attention → Decision Agent → Export/Render
  BPM/beats/onsets    face/person/motion    segments JSON    rendered.mp4
```

---

## 시스템 아키텍처

```
Browser (Next.js 14)
  │  POST /api/jobs  (multipart: 영상 + 오디오 + 파라미터)
  │  WS   ws://api:8000/ws/{job_id}  (실시간 진행)
  │  GET  /api/jobs/{id}/download/video
  ▼
FastAPI 백엔드 (Python 3.11)
  │  ThreadPoolExecutor로 파이프라인 비동기 실행
  │  JobStore (in-memory, job 상태 관리)
  ▼
AI Agent Layer
  │  Tier 1: 키워드 매처 (오프라인, 즉시)
  │  Tier 2: Claude claude-haiku-4-5 API (USE_LLM_PARSER=true 시)
  ▼
livecut Pipeline
  │  1) Audio: librosa beat/onset/energy
  │  2) Vision: OpenCV/MediaPipe + HOG (analysis_fps로 샘플링)
  │  3) Decision: 규칙 기반 플래너 (EditingRules)
  │  4) Render: FFmpeg concat + audio overlay
  ▼
data/runs/{job_id}/
  timeline.json + rendered.mp4
```

---

## 사전 요구사항

- **Python 3.11+**
- **Node.js 20+**
- **FFmpeg** — `brew install ffmpeg` (macOS) / `apt install ffmpeg` (Linux)
- **uv** (권장) — `curl -Lsf https://astral.sh/uv/install.sh | sh`

---

## 설치 및 실행

### 로컬 실행 (권장)

```bash
git clone https://github.com/devbinlog/LiveCutAgent.git
cd livecut-agent

# ── 백엔드 ──────────────────────────────────────
uv venv --python 3.11
source .venv/bin/activate         # Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"

cp .env.example .env
# .env에서 ANTHROPIC_API_KEY 설정 (선택)

uvicorn livecut.api.app:app --reload --port 8000

# ── 프론트엔드 (새 터미널) ───────────────────────
cd frontend
npm install
npm run dev                        # http://localhost:3000
```

### Docker Compose (한 번에 실행)

```bash
cp .env.example .env
docker-compose up --build
# → http://localhost:3000
```

---

## CLI 사용법

```bash
# 기본 파이프라인
livecut run \
  --cams cam01.mp4 cam02.mp4 cam03.mp4 \
  --audio audio.wav \
  --out data/runs/run1

# 파라미터 조정
livecut run \
  --cams cam01.mp4 cam02.mp4 \
  --audio audio.wav \
  --out data/runs/run2 \
  --min-shot 0.8 \
  --max-shot 3.0 \
  --fps 10 \
  --high-energy-threshold 0.55

# 베이스라인 비교 평가
livecut eval \
  --cams cam01.mp4 cam02.mp4 \
  --audio audio.wav \
  --out data/evals/eval1
```

---

## LLM 구현 원리

LiveCut Agent에서 LLM(Claude)은 **자연어 편집 지시 → 파라미터 변환기**로 동작합니다.

### 2-tier 파싱

```
프롬프트 입력
    │
    ├─ Tier 1: 키워드 매처 (regex, 무료, 오프라인)
    │      "드럼 강조" → drum_focus 프리셋
    │       → {min_shot_sec: 0.6, w_motion: 0.50, ...}
    │
    └─ Tier 2: Claude claude-haiku-4-5 (USE_LLM_PARSER=true 시)
           system prompt + 사용자 입력 → JSON override
           → {min_shot_sec: 0.6, high_energy_threshold: 0.40}
    │
    └─ merge → 최종 파라미터 override
```

### 프리셋 예시

| 프롬프트 | 감지 프리셋 | 파라미터 변화 |
|---------|-----------|-------------|
| "빠른 컷으로 편집해줘" | `fast_cut` | min_shot=0.7, max_shot=2.0 |
| "드럼 솔로 강조" | `drum_focus` | w_motion↑, min_shot=0.6 |
| "보컬 중심으로" | `vocal_focus` | w_face=0.60 |
| "시네마틱하게 느리게" | `cinematic` | min_shot=3.0, max_shot=10.0 |
| "관객 반응 자주 보여줘" | `audience_reaction` | w_face=0.55 |

### Claude API 활성화

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...
USE_LLM_PARSER=true
```

> 자세한 LLM 설계 원리: [docs/LLM_DESIGN.md](docs/LLM_DESIGN.md)

---

## 테스트

```bash
pytest tests/ -v

# 개별 모듈 직접 테스트
python -m livecut.audio.beat sample.wav
python -m livecut.decision.planner   # 합성 데이터로 self-test
```

---

## 프로젝트 구조

```
livecut-agent/
├── src/livecut/
│   ├── config.py            pydantic-settings (.env 연동)
│   ├── cli.py               CLI (run / eval)
│   ├── pipeline.py          end-to-end 오케스트레이터
│   ├── agent/
│   │   ├── prompt_parser.py 키워드 + Claude API 파싱
│   │   └── style_presets.py 편집 스타일 프리셋 10종
│   ├── api/
│   │   ├── app.py           FastAPI 앱 팩토리
│   │   ├── models.py        Pydantic 스키마
│   │   ├── job_store.py     인메모리 잡 레지스트리
│   │   ├── pipeline_runner.py 백그라운드 파이프라인 실행
│   │   └── routes/
│   │       ├── jobs.py      CRUD + 업로드/다운로드
│   │       └── ws.py        WebSocket 진행상황
│   ├── audio/
│   │   ├── beat.py          BPM/beat/onset (librosa)
│   │   └── energy.py        RMS 에너지 곡선
│   ├── vision/
│   │   ├── frames.py        프레임 샘플링 generator
│   │   ├── detectors.py     MediaPipe/Haar/HOG 검출기
│   │   └── attention.py     어텐션 점수 (가중치 주입 가능)
│   ├── decision/
│   │   ├── rules.py         EditingRules (frozen dataclass)
│   │   ├── scorer.py        카메라 점수 + 연속성 보너스
│   │   └── planner.py       plan_timeline()
│   ├── render/
│   │   ├── timeline.py      timeline.json 직렬화
│   │   ├── ffmpeg.py        FFmpeg subprocess 래퍼
│   │   └── export.py        결과물 패키징
│   └── eval/
│       ├── baselines.py     single_cam / random / beat_sync
│       ├── metrics.py       4종 정량 지표
│       └── compare.py       Markdown 비교표
├── frontend/                Next.js 14 + TailwindCSS
│   └── src/
│       ├── app/page.tsx     메인 UI (Upload → Progress → Result)
│       ├── components/      UploadDropzone, ParamsPanel, ProgressSteps, TimelineTrack
│       ├── lib/api.ts       REST + WebSocket 클라이언트
│       └── types/index.ts   TypeScript 타입 정의
├── tests/                   pytest 단위/통합 테스트
├── docs/
│   ├── LLM_DESIGN.md        LLM 구현 원리 (상세)
│   ├── REPORT.md            프로젝트 보고서
│   ├── TECH_STACK.md        기술 스택 선택 근거
│   └── API.md               API 레퍼런스 + PRD
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## 출력 구조

```
data/runs/{job_id}/
  timeline.json      컷 세그먼트 정의 (카메라/시작/끝/효과)
  rendered.mp4       최종 편집 영상
  livecut.log        단계별 실행 로그
  temp/              FFmpeg 중간 클립 (--keep-temp 시 유지)
```

---

## 환경변수 (`​.env`)

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `ANTHROPIC_API_KEY` | — | Claude API 키 (선택) |
| `USE_LLM_PARSER` | `false` | LLM 프롬프트 파싱 활성화 |
| `ANALYSIS_FPS` | `10` | 비전 분석 프레임레이트 |
| `MIN_SHOT_SEC` | `1.2` | 최소 샷 길이 |
| `MAX_SHOT_SEC` | `4.0` | 최대 샷 길이 |
| `HIGH_ENERGY_THRESHOLD` | `0.65` | 고에너지 임계값 |
| `MAX_UPLOAD_BYTES` | `4294967296` | 업로드 파일 크기 제한 (4GB) |
| `ALLOWED_ORIGINS` | — | 추가 CORS origins (콤마 구분) |
| `FFMPEG_BIN` | `ffmpeg` | ffmpeg 바이너리 경로 |
| `KEEP_TEMP_FILES` | `false` | 중간 클립 유지 여부 |

---

## 문서

- [LLM 구현 원리](docs/LLM_DESIGN.md)
- [프로젝트 보고서](docs/REPORT.md)
- [기술 스택](docs/TECH_STACK.md)
- [API 레퍼런스 + PRD](docs/API.md)
