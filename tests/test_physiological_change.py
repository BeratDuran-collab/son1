from __future__ import annotations

import numpy as np

from physiological_change import detect_physiological_change


def _synthetic_segments(segments, fs: float = 100.0, seed: int = 2026) -> np.ndarray:
    """Sadece algoritma testi için farklı BPM bölümleri üreten sentetik EKG."""
    rng = np.random.default_rng(seed)
    total_duration = sum(float(duration) for duration, _bpm in segments)
    count = int(round(total_duration * fs))
    times = np.arange(count, dtype=np.float64) / fs
    signal = 2048.0 + 2.5 * np.sin(2 * np.pi * 0.2 * times)

    boundaries = []
    elapsed = 0.0
    for duration, bpm in segments:
        boundaries.append((elapsed, elapsed + float(duration), 60.0 / float(bpm)))
        elapsed += float(duration)

    beat_times = [0.8]
    while beat_times[-1] < total_duration - 0.2:
        current_time = beat_times[-1]
        rr = 60.0 / 72.0
        for start, stop, nominal_rr in boundaries:
            if start <= current_time < stop:
                rr = nominal_rr
                break
        beat_times.append(current_time + max(0.35, rr + rng.normal(0.0, 0.0018)))

    for beat in beat_times:
        signal += 35.0 * np.exp(-0.5 * ((times - (beat - 0.19)) / 0.035) ** 2)
        signal -= 70.0 * np.exp(-0.5 * ((times - (beat - 0.025)) / 0.010) ** 2)
        signal += 650.0 * np.exp(-0.5 * ((times - beat) / 0.012) ** 2)
        signal -= 115.0 * np.exp(-0.5 * ((times - (beat + 0.025)) / 0.012) ** 2)
        signal += 90.0 * np.exp(-0.5 * ((times - (beat + 0.24)) / 0.065) ** 2)

    signal += rng.normal(0.0, 5.0, count)
    return np.clip(signal, 5.0, 4090.0)


def test_stable_signal_does_not_trigger_change():
    signal = _synthetic_segments([(75.0, 72.0)])
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is False


def test_modest_sustained_change_is_detected():
    signal = _synthetic_segments([(40.0, 72.0), (15.0, 75.0)], seed=1)
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is True
    assert result["direction"] == "Hızlandı"
    assert result["current_bpm"] > result["baseline_bpm"]
    assert result["end_index"] > result["start_index"]


def test_large_sustained_change_is_detected():
    signal = _synthetic_segments([(40.0, 72.0), (15.0, 104.0)], seed=2)
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is True
    assert result["direction"] == "Hızlandı"


def test_insufficient_signal_does_not_trigger():
    signal = _synthetic_segments([(10.0, 72.0)])
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is False


def test_change_below_noise_threshold_does_not_trigger():
    signal = _synthetic_segments([(40.0, 72.0), (15.0, 74.0)], seed=3)
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is False


def test_sustained_slowdown_is_detected():
    signal = _synthetic_segments([(40.0, 72.0), (15.0, 68.0)], seed=4)
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is True
    assert result["direction"] == "Yavaşladı"
    assert result["current_bpm"] < result["baseline_bpm"]


def test_change_indices_remain_aligned_at_500_hz():
    fs = 500.0
    signal = _synthetic_segments([(40.0, 72.0), (15.0, 75.0)], fs=fs, seed=21)
    result = detect_physiological_change(signal, fs)
    assert result["detected"] is True
    assert 0 <= result["start_index"] < result["end_index"] < len(signal)
