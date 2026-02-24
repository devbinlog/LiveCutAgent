# LiveCut Agent 프로젝트 보고서

## 1. 문제 정의

밴드 공연 멀티캠 편집은 비트 기반 컷 전환, 솔로 구간 강조(드럼/보컬/기타), 관객 반응 삽입 등 감각적 판단이 필요한 반복 노동이다. 본 프로젝트는 오디오/비전/텍스트(선택) 멀티모달 신호를 결합해 컷 타이밍과 카메라 선택을 자동화한다.

## 2. 목표

- **입력**: 멀티캠 영상 N개 + 오디오 1개
- **출력**: 자동 편집 타임라인(JSON) 및 렌더 영상(mp4)
- 편집 규칙을 파라미터화하여 재현 가능한 워크플로우 제공

## 3. 시스템 개요 (Agent 파이프라인)

```
입력 영상/오디오
      │
      ▼
1) Audio Beat Analyzer ──── BPM / beat_times / onset_times / energy_curve
      │
      ▼
2) Section Classifier (확장) ── Verse / Chorus / Solo 추정 (에너지 기반)
      │
      ▼
3) Visual Attention Detector ── face / person / motion → attention_score per cam
      │
      ▼
4) Editing Decision Agent ───── cut_times / camera_selection / effects
      │
      ▼
5) Export / Render ─────────── timeline.json + rendered.mp4
```

## 4. MVP 범위

| 기능 | MVP | 확장 |
|------|-----|------|
| BPM/beat 분석 | ✅ librosa | — |
| 에너지 곡선 | ✅ RMS | 스펙트럼 flux |
| 섹션 분류 | 에너지 분해까지 | Verse/Chorus 모델 |
| 악기 인식 | ❌ | 전용 detector |
| 얼굴 검출 | ✅ MediaPipe/Haar | YOLO |
| 사람 검출 | ✅ HOG | DeepSort |
| 컷 결정 | ✅ 규칙+가중치 | RL 기반 |
| 렌더 | ✅ FFmpeg | GPU 가속 |

## 5. 베이스라인 및 실험 설계

**Baselines:**

| 방식 | 설명 |
|------|------|
| Single-cam | 첫 번째 카메라 전체 |
| Random-cut | 평균 2초 간격 무작위 컷 |
| Beat-sync | 2박마다 카메라 순환 |
| LiveCut Agent | 본 시스템 |

**정량 지표:**

- 샷 길이 분포 (mean / std / min / max)
- 온셋 정렬률 (컷이 onset ±0.08 s 내 비율)
- 카메라 다양도 (Shannon entropy)
- 상위 attention 선택률

**정성 평가 (확장):**

- 몰입감 / 자연스러움 / 솔로 강조 / 피로감(과도한 컷) — 설문 비교

## 6. 한계 및 개선 방향

- **악기/솔로 인식**: 전용 detector 또는 학습 필요 (Demucs + onset per instrument)
- **ASR 기반 섹션 분류**: 오디오 품질과 언어에 영향; Whisper 연동 가능
- **편집 스타일 프리셋**: "드럼 강조", "관객 반응 자주" 등 사용자 프리셋으로 확장
- **실시간화**: 현재 배치 전용; 스트리밍 파이프라인으로 전환 시 지연 설계 필요
