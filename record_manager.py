
from __future__ import annotations

import math
from bisect import bisect_left
import re
import uuid
from datetime import datetime, timezone
from typing import Any

import streamlit as st

from database import RECORD_KEY
from recommendations import recommend

_DIGIT_WORDS = {
    "0": "sıfır", "1": "bir", "2": "iki", "3": "üç", "4": "dört",
    "5": "beş", "6": "altı", "7": "yedi", "8": "sekiz", "9": "dokuz",
}
_VOWELS = "aeıioöuü"
_HARMONY = {
    "a": "ı", "ı": "ı", "e": "i", "i": "i",
    "o": "u", "u": "u", "ö": "ü", "ü": "ü"
}
MAX_STORED_SIGNAL_POINTS = 20_000


def tr_accusative(name: str) -> str:
    """Türkçe belirtme hâli: Ali'yi, Ayşe'yi, Grup 1'i."""
    name = (name or "").strip()

    if not name:
        return "Ölçümü"

    spoken = name.rstrip(" .")

    if not spoken:
        return "Ölçümü"

    last = spoken[-1]

    if last.isdigit():
        spoken = _DIGIT_WORDS[last]

    low = spoken.lower().replace("i̇", "i")
    vowel = next(
        (char for char in reversed(low) if char in _VOWELS),
        "i"
    )

    suffix = _HARMONY[vowel]
    ends_vowel = low[-1] in _VOWELS

    return f"{name}'{'y' if ends_vowel else ''}{suffix}"


def next_default_name(name: str, seq: int) -> str:
    """Varsayılan Grup N adını artırır; özel adı korur."""
    if (
        re.fullmatch(r"\s*Grup\s*\d+\s*", name or "", flags=re.I)
        or not (name or "").strip()
    ):
        return f"Grup {seq}"

    return name


def _finite_float(value: Any) -> float | None:
    """Değeri sonlu bir float sayısına dönüştürür."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    return number if math.isfinite(number) else None


def _safe_bool(value: Any, default: bool = False) -> bool:
    """Dizi veya belirsiz değerlerde güvenli boolean kontrolü."""
    if value is None:
        return default

    try:
        if hasattr(value, "size") and getattr(value, "size", 1) != 1:
            return default

        return bool(value)
    except (TypeError, ValueError):
        return default


def _safe_length(value: Any) -> int:
    """Liste veya NumPy dizisinin uzunluğunu güvenli döndürür."""
    if value is None:
        return 0

    try:
        return len(value)
    except (TypeError, ValueError):
        return 0


def _compact_signal(
    samples: Any,
    max_points: int = MAX_STORED_SIGNAL_POINTS,
) -> tuple[list[float], int, int]:
    """EKG sinyalini sınırlı boyutta saklar."""
    if samples is None:
        return [], 1, 0

    if hasattr(samples, "tolist"):
        try:
            samples = samples.tolist()
        except (TypeError, ValueError):
            return [], 1, 0

    try:
        values = [float(value) for value in samples]
    except (TypeError, ValueError, OverflowError):
        return [], 1, 0

    original_count = len(values)
    if not original_count:
        return [], 1, 0

    # Geçersiz ADC örneklerini silmek yerine komşu geçerli örneklerden
    # enterpole et; böylece zaman indeksleri ve yeşil işaretli aralık kaymaz.
    invalid_indices = [i for i, value in enumerate(values) if not math.isfinite(value)]
    if invalid_indices:
        valid = [(i, value) for i, value in enumerate(values) if math.isfinite(value)]
        if not valid:
            return [], 1, 0
        valid_x = [item[0] for item in valid]
        valid_y = [item[1] for item in valid]
        for index in invalid_indices:
            right = bisect_left(valid_x, index)
            if right <= 0:
                values[index] = valid_y[0]
            elif right >= len(valid_x):
                values[index] = valid_y[-1]
            elif valid_x[right] == index:
                values[index] = valid_y[right]
            else:
                left = right - 1
                span = valid_x[right] - valid_x[left]
                fraction = (index - valid_x[left]) / span if span else 0.0
                values[index] = valid_y[left] + fraction * (valid_y[right] - valid_y[left])

    if original_count == 0:
        return [], 1, 0

    try:
        limit = max(2, int(max_points))
    except (TypeError, ValueError, OverflowError):
        limit = MAX_STORED_SIGNAL_POINTS

    stride = max(1, math.ceil(original_count / limit))
    compact = values[::stride]

    if compact and compact[-1] != values[-1]:
        compact.append(values[-1])

    return (
        [round(value, 5) for value in compact],
        stride,
        original_count
    )


def complete_measurement(
    name: str,
    metrics: dict,
    stimulus: str,
    *,
    raw_samples: Any = None,
    fs: float | None = None,
    self_report: dict | None = None,
    frequency_experiment: dict | None = None,
    physiological_change: dict | None = None,
) -> dict:
    """Metrikleri ve geçmiş raporda çizilecek EKG örneklerini kaydeder."""

    if not isinstance(metrics, dict):
        raise TypeError("metrics bir sözlük olmalıdır.")

    valid = _safe_bool(metrics.get("is_valid"))
    reco = recommend(metrics) if valid else None

    seq = int(st.session_state.get("record_seq", 1))
    now = datetime.now(timezone.utc).astimezone().isoformat(
        timespec="seconds"
    )

    # NumPy dizilerinde 'or []' kullanılmaz.
    peaks = metrics.get("peaks")
    peak_count = _safe_length(peaks)

    quality = metrics.get("quality")

    if quality is None:
        quality = "Belirtilmedi"

    cfg = st.session_state.get("cfg")

    if not isinstance(cfg, dict):
        cfg = {}

    record = {
        "Kayıt ID": uuid.uuid4().hex,
        "Sıra": seq,
        RECORD_KEY: str(name or "").strip() or f"Grup {seq}",
        "Uyaran": str(stimulus or ""),
        "Ölçüm Geçerliliği": (
            "Geçerli" if valid else "Geçersiz"
        ),
        "BPM": (
            _finite_float(metrics.get("bpm"))
            if valid else None
        ),
        "SDNN (ms)": (
            _finite_float(metrics.get("sdnn_ms"))
            if valid else None
        ),
        "RMSSD (ms)": (
            _finite_float(metrics.get("rmssd_ms"))
            if valid else None
        ),
        "Durum Etiketi": getattr(reco, "label", None) if reco else None,
        "Önerilen Frekans (Hz)": getattr(reco, "hz", None) if reco else None,
        "Sinyal Kalitesi": str(quality)[:100],
        "R Tepe Sayısı": peak_count,
        "Kayıt Süresi (sn)": _finite_float(
            metrics.get("duration_s")
        ),
        "Kayıt Zamanı": now,
        "Bilimsel Not": str(
            metrics.get("measurement_note", "")
        )[:1000],
        "Sentetik": _safe_bool(cfg.get("test_mode", False)),
    }

    # EKG ham verisini kaydet. Sıkıştırma yapılırsa örnek indeksleri de
    # aynı stride ile ölçeklenerek rapor grafiğinde doğru zamana oturtulur.
    signal, stride, original_count = _compact_signal(raw_samples)
    source_fs = _finite_float(fs)

    if (
        len(signal) > 0
        and source_fs is not None
        and source_fs > 0
    ):
        stored_fs = source_fs / stride

        record.update({
            "EKG Örnekleri": signal,
            "EKG Örnekleme Hz": round(stored_fs, 6),
            "Orijinal Örnekleme Hz": round(source_fs, 6),
            "Orijinal Örnek Sayısı": original_count,
            "EKG Kayıt Stride": stride,
            "EKG Saklanan Örnek Sayısı": len(signal),
        })

    # Canlı analizde bulunan fizyolojik değişim bölgesini rapora da taşı.
    change = physiological_change if isinstance(physiological_change, dict) else {}
    change_detected = _safe_bool(change.get("detected"))
    record["Fizyolojik Değişim Değerlendirildi"] = bool(change)
    record["Fizyolojik Değişim Algılandı"] = change_detected
    if change_detected and source_fs and source_fs > 0:
        start_raw = _finite_float(change.get("start_index"))
        end_raw = _finite_float(change.get("end_index"))
        if start_raw is not None and end_raw is not None and end_raw > start_raw:
            safe_stride = max(1, int(stride))
            start_stored = max(0, int(start_raw // safe_stride))
            end_stored = min(max(0, len(signal) - 1), int(end_raw // safe_stride))
            if end_stored > start_stored:
                record.update({
                    "Fizyolojik Değişim Başlangıç İndeksi": start_stored,
                    "Fizyolojik Değişim Bitiş İndeksi": end_stored,
                    "Fizyolojik Değişim Başlangıç (sn)": round(start_raw / source_fs, 3),
                    "Fizyolojik Değişim Bitiş (sn)": round(end_raw / source_fs, 3),
                })
        for source_key, target_key in (
            ("baseline_bpm", "Değişim Önceki BPM"),
            ("current_bpm", "Değişim Güncel BPM"),
            ("change_percent", "Değişim Yüzde"),
            ("threshold_ms", "Değişim Eşiği (ms)"),
        ):
            value = _finite_float(change.get(source_key))
            if value is not None:
                record[target_key] = round(value, 2)
        record["Değişim Yönü"] = str(change.get("direction") or "")[:30]
        record["Değişim Notu"] = str(change.get("reason") or "")[:300]

    # Katılımcının duygu bildirimi.
    report = (
        self_report
        if isinstance(self_report, dict)
        else {}
    )

    report_text = report.get("text")
    report_text = (
        str(report_text).strip()
        if report_text is not None
        else ""
    )

    report_result = report.get("result")

    if not isinstance(report_result, dict):
        report_result = {}

    if report_text:
        record["Katılımcı Duygu Bildirimi"] = report_text[:1200]

    if report_result.get("status") == "ok":
        record["Duygu Kategorisi"] = str(
            report_result.get("label") or ""
        )[:100]

        report_hz = _finite_float(
            report_result.get("hz")
        )

        if report_hz is not None:
            record["Duyguya Göre Deneysel Frekans (Hz)"] = int(
                report_hz
            )

    # Frekans laboratuvarı deney bilgileri.
    experiment = (
        frequency_experiment
        if isinstance(frequency_experiment, dict)
        else {}
    )

    experiment_hz = _finite_float(
        experiment.get("hz")
    )

    session_id = experiment.get("session_id")

    if (
        session_id
        and experiment_hz is not None
        and experiment_hz > 0
    ):
        record.update({
            "Frekans Deney Oturum ID": str(session_id)[:64],
            "Frekans Deney Kategorisi": str(
                experiment.get("label") or ""
            )[:100],
            "Deneysel Frekans (Hz)": int(experiment_hz),
            "Deney Aşaması": str(
                experiment.get("phase") or "Öncesi"
            )[:30],
        })

    # Kaydı oturuma ekle.
    records = st.session_state.get("subject_records")

    if not isinstance(records, list):
        records = []
        st.session_state.subject_records = records

    records.append(record)
    st.session_state.record_seq = seq + 1

    return record


def reset_records() -> None:
    """Başarılı bulut silme işleminden sonra arşivi ve yerel bekleyen kopyayı sıfırlar."""
    st.session_state.subject_records = []
    st.session_state.record_seq = 1
    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
    st.session_state.last_packet_fingerprint = None
    st.session_state.frequency_lab_experiment = None
    st.session_state.frequency_lab_phase = "Öncesi"
    st.session_state["records_sync_pending"] = False
    st.session_state["subject_records_loaded"] = True
    st.session_state["subject_records_load_failed"] = False
    st.session_state.pop("subject_records_retry_at", None)
    st.session_state.pop("records_save_retry_at", None)

    user = st.session_state.get("auth_user") or {}
    uid = str(user.get("uid") or "")
    pending_map = st.session_state.get("pending_subject_records_by_uid")
    if uid and isinstance(pending_map, dict):
        pending_map.pop(uid, None)
