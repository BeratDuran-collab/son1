from __future__ import annotations

import numpy as np

from physiological_change import detect_physiological_change
from test_signal import generate


def test_stable_signal_does_not_trigger_change():
    signal = generate("Dengeli", fs=100.0, duration_s=75.0)
    result = detect_physiological_change(signal, 100.0)
    assert result["detected"] is False


def test_sustained_rr_change_is_detected_and_located():
    baseline = generate("Dengeli", fs=100.0, duration_s=40.0, seed=1)
    changed = generate("Hızlı", fs=100.0, duration_s=7.0, seed=2)
    changed = changed + (float(np.mean(baseline)) - float(np.mean(changed)))
    signal = np.concatenate([baseline, changed])

    result = detect_physiological_change(signal, 100.0)

    assert result["detected"] is True
    assert result["start_index"] is not None
    assert result["end_index"] is not None
    assert result["end_index"] > result["start_index"]
    assert result["baseline_bpm"] is not None
    assert result["current_bpm"] is not None
