from __future__ import annotations

import math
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
_HARMONY = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
MAX_STORED_SIGNAL_POINTS = 12_000


def tr_accusative(name: str) -> str:
    """Türkçe belirtme hâli: Ali'yi, Ayşe'yi, Mehmet'i, Grup 1'i, Grup 2'yi."""
    name = (name or "").strip()
    if not name:
        return "Ölçümü"
    spoken = name.rstrip(" .")
    last = spoken[-1]
    if last.isdigit():
        spoken = _DIGIT_WORDS[last]
    low = spoken.lower().replace("i̇", "i")
    vowel = next((c for c in reversed(low) if c in _VOWELS), "i")
    suffix = _HARMONY[vowel]
    ends_vowel = low[-1] in _VOWELS
    return f"{name}'{'y' if ends_vowel else ''}{suffix}"


def next_default_name(name: str, seq: int) -> str:
    """Varsayılan Grup N adı otomatik artar; özel ad korunur."""
    return f"Grup {seq}" if re.fullmatch(r"\s*Grup\s*\d+\s*", name or "", flags=re.I) or not (name or "").strip() else name


def _finite_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _compact_signal(samples: Any, max_points: int = MAX_STORED_SIGNAL_POINTS) -> tuple[list[float], int, int]:
    """Ham sinyali Firebase için sınırlı boyutta saklar; zaman ölçeğini korur.

    Returns (samples, stride, original_sample_count). Kayıt edilen örneklerin gerçek
    örnekleme hızı, kaynak fs / stride olarak ayrıca saklanır.
    """
    if samples is None:
        return [], 1, 0

    if hasattr(samples, "tolist"):
        samples = samples.tolist()

    try:
        values = [float(value) for value in samples]
    except (TypeError, ValueError, OverflowError):
        return [], 1, 0

    values = [value for value in values if math.isfinite(value)]
    original_count = len(values)
    if not original_count:
        return [], 1, 0

    stride = max(1, math.ceil(original_count / max_points))
    compact = values[::stride]
    if compact and original_count > 1 and compact[-1] != values[-1]:
        compact.append(values[-1])
    return [round(value, 4) for value in compact], stride, original_count


def complete_measurement(
    name: str,
    metrics: dict,
    stimulus: str,
    *,
    raw_samples: Any = None,
    fs: float | None = None,
    self_report: dict | None = None,
    frequency_experiment: dict | None = None,
) -> dict:
    """Ölçüm özetini ve grafik için sınırlı EKG dalga örneklerini kayda ekler.

    Eski çağrılarla uyumludur: ek veriler verilmezse yalnızca metrik kaydı oluşturur.
    """
    valid = bool(metrics.get("is_valid"))
    reco = recommend(metrics)
    seq = int(st.session_state.get("record_seq", 1))
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    record = {
        "Kayıt ID": uuid.uuid4().hex,
        "Sıra": seq,
        RECORD_KEY: name.strip() or f"Grup {seq}",
        "Uyaran": stimulus,
        "Ölçüm Geçerliliği": "Geçerli" if valid else "Geçersiz",
        "BPM": _finite_float(metrics.get("bpm")) if valid else None,
        "SDNN (ms)": _finite_float(metrics.get("sdnn_ms")) if valid else None,
        "RMSSD (ms)": _finite_float(metrics.get("rmssd_ms")) if valid else None,
        "Durum Etiketi": reco.label if reco else None,
        "Önerilen Frekans (Hz)": reco.hz if reco else None,
        "Sinyal Kalitesi": str(metrics.get("quality") or "Belirtilmedi"),
        "R Tepe Sayısı": int(len(metrics.get("peaks"))) if metrics.get("peaks") is not None else 0,
        "Kayıt Süresi (sn)": _finite_float(metrics.get("duration_s")),
        "Kayıt Zamanı": now,
        "Bilimsel Not": str(metrics.get("measurement_note", ""))[:1000],
        "Sentetik": bool(st.session_state.get("cfg", {}).get("test_mode", False)),
    }

    # Ham EKG grafiği için sinyal; JSON yükünü sınırlamak için en fazla 12.000 nokta.
    signal, stride, original_count = _compact_signal(raw_samples)
    if signal:
        try:
            source_fs = float(fs or 0)
        except (TypeError, ValueError):
            source_fs = 0.0
        record.update({
            "EKG Örnekleri": signal,
            "EKG Örnekleme Hz": (source_fs / stride) if source_fs > 0 else None,
            "Orijinal Örnekleme Hz": source_fs if source_fs > 0 else None,
            "Orijinal Örnek Sayısı": original_count,
            "EKG Kayıt Stride": stride,
        })

    report = self_report if isinstance(self_report, dict) else {}
    report_text = str(report.get("text") or "").strip()
    report_result = report.get("result") if isinstance(report.get("result"), dict) else {}
    if report_text:
        record["Katılımcı Duygu Bildirimi"] = report_text[:1200]
    if report_result.get("status") == "ok":
        record["Duygu Kategorisi"] = str(report_result.get("label") or "")[:100]
        try:
            record["Duyguya Göre Deneysel Frekans (Hz)"] = int(report_result.get("hz"))
        except (TypeError, ValueError):
            pass

    experiment = frequency_experiment if isinstance(frequency_experiment, dict) else {}
    if experiment.get("session_id") and experiment.get("hz"):
        record.update({
            "Frekans Deney Oturum ID": str(experiment.get("session_id"))[:64],
            "Frekans Deney Kategorisi": str(experiment.get("label") or "")[:100],
            "Deneysel Frekans (Hz)": int(experiment["hz"]),
            "Deney Aşaması": str(experiment.get("phase") or "Öncesi")[:30],
        })

    st.session_state.setdefault("subject_records", []).append(record)
    st.session_state.record_seq = seq + 1
    return record


def reset_records():
    st.session_state.subject_records = []
    st.session_state.record_seq = 1
    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
    st.session_state.last_packet_fingerprint = None
    st.session_state.frequency_lab_experiment = None
    st.session_state.frequency_lab_phase = "Öncesi"
