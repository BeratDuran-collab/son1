"""EKG ön işleme, R tepesi bulma ve BPM/HRV hesabı.

Bu modül Streamlit'ten bağımsızdır; birim testleri `tests/` altındadır.
Algoritma bir araştırma prototipidir ve klinik olarak doğrulanmamıştır.
"""
from __future__ import annotations
from typing import Any
import re
import numpy as np

MIN_HRV_SECONDS = 60.0      # RMSSD/SDNN raporlamak için asgari kayıt süresi
MIN_HRV_RR_COUNT = 20       # HRV için asgari geçerli RR sayısı
MAX_ARTIFACT_RATIO = 0.30   # RR aralıklarının bu orandan fazlası atılırsa HRV raporlanmaz


def parse_samples(raw: Any) -> np.ndarray:
    if raw is None:
        return np.array([], dtype=float)
    if isinstance(raw, dict):
        def key_fn(item):
            k = str(item[0])
            return (0, int(k), "") if k.isdigit() else (1, 0, k)
        return parse_samples([v for _, v in sorted(raw.items(), key=key_fn)])
    if isinstance(raw, (list, tuple, np.ndarray)):
        out = []
        for x in raw:
            try:
                v = float(x)
                if np.isfinite(v):
                    out.append(v)
            except (TypeError, ValueError):
                continue
        return np.asarray(out, dtype=float)
    if isinstance(raw, str):
        return parse_samples([x for x in re.split(r"[,;\s]+", raw) if x])
    return np.array([], dtype=float)


def assess_signal_quality(samples: np.ndarray) -> tuple[str, bool]:
    if samples.size < 100:
        return "Yetersiz örnek sayısı (en az 100 örnek gerekli)", False
    if not np.all(np.isfinite(samples)):
        return "Geçersiz sayısal değerler", False
    if float(np.std(samples)) < 1e-6:
        return "Düz sinyal / sensör temassızlığı olasılığı", False
    lo, hi = float(np.min(samples)), float(np.max(samples))
    # 12 bit ADC (ESP32) için ray değerlerinde kırpılma kontrolü.
    # Yalnızca veri gerçekten 0–4095 aralığında ise uygulanır; mV cinsinden dosyalar yanlışlıkla reddedilmez.
    if lo >= 0 and hi <= 4095 and hi > 100:
        if np.mean((samples <= 2) | (samples >= 4093)) > 0.10:
            return "ADC doygunluğu / kırpılma", False
    # Genel kırpılma: aynı uç değerin çok sık tekrarı.
    if np.mean(samples == hi) > 0.05 or np.mean(samples == lo) > 0.05:
        return "Sinyal kırpılması (aynı uç değer çok sık tekrarlanıyor)", False
    return "Ön kontrol uygun", True


def moving_average(samples: np.ndarray, fs: float, enabled: bool = True) -> np.ndarray:
    if not enabled or samples.size < 5:
        return samples.copy()
    width = max(2, min(5, int(round(fs * 0.015))))
    kernel = np.ones(width, dtype=float) / width
    padded = np.pad(samples, (width // 2, width - 1 - width // 2), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def _box_filter(x: np.ndarray, width: int) -> np.ndarray:
    """Kenar değerleri koruyan, cumsum tabanlı hızlı hareketli ortalama (çıktı uzunluğu = girdi)."""
    width = int(max(1, width))
    if width == 1 or x.size == 0:
        return x.astype(float).copy()
    left = width // 2
    right = width - 1 - left
    padded = np.pad(x.astype(float), (left, right), mode="edge")
    c = np.cumsum(np.insert(padded, 0, 0.0))
    return (c[width:] - c[:-width]) / width


def detect_r_peaks(samples: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """Basit prototip dedektörü: taban çizgisi giderme, polarite düzeltme, uyarlanabilir eşik.
    Klinik doğrulama yerine geçmez. Dönüş: (tepe indeksleri, işlenmiş sinyal)."""
    samples = np.asarray(samples, dtype=float)
    if samples.size < max(100, int(fs * 2)) or fs < 20 or fs > 2000:
        return np.array([], dtype=int), samples.copy()
    # 1) Taban çizgisi kayması (solunum / elektrot) ~0.6 sn'lik hareketli ortalamayla giderilir.
    baseline = _box_filter(samples, int(round(fs * 0.6)) | 1)
    x = samples - baseline
    # 2) Yüksek frekanslı gürültüyü sınırlayan kısa yumuşatma.
    smooth = _box_filter(x, max(1, int(round(fs * 0.025))))
    # 3) Ters bağlanmış elektrotlar için polarite düzeltmesi.
    p_hi, p_lo = np.percentile(smooth, 99.0), np.percentile(smooth, 1.0)
    if abs(p_lo) > abs(p_hi) * 1.2:
        smooth = -smooth
        p_hi, p_lo = np.percentile(smooth, 99.0), np.percentile(smooth, 1.0)
    med = float(np.median(smooth))
    amp = float(p_hi - med)
    if not np.isfinite(amp) or amp <= 1e-9:
        return np.array([], dtype=int), smooth
    threshold = med + 0.40 * amp
    min_distance = max(1, int(fs * 0.30))   # ~200 bpm üst sınır
    inner = smooth[1:-1]
    candidates = np.where((inner > smooth[:-2]) & (inner >= smooth[2:]) & (inner > threshold))[0] + 1
    peaks: list[int] = []
    for idx in candidates:
        if not peaks or idx - peaks[-1] >= min_distance:
            peaks.append(int(idx))
        elif smooth[idx] > smooth[peaks[-1]]:
            peaks[-1] = int(idx)
    if len(peaks) >= 4:   # T dalgası/gürültü kaynaklı küçük tepeleri ele
        amps = smooth[peaks]
        keep = amps >= 0.5 * float(np.median(amps))
        peaks = [p for p, k in zip(peaks, keep) if k]
    return np.asarray(peaks, dtype=int), smooth


def refine_peaks(signal: np.ndarray, peaks: np.ndarray) -> np.ndarray:
    """Parabolik interpolasyonla tepe konumunu örnek-altı (sub-sample) çözünürlüğe getirir.
    Düşük örnekleme hızında RMSSD gibi ms düzeyindeki ölçümlerin kuantizasyon hatasını azaltır."""
    out = peaks.astype(float).copy()
    for i, p in enumerate(peaks):
        if 0 < p < len(signal) - 1:
            a, b, c = signal[p - 1], signal[p], signal[p + 1]
            denom = a - 2 * b + c
            if abs(denom) > 1e-12:
                shift = 0.5 * (a - c) / denom
                if -1.0 <= shift <= 1.0:
                    out[i] = p + shift
    return out


def _invalid(samples, quality, **extra) -> dict:
    base = {
        "is_valid": False, "hrv_valid": False, "quality": quality, "bpm": None,
        "sdnn_ms": None, "rmssd_ms": None, "peaks": np.array([], dtype=int),
        "filtered": samples, "state_label": "Geçersiz ölçüm",
        "recommended_hz": None, "rr_count": 0, "artifact_ratio": None,
        "duration_s": None,
        "measurement_note": "Yeterli ve güvenilir veri olmadan metrik üretilmedi.",
    }
    base.update(extra)
    return base


def analyze_ecg_signal(samples: np.ndarray, fs: float = 100.0) -> dict:
    samples = np.asarray(samples, dtype=float)
    quality, ok = assess_signal_quality(samples)
    if not ok or not np.isfinite(fs) or fs <= 0:
        return _invalid(samples, quality)
    peaks, filtered = detect_r_peaks(samples, fs)
    if len(peaks) < 3:
        return _invalid(samples, "Yetersiz R tepesi: en az 3 tepe gerekli", filtered=filtered, peaks=peaks)
    refined = refine_peaks(filtered, peaks)
    rr = np.diff(refined) / fs * 1000.0
    ok_rr = (rr >= 300.0) & (rr <= 2000.0)       # fizyolojik aralık dışı = artefakt
    if ok_rr.sum() < 2:
        return _invalid(samples, "Geçerli RR aralığı yetersiz", filtered=filtered, peaks=peaks,
                        rr_count=int(ok_rr.sum()))
    median_rr = float(np.median(rr[ok_rr]))
    ok_rr &= np.abs(rr - median_rr) <= max(200.0, 0.20 * median_rr)   # kaba ektopik/artefakt filtresi
    if ok_rr.sum() < 2:
        return _invalid(samples, "Artefakt temizliği sonrası RR verisi yetersiz", filtered=filtered,
                        peaks=peaks, rr_count=int(ok_rr.sum()))
    valid_rr = rr[ok_rr]
    artifact_ratio = float(1.0 - ok_rr.mean())
    bpm = 60000.0 / float(np.mean(valid_rr))
    sdnn = float(np.std(valid_rr, ddof=1))
    # ARDIŞIK farklar: yalnızca iki komşu RR de geçerliyse hesaba katılır (atılan atımların iki yanı birleştirilmez).
    pair_ok = ok_rr[:-1] & ok_rr[1:]
    diffs = (rr[1:] - rr[:-1])[pair_ok]
    rmssd = float(np.sqrt(np.mean(diffs ** 2))) if diffs.size >= 1 else None
    duration = len(samples) / fs
    common = {"is_valid": True, "peaks": peaks, "filtered": filtered, "rr_count": int(len(valid_rr)),
              "artifact_ratio": round(artifact_ratio, 3), "duration_s": round(duration, 1),
              "bpm": round(bpm, 1), "state_label": "Ritim ölçümü tamamlandı", "recommended_hz": None}
    if duration < MIN_HRV_SECONDS:
        return {**_invalid(samples, ""), **common, "hrv_valid": False,
                "quality": "Ritim tahmini hesaplandı; HRV için kayıt süresi kısa",
                "state_label": "BPM hesaplandı; HRV değerlendirmesi için yetersiz süre",
                "measurement_note": "BPM yalnızca prototip ritim tahminidir. Kayıt 60 saniyeden kısa olduğu için SDNN/RMSSD raporlanmadı."}
    if len(valid_rr) < MIN_HRV_RR_COUNT or artifact_ratio > MAX_ARTIFACT_RATIO:
        return {**_invalid(samples, ""), **common, "hrv_valid": False,
                "quality": "Ritim tahmini hesaplandı; HRV için artefakt oranı yüksek veya RR sayısı az",
                "state_label": "BPM hesaplandı; HRV güvenilir değil",
                "measurement_note": f"Atılan RR oranı %{artifact_ratio*100:.0f}. Elektrot temasını ve hareketi kontrol edip yeniden ölçün."}
    return {**_invalid(samples, ""), **common, "hrv_valid": True,
            "sdnn_ms": round(sdnn, 1), "rmssd_ms": round(rmssd, 1) if rmssd is not None else None,
            "quality": "Analiz ön kontrolleri geçti",
            "measurement_note": ("Otomatik R tepesi bulma algoritması klinik olarak doğrulanmamıştır. "
                                 "SDNN, 5 dakikalık standart kayıtlarla doğrudan karşılaştırılamaz; "
                                 "kısa kayıtlarda RMSSD daha kararlı bir göstergedir.")}
