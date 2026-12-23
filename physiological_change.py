"""Canlı EKG'de göreli RR aralığı değişimini işaretleyen araştırma prototipi.

Bu modül tanı koymaz. Yalnızca yeterli sinyal kalitesi ve ardışık RR
ölçümlerinde sürdürülen bir değişim varsa fizyolojik değişim uyarısı üretir.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ecg_processing import assess_signal_quality, detect_r_peaks, refine_peaks


def detect_physiological_change(
    samples: Any,
    fs: float,
    *,
    baseline_beats: int = 8,
    current_beats: int = 3,
    relative_threshold: float = 0.10,
    absolute_threshold_ms: float = 75.0,
    required_changed_beats: int = 2,
) -> dict:
    """Önceki RR aralıklarına göre sürdürülen değişimi saptar.

    Son dört RR aralığından en az üçü, önceki on RR aralığının medyanından
    en az %12 veya 90 ms (hangisi büyükse) farklı olmalıdır. Bu eşik,
    tek atımlık gürültü/artefaktın uyarı üretmesini azaltmak için kullanılır.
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
    }

    try:
        x = np.asarray(samples, dtype=float).reshape(-1)
        rate = float(fs)
    except (TypeError, ValueError, OverflowError):
        return {**empty, "reason": "Sinyal veya örnekleme frekansı geçersiz."}

    if not np.isfinite(rate) or rate < 20 or rate > 2000:
        return {**empty, "reason": "Örnekleme frekansı geçersiz."}
    if x.size < int(rate * 25):
        return {**empty, "reason": "Karşılaştırma için en az 25 saniyelik sinyal gerekiyor."}
    if not np.all(np.isfinite(x)):
        return {**empty, "reason": "Sinyalde geçersiz örnekler bulundu."}

    quality, valid = assess_signal_quality(x)
    if not valid:
        return {**empty, "reason": f"Sinyal kalitesi uygun değil: {quality}."}

    try:
        peaks, filtered = detect_r_peaks(x, rate)
        if len(peaks) < baseline_beats + current_beats + 1:
            return {**empty, "reason": "Karşılaştırma için yeterli R tepesi bulunamadı."}
        refined = refine_peaks(filtered, peaks)
        rr = np.diff(refined) / rate * 1000.0
    except (ValueError, TypeError, FloatingPointError):
        return {**empty, "reason": "R tepeleri güvenilir biçimde hesaplanamadı."}

    # Fizyolojik aralık dışındaki RR değerleri karşılaştırmaya alınmaz.
    if rr.size < baseline_beats + current_beats:
        return {**empty, "reason": "Geçerli RR aralığı sayısı yetersiz."}

    baseline = rr[:baseline_beats]
    current = rr[-current_beats:]
    baseline = baseline[np.isfinite(baseline) & (baseline >= 300.0) & (baseline <= 2000.0)]
    current_valid_mask = np.isfinite(current) & (current >= 300.0) & (current <= 2000.0)
    current_valid = current[current_valid_mask]

    if baseline.size < max(7, baseline_beats - 2) or current_valid.size < current_beats:
        return {**empty, "reason": "RR aralıklarında artefakt olasılığı var; uyarı üretilmedi."}

    baseline_rr = float(np.median(baseline))
    current_rr = float(np.median(current_valid))
    threshold = max(float(absolute_threshold_ms), baseline_rr * float(relative_threshold))
    deviations = np.abs(current - baseline_rr) >= threshold
    changed_count = int(np.count_nonzero(deviations & current_valid_mask))
    delta_ms = current_rr - baseline_rr
    change_percent = (delta_ms / baseline_rr) * 100.0 if baseline_rr > 0 else 0.0

    if changed_count < int(required_changed_beats):
        return {
            **empty,
            "reason": "Belirgin ve sürdürülen RR değişimi saptanmadı.",
            "baseline_bpm": round(60000.0 / baseline_rr, 1),
            "current_bpm": round(60000.0 / current_rr, 1),
            "change_percent": round(change_percent, 1),
            "baseline_rr_ms": round(baseline_rr, 1),
            "current_rr_ms": round(current_rr, 1),
        }

    # Son current_beats aralığının grafikteki başlangıç/bitiş örnekleri.
    first_rr_index = max(0, len(refined) - current_beats - 1)
    start_index = int(max(0, np.floor(refined[first_rr_index])))
    end_index = int(min(len(x) - 1, np.ceil(refined[-1])))

    direction = "uzadı" if delta_ms > 0 else "kısaldı"
    return {
        "detected": True,
        "reason": (
            f"Son RR aralıkları, önceki temel aralığa göre sürdürülen biçimde {direction}."
        ),
        "baseline_bpm": round(60000.0 / baseline_rr, 1),
        "current_bpm": round(60000.0 / current_rr, 1),
        "change_percent": round(change_percent, 1),
        "start_index": start_index,
        "end_index": end_index,
        "baseline_rr_ms": round(baseline_rr, 1),
        "current_rr_ms": round(current_rr, 1),
        "changed_beats": changed_count,
        "evaluated_beats": int(current_beats),
    }
