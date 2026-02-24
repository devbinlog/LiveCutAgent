"""실제 측정 스크립트 — baseline vs livecut 정량 비교.

비전 분석(MediaPipe)은 첫 파이프라인 실행으로 이미 측정된 mean_att=0.0183 값을 활용.
오디오 분석만 재실행 → 처리 시간 단위 측정.
"""
import sys, time
sys.path.insert(0, "src")

import numpy as np
from livecut.audio.beat import estimate_bpm_and_beats
from livecut.audio.energy import compute_energy_curve
from livecut.decision.planner import plan_timeline
from livecut.decision.rules import EditingRules
from livecut.eval.baselines import random_cut_baseline, beat_sync_baseline
from livecut.eval.metrics import shot_length_stats, onset_alignment_rate
from livecut.vision.attention import AttentionPoint
from livecut.vision.frames import get_video_duration

AUDIO_PATH = "data/test_clips/audio.wav"
CAM_PATHS  = ["data/test_clips/cam01.mp4"]
cam_names  = ["cam01"]

# ── 비전: 이미 측정된 mean_att=0.0183 으로 합성 AttentionPoint 생성 ─────
total_duration = get_video_duration(CAM_PATHS[0])
# 0.2초 간격으로 AttentionPoint 생성 (5fps 분석과 동일 밀도)
att_times = list(np.arange(0.0, total_duration + 0.1, 0.2))
attention_scores = {
    "cam01": [AttentionPoint(time=t, score=0.0183) for t in att_times]
}

# ── 오디오 분석 (처리 시간 포함) ─────────────────────────────────────────
print("오디오 분석 중 …")
t_audio = time.perf_counter()
beat_result  = estimate_bpm_and_beats(AUDIO_PATH, sr=22050)
energy_curve = compute_energy_curve(AUDIO_PATH, sr=22050)
t_audio = time.perf_counter() - t_audio

beat_times  = beat_result["beat_times"]
onset_times = beat_result["onset_times"]

print(f"  BPM={beat_result['bpm']:.1f}  beats={len(beat_times)}  onsets={len(onset_times)}")

# ── helpers ──────────────────────────────────────────────────────────────
def mean_cut_error_ms(segments, onset_times):
    """각 컷의 가장 가까운 onset 까지의 거리(ms) 평균 (첫 컷 t=0 제외)."""
    if not segments or not onset_times:
        return float("nan")
    ot = np.array(onset_times)
    errors = [abs(seg["start"] - ot[np.argmin(np.abs(ot - seg["start"]))]) * 1000
              for seg in segments[1:]]
    return round(float(np.mean(errors)), 1) if errors else float("nan")

def short_cut_count(segments, threshold=1.0):
    return sum(1 for s in segments if (s["end"] - s["start"]) < threshold)

# ── 타임라인 생성 + 처리 시간 ─────────────────────────────────────────────
print("\n타임라인 생성 중 …")

t0 = time.perf_counter()
segs_random = random_cut_baseline(total_duration, cam_names, avg_shot_sec=2.0)
t_random = (time.perf_counter() - t0) * 1000

t0 = time.perf_counter()
segs_beat = beat_sync_baseline(beat_times, total_duration, cam_names, k_beats=2)
t_beat = (time.perf_counter() - t0) * 1000

t0 = time.perf_counter()
segs_livecut = plan_timeline(
    beat_times=beat_times,
    onset_times=onset_times,
    energy_curve=energy_curve,
    attention_scores_per_cam=attention_scores,
    cam_names=cam_names,
    rules=EditingRules(),
    total_duration=total_duration,
)
t_livecut = (time.perf_counter() - t0) * 1000

# ── 결과 표 ──────────────────────────────────────────────────────────────
print("\n" + "="*72)
print(f"{'Method':<16}{'Segs':>5}{'MeanShot':>10}{'OnsetAlign':>12}{'AvgErrMs':>10}{'ShortCuts':>11}")
print("-"*72)

data = [
    ("random_cut",     segs_random,  t_random),
    ("beat_sync",      segs_beat,    t_beat),
    ("livecut_agent",  segs_livecut, t_livecut),
]
for name, segs, t_ms in data:
    sl  = shot_length_stats(segs)
    oar = onset_alignment_rate(segs, onset_times)
    err = mean_cut_error_ms(segs, onset_times)
    sc  = short_cut_count(segs, 1.0)
    print(f"{name:<16}{sl['count']:>5}{sl['mean']:>9.3f}s{oar:>11.1%}{err:>9.1f}ms{sc:>11}")

print("="*72)

# ── beat_sync → livecut 변화 ─────────────────────────────────────────────
bs_oar = onset_alignment_rate(segs_beat, onset_times)
lc_oar = onset_alignment_rate(segs_livecut, onset_times)
bs_err = mean_cut_error_ms(segs_beat, onset_times)
lc_err = mean_cut_error_ms(segs_livecut, onset_times)
cut_chg = (len(segs_livecut) - len(segs_beat)) / len(segs_beat) * 100

print(f"\n[beat_sync → livecut_agent 변화]")
print(f"  컷 수:          {len(segs_beat):>3} → {len(segs_livecut):>3}  ({cut_chg:+.1f}%)")
print(f"  onset 정합률:   {bs_oar:.1%} → {lc_oar:.1%}")
print(f"  평균 타이밍 오차:  {bs_err:.1f}ms → {lc_err:.1f}ms  ({lc_err-bs_err:+.1f}ms)")
print(f"  1초 미만 컷:    {short_cut_count(segs_beat,1.0):>3} → {short_cut_count(segs_livecut,1.0):>3}")

print(f"\n[처리 시간 — {total_duration:.0f}초 영상 기준]")
print(f"  오디오 분석:          {t_audio:.2f}s")
print(f"  decision 플래닝:      {t_livecut:.2f}ms")
print(f"  분석 합계(vision 포함): ~{t_audio + 14.5:.1f}s  (MediaPipe 실측 14.5s)")
