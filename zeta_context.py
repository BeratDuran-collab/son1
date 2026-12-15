"""Birleşik, mahremiyet-korumalı EKG analiz bağlamı."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping


def build_analysis_context(analysis: Mapping[str, Any] | None) -> dict[str, Any]:
    """Dosya/canlı analiz özetini Zeta ve arayüz için standart sözlüğe dönüştürür."""
    source = dict(analysis or {})
    return {
        "source": source.get("source", "Bilinmiyor"),
        "timestamp": source.get("timestamp") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "user_uid": source.get("user_uid"),
        "is_valid": bool(source.get("is_valid")),
        "signal_status": source.get("signal_status", "Bilinmiyor"),
        "bpm": source.get("bpm"),
        "sdnn_ms": source.get("sdnn_ms"),
        "rmssd_ms": source.get("rmssd_ms"),
        "hrv_valid": bool(source.get("hrv_valid")),
        "duration_s": source.get("duration_s"),
        "quality": source.get("quality"),
        "rhythm_note": source.get("rhythm_note") or source.get("measurement_note"),
        "recommendation_key": source.get("recommendation_key"),
        "recommendation": source.get("recommendation"),
        "recommended_hz": source.get("recommended_hz"),
        "emotion": source.get("emotion"),
        "synthetic": bool(source.get("synthetic")),
        "frequency_analysis": source.get("frequency_analysis"),
    }


def build_session_context(state: Mapping[str, Any] | None) -> str:
    """Aktif analiz özetini Zeta'ya aktarır; ham sinyal ve hesap kimliği aktarılmaz."""
    state = state or {}
    analysis = state.get("zeta_analysis_context") or state.get("zeta_active_analysis")
    if not isinstance(analysis, dict):
        return "Aktif oturumda paylaşılabilir bir EKG analiz özeti bulunmuyor."
    a = build_analysis_context(analysis)
    parts = ["AKTİF OTURUM ANALİZ ÖZETİ (yalnızca türetilmiş veriler; ham sinyal değil):"]
    parts.append(f"Kaynak: {str(a['source'])[:100]}.")
    parts.append(f"Zaman: {str(a['timestamp'])[:80]}.")
    parts.append(f"Bağlantı/sinyal durumu: {str(a['signal_status'])[:160]}.")
    if a["is_valid"] and a["bpm"] is not None:
        parts.append(f"BPM: {float(a['bpm']):.1f}.")
        parts.append(f"SDNN: {float(a['sdnn_ms']):.1f} ms." if a["hrv_valid"] and a["sdnn_ms"] is not None else "SDNN: N/A (HRV kalite koşulu sağlanmadı).")
        parts.append(f"RMSSD: {float(a['rmssd_ms']):.1f} ms." if a["hrv_valid"] and a["rmssd_ms"] is not None else "RMSSD: N/A (HRV kalite koşulu sağlanmadı).")
        if a["duration_s"] is not None:
            parts.append(f"Analiz süresi: {float(a['duration_s']):.1f} saniye.")
        parts.append(f"Sinyal kalite notu: {str(a['quality'] or 'N/A')[:200]}.")
        if a["rhythm_note"]:
            parts.append(f"Ritim/sinyal notu: {str(a['rhythm_note'])[:200]}.")
        if a["recommendation"]:
            parts.append(f"Fizyolojik kural kategorisi: {str(a['recommendation'])[:120]}.")
        if a["recommended_hz"] is not None:
            parts.append(f"Deneysel frekans önerisi: {a['recommended_hz']} Hz.")
        if a["frequency_analysis"]:
            parts.append(f"Frekans analizi: {str(a['frequency_analysis'])[:300]}.")
        emotion = a["emotion"]
        if isinstance(emotion, dict):
            parts.append(f"Duygu/fizyolojik sınıflandırma: {emotion.get('label') or 'Sınıflandırılamadı'}; yöntem: {emotion.get('method')}; güven: {emotion.get('confidence') if emotion.get('confidence') is not None else 'raporlanmadı'} ({emotion.get('confidence_kind') or 'yok'}); not: {emotion.get('note', '')}.")
    else:
        parts.append("Geçerli bir ölçüm bulunmuyor; bütün metrikler N/A kabul edilmelidir.")
        parts.append(f"Ön kontrol: {str(a['quality'] or 'N/A')[:200]}.")
    if a["synthetic"]:
        parts.append("UYARI: Bu kayıt sentetik test sinyalidir; gerçek sensör ölçümü değildir.")
    parts.append("Yalnızca mevcut veriye dayan; eksik metrikleri tahmin etme. EKG/HRV tek başına öznel duyguyu kanıtlamaz; bu bir tıbbi tanı değildir.")
    return "\n".join(parts)


def should_attach_context(question: str) -> bool:
    """Eski çağıranlar için konu sezgisi; Zeta sohbeti artık her yanıtta bağlamı ekler."""
    import re
    return bool(re.search(r"\b(ekg|ecg|analiz|ölçüm|nabız|bpm|hrv|sdnn|rmssd|ritim|az önce|son ölçüm|son analiz|verim|sinyal)\b", question or "", re.I))
