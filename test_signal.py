"""Dahili demo/test ECG sinyali üreticisi (gerçek sensör verisi değildir).

Bu modül Analiz ekranındaki çevrimdışı simülasyon için kullanılır. Üretilen veriler
fizyolojik kayıt veya deney katılımcısı verisi olarak değerlendirilmemelidir.
"""
from __future__ import annotations

import numpy as np

SCENARIOS = {
    "Dengeli": (72.0, 0.025, "Yaklaşık 72 BPM, düşük gürültülü sentetik EKG."),
    "Sakin": (62.0, 0.018, "Yaklaşık 62 BPM, düşük genlik değişkenliği."),
    "Hızlı": (104.0, 0.035, "Yaklaşık 104 BPM; yalnızca yazılım gösterimi."),
    "Gürültülü": (78.0, 0.16, "Hareket/elektrot gürültüsünü taklit eden sentetik örnek."),
}


def generate(scenario: str = "Dengeli", fs: float = 100.0, duration_s: float = 75.0,
             seed: int = 2026) -> np.ndarray:
    """Return a deterministic synthetic ECG-like trace in arbitrary ADC units.

    The model uses Gaussian P/QRS/T waves and mild baseline drift. It is for UI
    smoke tests only and must never be used as clinical or participant data.
    """
    if not np.isfinite(fs) or not 20 <= float(fs) <= 2000:
        raise ValueError("Örnekleme frekansı 20–2000 Hz aralığında olmalı.")
    if not np.isfinite(duration_s) or not 2 <= float(duration_s) <= 600:
        raise ValueError("Test süresi 2–600 saniye aralığında olmalı.")
    bpm, noise_level, _ = SCENARIOS.get(scenario, SCENARIOS["Dengeli"])
    fs = float(fs)
    n = int(round(fs * float(duration_s)))
    t = np.arange(n, dtype=float) / fs
    rng = np.random.default_rng(seed)

    # Mild RR jitter adds realism but remains intentionally synthetic.
    nominal_rr = 60.0 / bpm
    beat_times = [0.8]
    while beat_times[-1] < duration_s + nominal_rr:
        rr = nominal_rr + rng.normal(0.0, 0.004)
        beat_times.append(beat_times[-1] + max(0.35, rr))

    signal = 2048.0 + 3.0 * np.sin(2 * np.pi * 0.22 * t)
    for beat in beat_times:
        # Gaussian P, Q, R, S, T components (arbitrary ADC units).
        signal += 35.0 * np.exp(-0.5 * ((t - (beat - 0.19)) / 0.035) ** 2)
        signal -= 70.0 * np.exp(-0.5 * ((t - (beat - 0.025)) / 0.010) ** 2)
        signal += 650.0 * np.exp(-0.5 * ((t - beat) / 0.012) ** 2)
        signal -= 115.0 * np.exp(-0.5 * ((t - (beat + 0.025)) / 0.012) ** 2)
        signal += 90.0 * np.exp(-0.5 * ((t - (beat + 0.24)) / 0.065) ** 2)

    signal += rng.normal(0.0, noise_level * 300.0, n)
    if scenario == "Gürültülü":
        signal += 24.0 * np.sin(2 * np.pi * 18.0 * t) + 12.0 * np.sin(2 * np.pi * 31.0 * t)
    return np.clip(signal, 5.0, 4090.0).astype(np.float64)
