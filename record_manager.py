from __future__ import annotations
import re
from datetime import datetime
import streamlit as st
from database import RECORD_KEY
from recommendations import recommend

_DIGIT_WORDS = {"0": "sıfır", "1": "bir", "2": "iki", "3": "üç", "4": "dört", "5": "beş", "6": "altı",
                "7": "yedi", "8": "sekiz", "9": "dokuz"}
_VOWELS = "aeıioöuü"
_HARMONY = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}


def tr_accusative(name: str) -> str:
    """Türkçe belirtme hâli: Ali'yi, Ayşe'yi, Mehmet'i, Grup 1'i, Grup 2'yi, Grup 3'ü."""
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
    """Varsayılan 'Grup N' adı otomatik artar; kullanıcının yazdığı özel ad korunur."""
    return f"Grup {seq}" if re.fullmatch(r"\s*Grup\s*\d+\s*", name or "", flags=re.I) or not (name or "").strip() else name


def complete_measurement(name: str, metrics: dict, stimulus: str) -> dict:
    valid = bool(metrics.get("is_valid"))
    reco = recommend(metrics)
    seq = int(st.session_state.get("record_seq", 1))
    record = {
        "Sıra": seq, RECORD_KEY: name.strip() or f"Grup {seq}", "Uyaran": stimulus,
        "Ölçüm Geçerliliği": "Geçerli" if valid else "Geçersiz",
        "BPM": metrics.get("bpm") if valid else None,
        "SDNN (ms)": metrics.get("sdnn_ms") if valid else None,
        "RMSSD (ms)": metrics.get("rmssd_ms") if valid else None,
        "Durum Etiketi": reco.label if reco else None,
        "Önerilen Frekans (Hz)": reco.hz if reco else None,
        "Sinyal Kalitesi": metrics.get("quality"),
        "R Tepe Sayısı": int(len(metrics.get("peaks", []))),
        "Kayıt Süresi (sn)": metrics.get("duration_s"),
        "Kayıt Zamanı": datetime.now().isoformat(timespec="seconds"),
        "Bilimsel Not": metrics.get("measurement_note", ""),
    }
    st.session_state.setdefault("subject_records", []).append(record)
    st.session_state.record_seq = seq + 1
    return record


def reset_records():
    st.session_state.subject_records = []
    st.session_state.record_seq = 1
    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
