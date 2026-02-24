# LiveCut Agent 기술 스택 보고서

## 1. Python 선택 이유

오디오 분석(librosa), 비디오 처리(OpenCV), 모델/도구 연동이 용이하며, 빠른 프로토타이핑과 실험 반복에 적합하다.

## 2. 오디오 분석

| 라이브러리 | 역할 |
|-----------|------|
| **librosa** | BPM/beat tracking, onset detection, RMS/에너지 추출 |
| **numpy** | 배열 연산, 정규화 |
| **scipy** | 신호 처리 보조 (find_peaks) |
| **soundfile** | 안정적인 WAV I/O |

## 3. 비전 분석

| 라이브러리 | 역할 |
|-----------|------|
| **OpenCV** | 프레임 샘플링, 모션(프레임 diff) 추정 |
| **MediaPipe** | 얼굴 검출 (우선) |
| **OpenCV Haar Cascade** | 얼굴 검출 fallback |
| **OpenCV HOG** | 사람 검출 (설치 부담 낮은 MVP) |

> YOLO/DeepSort는 optional — 설치 비용 있음, 확장 시 추가.

## 4. 편집/렌더

| 도구 | 역할 |
|------|------|
| **FFmpeg** | 구간 컷팅, concat, 오디오 오버레이 |
| **JSON** | 타임라인 직렬화 — 재현성/디버깅/추적 |

## 5. 설정/로깅

| 라이브러리 | 역할 |
|-----------|------|
| **pydantic-settings** | `.env` 기반 설정 관리, 타입 검증 |
| **loguru** | 구조화 로그, 파일 로테이션 |
| **tqdm** | 프레임 처리 진행 표시 |

## 6. 서비스화 (선택 — 확장)

```
FastAPI ──── 업로드/실행/결과 조회 REST API
   │
   └── Celery / RQ ─── 렌더링/분석 비동기 큐
                │
                └── Redis (브로커) + PostgreSQL (메타)
```

스토리지: 로컬 → 확장 시 S3 / MinIO

## 7. 운영 관점

- **파라미터 버전 관리**: `timeline.json`의 `params` 블록에 실행 파라미터 기록
- **실험 결과 저장**: `data/runs/<run_id>/` 구조로 재현 가능
- **Baseline 비교**: `livecut eval` 커맨드로 개선 근거 확보
- **Python 3.11**: `tomllib` 내장, 타입 시스템 성숙, 성능 향상
