"""Canlı EKG'de göreli RR aralığı değişimini işaretleyen araştırma prototipi.

Bu modül bir ritim bozukluğu tanısı koymaz. Son RR aralıklarını hemen
öncesindeki kişisel temel aralıkla karşılaştırır; yalnızca kaliteli sinyalde
birden fazla ardışık atım aynı yönde değiştiğinde uyarı üretir.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ecg_processing import assess_signal_quality, detect_r_peaks, refine_peaks


DEFAULT_BASELINE_BEATS = 8
DEFAULT_CURRENT_BEATS = 3
DEFAULT_RELATIVE_THRESHOLD = 0.035
DEFAULT_ABSOLUTE_THRESHOLD_MS = 25.0
DEFAULT_REQUIRED_CHANGED_BEATS = 2
MIN_COMPARISON_SECONDS = 18.0


def detect_physiological_change(
    samples: Any,
    fs: float,
    *,
    baseline_beats: int = DEFAULT_BASELINE_BEATS,
    current_beats: int = DEFAULT_CURRENT_BEATS,
    relative_threshold: float = DEFAULT_RELATIVE_THRESHOLD,
    absolute_threshold_ms: float = DEFAULT_ABSOLUTE_THRESHOLD_MS,
    required_changed_beats: int = DEFAULT_REQUIRED_CHANGED_BEATS,
) -> dict:
    """Yakın dönem RR değişimini hassas ama artefakt kontrollü biçimde saptar.

    Karşılaştırma, son ``current_beats`` RR aralığını ilk kişisel
    ``baseline_beats`` RR aralığıyla yapar. Eşik; temel RR'nin %3,5'i,
    25 ms ve temel aralığın MAD tabanlı değişkenlik sınırının en büyüğüdür.
    Son üç aralıktan en az ikisinin aynı yönde eşiği aşması gerekir.

    Başlangıç/bitiş indeksleri giriş sinyaline göre örnek indeksidir.
    """
    empty = {
        "detected": False,
        "reason": "Değişim değerlendirmesi için yeterli veri bekleniyor.",
        "baseline_bpm": None,
        "current_bpm": None,
        "change_percent": None,
        "start_index": None,
        "end_index": None,
        "baseline_rr_ms": None,
        "current_rr_ms": None,
        "threshold_ms": None,
        "direction": None,
        "changed_beats": 0,
        "evaluated_beats": int(current_beats),
    }

    try:
        x = np.asarray(samples, dtype=np.float64).reshape(-1)
        rate = float(fs)
        baseline_count = int(baseline_beats)
        current_count = int(current_beats)
        required_count = int(required_changed_beats)
        relative = float(relative_threshold)
        absolute = float(absolute_threshold_ms)
    except (TypeError, ValueError, OverflowError):
        return {**empty, "reason": "Sinyal veya analiz ayarları geçersiz."}

    if not np.isfinite(rate) or not 20.0 <= rate <= 2000.0:
        return {**empty, "reason": "Örnekleme frekansı 20–2000 Hz aralığında olmalıdır."}
    if baseline_count < 6 or current_count < 3 or not 1 <= required_count <= current_count:
        return {**empty, "reason": "Değişim algılama pencereleri geçersiz."}
    if not np.isfinite(relative) or relative <= 0 or not np.isfinite(absolute) or absolute <= 0:
        return {**empty, "reason": "Değişim algılama eşiği geçersiz."}
    if x.size < int(rate * MIN_COMPARISON_SECONDS):
        return {**empty, "reason": f"Karşılaştırma için en az {MIN_COMPARISON_SECONDS:.0f} saniyelik sinyal gerekiyor."}
    if not np.all(np.isfinite(x)):
        return {**empty, "reason": "Sinyalde geçersiz örnekler bulundu."}

    quality, quality_ok = assess_signal_quality(x)
    if not quality_ok:
        return {**empty, "reason": f"Sinyal kalitesi uygun değil: {quality}."}

    try:
        peaks, filtered = detect_r_peaks(x, rate)
        refined = refine_peaks(filtered, peaks)
        rr = np.diff(refined) / rate * 1000.0
    except (ValueError, TypeError, FloatingPointError, IndexError):
        return {**empty, "reason": "R tepeleri güvenilir biçimde hesaplanamadı."}

    required_rr = baseline_count + current_count
    if rr.size < required_rr:
        return {**empty, "reason": "Karşılaştırma için yeterli R tepesi bulunamadı."}

    # Oturumun başındaki ilk güvenilir RR aralıkları kişisel başlangıç
    # referansı olarak korunur. Böylece değişim başladıktan birkaç saniye
    # sonra da referans kendiliğinden yeni düzeye kayıp değişimi gizlemez.
    baseline_raw = rr[:baseline_count]
    current_raw = rr[-current_count:]
    baseline_mask = np.isfinite(baseline_raw) & (baseline_raw >= 300.0) & (baseline_raw <= 2000.0)
    current_mask = np.isfinite(current_raw) & (current_raw >= 300.0) & (current_raw <= 2000.0)
    baseline = baseline_raw[baseline_mask]
    current = current_raw[current_mask]

    if baseline.size < max(6, baseline_count - 2) or current.size < current_count:
        return {**empty, "reason": "RR aralıklarında artefakt olasılığı var; güvenilir değişim bildirimi üretilmedi."}

    baseline_rr = float(np.median(baseline))
    current_rr = float(np.median(current))
    mad = float(np.median(np.abs(baseline - baseline_rr)))
    variability_floor = 3.0 * 1.4826 * mad
    threshold = max(absolute, baseline_rr * relative, variability_floor)

    direction_sign = -1.0 if current_rr < baseline_rr else 1.0
    deviations = current - baseline_rr
    same_direction = (deviations * direction_sign) >= threshold
    changed_count = int(np.count_nonzero(same_direction))
    delta_ms = current_rr - baseline_rr
    change_percent = (delta_ms / baseline_rr) * 100.0 if baseline_rr > 0 else 0.0
    baseline_bpm = 60000.0 / baseline_rr
    current_bpm = 60000.0 / current_rr
    direction = "Hızlandı" if current_bpm > baseline_bpm else "Yavaşladı" if current_bpm < baseline_bpm else "Değişmedi"

    common = {
        "baseline_bpm": round(baseline_bpm, 1),
        "current_bpm": round(current_bpm, 1),
        "change_percent": round(change_percent, 2),
        "baseline_rr_ms": round(baseline_rr, 1),
        "current_rr_ms": round(current_rr, 1),
        "threshold_ms": round(threshold, 1),
        "direction": direction,
        "changed_beats": changed_count,
        "evaluated_beats": current_count,
    }

    if changed_count < required_count:
        return {
            **empty,
            **common,
            "reason": "Son RR aralıklarında eşik üstü, aynı yönde ve sürdürülen bir değişim saptanmadı.",
        }

    # Son penceredeki aynı yönde eşik aşan RR aralıklarını bul.
    # En az iki aralık koşulunu sağlayan pencerenin ilk değişmiş atımından
    # son değişmiş atıma kadar tüm bölgeyi vurgula; arada tek bir normal RR
    # bulunması yeşil alanı yalnızca tek atıma daraltmasın.
    all_rr_valid = np.isfinite(rr) & (rr >= 300.0) & (rr <= 2000.0)
    all_changed = all_rr_valid & (((rr - baseline_rr) * direction_sign) >= threshold)
    last_window_start = max(0, rr.size - current_count)
    changed_indices = np.flatnonzero(all_changed[last_window_start:]) + last_window_start
    if changed_indices.size < required_count:
        return {**empty, **common, "reason": "Değişen atımların konumu güvenilir biçimde belirlenemedi."}

    run_end = int(changed_indices[-1])
    run_start = int(changed_indices[0])
    while run_start > baseline_count and bool(all_changed[run_start - 1]):
        run_start -= 1

    # RR[j], R tepesi[j] ile R tepesi[j+1] arasındaki aralıktır.
    start_index = int(max(0, np.floor(refined[run_start])))
    end_index = int(min(x.size - 1, np.ceil(refined[run_end + 1])))
    if end_index <= start_index:
        return {**empty, **common, "reason": "Değişim bölgesinin örnek aralığı güvenilir hesaplanamadı."}

    return {
        **common,
        "detected": True,
        "reason": (
            f"Son RR aralıklarında önceki kişisel temel değere göre "
            f"sürdürülen bir değişim algılandı; kalp hızı {direction.lower()}."
        ),
        "start_index": start_index,
        "end_index": end_index,
    }
