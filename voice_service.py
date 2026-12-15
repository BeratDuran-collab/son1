"""ElevenLabs ses üretimi. Gizli anahtarlar yalnızca sunucu tarafında okunur."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
import requests
import streamlit as st

from config import secret, ELEVENLABS_VOICE_ID

FALLBACK_VOICE = "21m00Tcm4TlvDq8ikWAM"
DEFAULT_MODEL = "eleven_multilingual_v2"


def _nested_secret(name: str) -> str:
    """İsteğe bağlı [elevenlabs] TOML bölümünden tek bir alanı alır."""
    try:
        section = st.secrets.get("elevenlabs", {})
        if isinstance(section, Mapping):
            return str(section.get(name, "") or "").strip()
    except Exception:
        pass
    return ""


def _voice_value(primary: str, alias: str, nested: str, default: str = "") -> str:
    """Use this browser session's optional override first, then server Secrets."""
    session_override = ""
    try:
        key = "user_elevenlabs_api_key" if primary == "ELEVENLABS_API_KEY" else "user_elevenlabs_voice_id"
        session_override = str(st.session_state.get(key, "") or "").strip()
    except Exception:
        session_override = ""
    if session_override:
        return session_override
    return secret(primary) or secret(alias) or _nested_secret(nested) or default


def voice_config() -> dict:
    """V2'de çalışan Secrets adlarını doğrudan destekler; alternatif TOML biçimleri de kabul edilir."""
    key = _voice_value("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    voice_id = _voice_value("ELEVENLABS_VOICE_ID", "ELEVEN_LABS_VOICE_ID", "voice_id", ELEVENLABS_VOICE_ID)
    model = _voice_value("ELEVENLABS_MODEL", "ELEVEN_LABS_MODEL", "model", DEFAULT_MODEL)
    return {
        "has_key": bool(key),
        "voice_id": voice_id or FALLBACK_VOICE,
        "has_voice_id": bool(voice_id),
        "model": model,
    }


def _explain(response: requests.Response) -> str:
    try:
        body = response.json()
        detail = body.get("detail", {}) if isinstance(body, dict) else {}
    except (ValueError, TypeError):
        detail = {}
    status = detail.get("status", "") if isinstance(detail, dict) else ""
    message = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    if response.status_code == 401:
        return "ElevenLabs API anahtarı geçersiz veya yetkisiz. ELEVENLABS_API_KEY değerini kontrol edin."
    if response.status_code == 402 or status in ("payment_required", "paid_plan_required"):
        return ("ElevenLabs bu ses için hesap/plan yetkisi vermedi. Hesap kredilerini, aboneliği "
                "ve seçilen sesin API erişimini kontrol edin.")
    if response.status_code == 404 or status == "voice_not_found":
        return "Voice ID bulunamadı. ElevenLabs > Voices bölümünden Voice ID'yi yeniden kopyalayın."
    if response.status_code == 429 or "quota" in str(status).lower():
        return "ElevenLabs istek sınırına veya hesap kullanım kotasına ulaştı."
    return f"ElevenLabs HTTP {response.status_code}: {message or response.text[:180]}"


def _looks_like_mp3(data: bytes) -> bool:
    """ID3 etiketli veya ID3'siz MPEG audio frame başlangıcını tanır."""
    if data.startswith(b"ID3"):
        return True
    return any(data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0
               for i in range(min(16, max(0, len(data) - 1))))


@st.cache_data(show_spinner=False, max_entries=48, ttl=24 * 60 * 60)
def _synthesize_cached(text: str, voice_id: str, model: str, key_fingerprint: str, _api_key: str) -> bytes:
    """Cache anahtarı parmak iziyle ayrılır; underscore parametresi ham API anahtarını hash'e katmaz."""
    del key_fingerprint  # Sadece cache anahtarı olarak kullanılır.
    if not _api_key:
        raise RuntimeError("ElevenLabs API anahtarı tanımlı değil.")
    try:
        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            params={"output_format": "mp3_44100_64"},
            headers={
                "xi-api-key": _api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            json={
                "text": text[:2400],
                "model_id": model,
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.8,
                    "style": 0.2,
                    "use_speaker_boost": True,
                },
            },
            timeout=40,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"ElevenLabs sunucusuna ulaşılamadı ({type(exc).__name__}).") from exc

    if not response.ok:
        raise RuntimeError(_explain(response))
    audio = response.content or b""
    if not audio:
        raise RuntimeError("ElevenLabs boş ses verisi döndürdü.")
    content_type = str(response.headers.get("Content-Type", "")).lower()
    # ElevenLabs bazen audio/mpeg yerine application/octet-stream döndürebilir.
    # Bu nedenle Content-Type tek başına reddetme ölçütü değildir; MP3 imzası da kontrol edilir.
    if "json" in content_type or (not content_type.startswith("audio/") and not _looks_like_mp3(audio)):
        try:
            preview_obj = response.json()
            preview = str(preview_obj.get("detail", preview_obj))[:180] if isinstance(preview_obj, dict) else str(preview_obj)[:180]
        except (ValueError, TypeError):
            preview = audio[:120].decode("utf-8", errors="replace")
        raise RuntimeError("ElevenLabs ses yerine hata yanıtı döndürdü: " + preview)
    return audio


def synthesize_turkish(text: str) -> bytes:
    """Belirlenmiş ElevenLabs Voice ID ile Türkçe MP3 üretir."""
    clean_text = str(text or "").strip()
    if not clean_text:
        raise RuntimeError("Seslendirme metni boş.")
    cfg = voice_config()
    api_key = _voice_value("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY Secrets içinde tanımlı değil.")
    fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    return _synthesize_cached(clean_text, cfg["voice_id"], cfg["model"], fingerprint, _api_key=api_key)


@st.cache_resource(show_spinner=False)
def _local_whisper_model(model_size: str):
    """Optional local Turkish STT model; enabled only by an explicit project setting."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Yerel konuşma tanıma için requirements-voice-local.txt kurulmalı.") from exc
    return WhisperModel(model_size, device="cpu", compute_type="int8", cpu_threads=4, num_workers=1)


def transcribe_audio_base64(audio_base64: str, mime_type: str = "audio/webm") -> tuple[str, str]:
    """Transcribe one bounded browser recording locally; raw audio is not persisted."""
    import base64
    import tempfile
    from pathlib import Path

    enabled = secret("ZETA_LOCAL_STT", "false").lower() in ("1", "true", "yes", "on")
    if not enabled:
        return "", "Yerel ses tanıma kapalı. Tarayıcı konuşma tanıma özelliğini kullanın."
    if not isinstance(audio_base64, str) or not audio_base64:
        return "", "Ses kaydı alınamadı."
    if len(audio_base64) > 2_000_000:
        return "", "Ses kaydı güvenli boyut sınırını aştı. Daha kısa konuşun."
    try:
        raw = base64.b64decode(audio_base64, validate=True)
    except (ValueError, base64.binascii.Error):
        return "", "Ses verisi okunamadı."
    if len(raw) < 1200:
        return "", "Konuşma kaydı çok kısa veya sessiz."
    if len(raw) > 1_400_000:
        return "", "Ses kaydı çok uzun. Daha kısa bir komut deneyin."

    ext = ".webm"
    mime = str(mime_type or "").lower()
    if "wav" in mime:
        ext = ".wav"
    elif "mp4" in mime or "m4a" in mime:
        ext = ".m4a"
    elif "ogg" in mime:
        ext = ".ogg"
    model_size = secret("ZETA_LOCAL_STT_MODEL", "tiny").lower()
    if model_size not in {"tiny", "base", "small"}:
        model_size = "tiny"
    try:
        model = _local_whisper_model(model_size)
        with tempfile.NamedTemporaryFile(suffix=ext) as tmp:
            tmp.write(raw)
            tmp.flush()
            segments, _info = model.transcribe(
                tmp.name, language="tr", beam_size=3, vad_filter=True,
                condition_on_previous_text=False, no_speech_threshold=0.65,
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        text = " ".join(text.split())[:900]
        if not text:
            return "", "Konuşma seçilemedi. Biraz daha net ve kısa konuşun."
        return text, "Yerel Türkçe konuşma tanıma tamamlandı."
    except RuntimeError as exc:
        return "", str(exc)
    except Exception as exc:
        return "", f"Yerel ses çözümleme başarısız ({type(exc).__name__}). Tarayıcıdan metin girişi kullanabilirsiniz."
