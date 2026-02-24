# LiveCut Agent — API 레퍼런스 & PRD

## 프로젝트 한 줄 정의

> LiveCut Agent는 밴드 공연 멀티캠 영상을 입력받아, 오디오(비트/BPM/에너지) + 비주얼(보컬/악기/연주 강도/관객 반응) 신호를 결합해 비트 단위 컷 편집(카메라 선택/컷 타이밍/줌)을 자동 생성하는 시스템입니다.

---

## PRD (Product Requirements Document)

### 1. Problem

밴드 공연 멀티캠 편집은

1. 비트 단위 컷 타이밍
2. 섹션(Verse/Chorus/Solo) 기반 연출
3. 악기/보컬 강조
4. 관객 반응 삽입

등 감각적 판단이 필요한 반복 노동이다. 숙련 편집자는 시간당 2–4분 분량을 처리한다.

### 2. Goal

- 1시간 공연 영상을 10–20분 내 자동 초안 편집
- 컷 타이밍: 온셋/비트 기반, 에너지 연동
- 카메라 선택: 어텐션 점수 기반, 연속성 유지
- 재현 가능: 파라미터 변경 → 결과 변경 추적

### 3. Non-Goals (MVP)

- 실시간/라이브 스트리밍 편집
- 악기별 솔로 자동 인식 (확장 과제)
- 자막/자동 자르기 (추후)

---

## Python 모듈 API

### `livecut.audio.beat`

```python
def estimate_bpm_and_beats(
    audio_path: str | Path,
    sr: int = 22050,
    *,
    onset_delta: float = 0.07,
) -> BeatResult:
    """
    Returns:
        BeatResult(
            bpm: float,
            beat_times: list[float],   # seconds
            onset_times: list[float],  # seconds
        )
    """
```

### `livecut.audio.energy`

```python
def compute_energy_curve(
    audio_path: str | Path,
    sr: int = 22050,
    window_sec: float = 0.5,
) -> EnergyCurve:
    """
    Returns:
        EnergyCurve(
            times: list[float],   # centre of each analysis window
            values: list[float],  # normalised RMS in [0, 1]
        )
    """

def energy_at(curve: EnergyCurve, t: float) -> float:
    """Linearly interpolated energy at time t."""
```

### `livecut.vision.frames`

```python
def sample_frames(
    video_path: str | Path,
    fps: float = 10.0,
) -> Generator[tuple[float, np.ndarray], None, None]:
    """Yields (timestamp_sec, bgr_frame) at analysis_fps."""

def get_video_duration(video_path: str | Path) -> float:
    """Return video duration in seconds."""
```

### `livecut.vision.detectors`

```python
@dataclass
class CombinedDetector:
    def detect(self, frame_bgr: np.ndarray) -> DetectionResult: ...
    def close(self) -> None: ...

@dataclass
class DetectionResult:
    face_score: float    # 0–1
    person_score: float  # 0–1
    face_count: int
    person_count: int
```

### `livecut.vision.attention`

```python
def score_camera(
    video_path: str | Path,
    fps: float = 10.0,
    detector: CombinedDetector | None = None,
) -> list[AttentionPoint]:
    """Returns [(timestamp, attention_score), ...]"""

def score_all_cameras(
    cam_paths: list[str | Path],
    fps: float = 10.0,
) -> dict[str, list[AttentionPoint]]:
    """Returns {cam_name: [AttentionPoint, ...], ...}"""

def attention_at(series: list[AttentionPoint], t: float) -> float:
    """Interpolated attention score at time t."""
```

Attention formula:
```
score = 0.45 * face_score + 0.35 * person_score + 0.20 * motion_score
```

### `livecut.decision.rules`

```python
@dataclass(frozen=True)
class EditingRules:
    min_shot_sec: float = 1.2
    max_shot_sec: float = 4.0
    high_energy_threshold: float = 0.65
    low_energy_threshold: float = 0.35
    high_energy_min_shot_factor: float = 0.9
    low_energy_max_shot_factor: float = 1.5
    same_cam_bonus: float = 0.05
    frequent_change_penalty: float = 0.05
    onset_snap_window: float = 0.08

    def effective_min_shot(self, energy: float) -> float: ...
    def effective_max_shot(self, energy: float) -> float: ...
```

### `livecut.decision.planner`

```python
def plan_timeline(
    beat_times: list[float],
    onset_times: list[float],
    energy_curve: EnergyCurve,
    attention_scores_per_cam: dict[str, list[AttentionPoint]],
    cam_names: list[str],
    rules: EditingRules | None = None,
    total_duration: float | None = None,
) -> list[dict]:
    """
    Returns list of segments:
        {
            "start": float,
            "end": float,
            "camera": str,
            "reason": "beat" | "onset" | "forced" | "initial",
            "effects": list[str],  # "fast_cut" | "long_take"
        }
    """
```

### `livecut.render.timeline`

```python
def build_timeline(segments, audio_path, cam_paths, params) -> dict: ...
def save_timeline(timeline: dict, path: str | Path) -> Path: ...
def load_timeline(path: str | Path) -> dict: ...
```

### `livecut.render.ffmpeg`

```python
def render_segments(
    segments: list[dict],
    cam_path_map: dict[str, str | Path],
    audio_path: str | Path,
    out_dir: Path,
    keep_temp: bool = False,
) -> Path:
    """Returns path to rendered.mp4"""
```

### `livecut.render.export`

```python
def export_run(
    segments, cam_paths, audio_path, out_dir,
    params=None, keep_temp=False, render=True,
) -> dict[str, Path]:
    """Returns {"timeline": Path, "video": Path | None}"""
```

### `livecut.eval.metrics`

```python
def shot_length_stats(segments) -> dict[str, float]:
    """mean / std / min / max / count"""

def onset_alignment_rate(segments, onset_times, window=0.08) -> float:
    """Fraction of cuts within ±window of any onset."""

def camera_entropy(segments) -> float:
    """Shannon entropy (bits) of camera distribution."""

def top_attention_selection_rate(segments, attention_scores_per_cam) -> float:
    """Fraction where the highest-attention camera was chosen."""

def compute_all_metrics(segments, onset_times, attention_scores_per_cam) -> dict: ...
```

### `livecut.eval.compare`

```python
def run_comparison(
    cam_paths: list[str | Path],
    audio_path: str | Path,
    out_dir: str | Path,
) -> str:
    """Runs all baselines + LiveCut, prints and saves Markdown table."""
```

---

## CLI Reference

```
livecut run
  --cams CAM [CAM ...]          Camera video files
  --audio AUDIO                 Master audio WAV
  --out DIR                     Output directory
  --min-shot FLOAT              Min shot duration (default: 1.2)
  --max-shot FLOAT              Max shot duration (default: 4.0)
  --fps FLOAT                   Analysis FPS (default: 10.0)
  --high-energy-threshold FLOAT (default: 0.65)
  --keep-temp                   Keep intermediate clips

livecut eval
  --cams CAM [CAM ...]
  --audio AUDIO
  --out DIR
```

---

## UI IA (MVP)

```
Desktop 1440 — 4 프레임

[1] Upload
    ┌─────────────────────────────┬──────────┐
    │  UploadDropzone             │          │
    │  (drag & drop cameras,      │ Params   │
    │   audio)                    │ Panel    │
    ├─────────────────────────────│          │
    │  CameraList (썸네일)        │ min_shot │
    │  [cam01] [cam02] [cam03]    │ max_shot │
    ├─────────────────────────────│ energy_t │
    │  [Run LiveCut ▶]            │          │
    └─────────────────────────────┴──────────┘

[2] Progress
    ProgressSteps:
    ● Beat/Energy  ● Vision  ● Decision  ○ Export  ○ Render

[3] Timeline Review
    TimelineTrack: [cam01████][cam02██][cam01███████]...
    VideoPreview: 선택 카메라 실시간 미리보기

[4] Export / Download
    [Render ▶]  →  rendered.mp4 + timeline.json 다운로드
```

**컴포넌트 목록**

| 컴포넌트 | 역할 |
|---------|------|
| `UploadDropzone` | 파일 드래그앤드롭 |
| `CameraList` | 각 캠 썸네일 표시 |
| `RunPipelineButton` | Primary "Run LiveCut" |
| `ProgressSteps` | Beat / Vision / Decision / Export / Render |
| `TimelineTrack` | 구간별 색상 블록 |
| `VideoPreview` | 선택 카메라 / 최종 렌더 미리보기 |
| `ParamsPanel` | min_shot, max_shot, energy thresholds |
