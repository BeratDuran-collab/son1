"""ElevenLabs ses üretimi ve isteğe bağlı yerel Türkçe STT.

API anahtarı ve Voice ID yalnızca sunucu tarafındaki Streamlit Secrets /
ortam değişkenlerinden okunur. Kullanıcı oturumundan kimlik bilgisi alınmaz.
"""
from __future__ import annotations

import base64
import hashlib
import tempfile
from collections.abc import Mapping
from pathlib import Path

import requests
import streamlit as st

from config import secret

DEFAULT_MODEL = "eleven_multilingual_v2"
MAX_TEXT_CHARS = 2400


def _nested_secret(name: str) -> str:
    """[elevenlabs] bölümünden güvenli biçimde bir değer oku."""
    try:
        section = st.secrets.get("elevenlabs", {})
        if isinstance(section, Mapping):
            value = section.get(name, "")
            return str(value or "").strip()
    except Exception:
        pass
    return ""


def _server_secret(primary: str, alias: str = "", nested: str = "", default: str = "") -> str:
    """Yalnızca sunucu Secrets/ortam değişkeni; session_state kesinlikle kullanılmaz."""
    for key in (primary, alias):
        if key:
            value = secret(key)
            if value:
                return value
    if nested:
        value = _nested_secret(nested)
        if value:
            return value
    return default


def voice_config() -> dict:
    """Zeta'nın sunucuda tanımlı tek ElevenLabs ses ayarını döndürür."""
    api_key = _server_secret("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    voice_id = _server_secret("ELEVENLABS_VOICE_ID", "ELEVEN_LABS_VOICE_ID", "voice_id")
    model = _server_secret(
        "ELEVENLABS_MODEL", "ELEVEN_LABS_MODEL", "model", DEFAULT_MODEL
    )
    return {
        "has_key": bool(api_key),
        "voice_id": voice_id,
        "has_voice_id": bool(voice_id),
        "model": model,
    }


def _explain(response: requests.Response) -> str:
    try:
        body = response.json()
        detail = body.get("detail", {}) if isinstance(body, dict) else {}
    except (ValueError, TypeError):
        detail = {}

    if isinstance(detail, dict):
        status = str(detail.get("status", "") or "")
        message = str(detail.get("message", "") or "")
    else:
        status = ""
        message = str(detail or "")

    if response.status_code == 401:
        return "ElevenLabs API anahtarı geçersiz veya yetkisiz. Sunucu Secrets ayarını kontrol edin."
    if response.status_code == 403:
        return "ElevenLabs bu işlem veya ses için erişim izni vermedi. Hesap ve ses erişimini kontrol edin."
    if response.status_code == 402 or status in ("payment_required", "paid_plan_required"):
        return "ElevenLabs hesap kredisi, abonelik veya seçilen sesin erişim yetkisi yetersiz."
    if response.status_code == 404 or status == "voice_not_found":
        return "Sunucuda tanımlı ELEVENLABS_VOICE_ID bulunamadı. ElevenLabs'teki sesin Voice ID değerini kontrol edin."
    if response.status_code == 422:
        return f"ElevenLabs isteği geçersiz (422): {message or 'Model veya ses ayarlarını kontrol edin.'}"
    if response.status_code == 429 or "quota" in status.lower():
        return "ElevenLabs istek sınırına veya hesap kullanım kotasına ulaşıldı."
    return f"ElevenLabs HTTP {response.status_code}: {message or response.text[:180]}"


def _looks_like_mp3(data: bytes) -> bool:
    if data.startswith(b"ID3"):
        return True
    return any(
        data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0
        for i in range(min(16, max(0, len(data) - 1)))
    )


@st.cache_data(show_spinner=False, max_entries=48, ttl=60 * 60)
def _synthesize_cached(
    text: str,
    voice_id: str,
    model: str,
    key_fingerprint: str,
    _api_key: str,
) -> bytes:
    """Üretilen MP3'ü önbelleğe al; ham API anahtarı hiçbir zaman cache anahtarı olmaz."""
    del key_fingerprint  # Parametre, Streamlit cache anahtarına dahil edilir.
    if not _api_key:
        raise RuntimeError("ElevenLabs API anahtarı sunucu Secrets içinde tanımlı değil.")
    if not voice_id:
        raise RuntimeError("ElevenLabs Voice ID sunucu Secrets içinde tanımlı değil.")

    try:
        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            params={"output_format": "mp3_44100_128"},
            headers={
                "xi-api-key": _api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            json={
                "text": text[:MAX_TEXT_CHARS],
                "model_id": model,
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.8,
                    "style": 0.2,
                    "use_speaker_boost": True,
                },
            },
            timeout=(10, 45),
        )
    except requests.RequestException as exc:
        raise RuntimeError(
            f"ElevenLabs sunucusuna ulaşılamadı ({type(exc).__name__})."
        ) from exc

    if not response.ok:
        raise RuntimeError(_explain(response))

    audio = response.content or b""
    if not audio:
        raise RuntimeError("ElevenLabs boş ses verisi döndürdü.")

    content_type = str(response.headers.get("Content-Type", "")).lower()
    if "json" in content_type or (
        not content_type.startswith("audio/") and not _looks_like_mp3(audio)
    ):
        try:
            payload = response.json()
            preview = str(payload.get("detail", payload))[:180] if isinstance(payload, dict) else str(payload)[:180]
        except (ValueError, TypeError):
            preview = audio[:120].decode("utf-8", errors="replace")
        raise RuntimeError("ElevenLabs ses yerine hata yanıtı döndürdü: " + preview)

    return audio


def synthesize_turkish(text: str) -> bytes:
    """Sunucuda tanımlanmış sabit ElevenLabs sesiyle Türkçe MP3 üret."""
    clean_text = " ".join(str(text or "").split())
    if not clean_text:
        raise RuntimeError("Seslendirme metni boş.")
    if len(clean_text) > MAX_TEXT_CHARS:
        clean_text = clean_text[:MAX_TEXT_CHARS]

    cfg = voice_config()
    api_key = _server_secret("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY Streamlit Secrets içinde tanımlı değil.")
    if not cfg["voice_id"]:
        raise RuntimeError("ELEVENLABS_VOICE_ID Streamlit Secrets içinde tanımlı değil.")

    fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    return _synthesize_cached(
        clean_text, cfg["voice_id"], cfg["model"], fingerprint, _api_key=api_key
    )


@st.cache_resource(show_spinner=False)
def _local_whisper_model(model_size: str):
    """Yalnızca ZETA_LOCAL_STT=true ise yüklenen yerel Türkçe STT modeli."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Yerel konuşma tanıma için faster-whisper kurulmalı."
        ) from exc
    return WhisperModel(
        model_size, device="cpu", compute_type="int8", cpu_threads=4, num_workers=1
    )


def transcribe_audio_base64(
    audio_base64: str, mime_type: str = "audio/webm"
) -> tuple[str, str]:
    """Tarayıcı kaydını yerelde çözer; ham ses dosyası kalıcı olarak saklanmaz."""
    enabled = secret("ZETA_LOCAL_STT", "false").lower() in ("1", "true", "yes", "on")
    if not enabled:
        return "", "Yerel ses tanıma kapalı. Tarayıcı konuşma tanıma özelliğini kullanın."
    if not isinstance(audio_base64, str) or not audio_base64.strip():
        return "", "Ses kaydı alınamadı."

    # Bazı istemciler yalnızca base64, bazıları data:...;base64,.... gönderir.
    encoded = audio_base64.strip()
    if encoded.startswith("data:") and "," in encoded:
        encoded = encoded.split(",", 1)[1]
    if len(encoded) > 2_000_000:
        return "", "Ses kaydı güvenli boyut sınırını aştı. Daha kısa konuşun."

    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, base64.binascii.Error):
        return "", "Ses verisi okunamadı."
    if len(raw) < 1200:
        return "", "Konuşma kaydı çok kısa veya sessiz."
    if len(raw) > 1_400_000:
        return "", "Ses kaydı çok uzun. Daha kısa bir komut deneyin."

    mime = str(mime_type or "").lower()
    if "wav" in mime:
        ext = ".wav"
    elif "mp4" in mime or "m4a" in mime:
        ext = ".m4a"
    elif "ogg" in mime:
        ext = ".ogg"
    else:
        ext = ".webm"

    model_size = secret("ZETA_LOCAL_STT_MODEL", "tiny").lower()
    if model_size not in {"tiny", "base", "small"}:
        model_size = "tiny"

    try:
        model = _local_whisper_model(model_size)
        with tempfile.NamedTemporaryFile(suffix=ext) as tmp:
            tmp.write(raw)
            tmp.flush()
            segments, _info = model.transcribe(
                tmp.name,
                language="tr",
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
                no_speech_threshold=0.65,
            )
            transcript = " ".join(
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            ).strip()

        transcript = " ".join(transcript.split())[:900]
        if not transcript:
            return "", "Konuşma seçilemedi. Biraz daha net ve kısa konuşun."
        return transcript, "Yerel Türkçe konuşma tanıma tamamlandı."
    except RuntimeError as exc:
        return "", str(exc)
    except Exception as exc:
        return (
            "",
            f"Yerel ses çözümleme başarısız ({type(exc).__name__}). "
            "Tarayıcıdan metin girişi kullanabilirsiniz.",
        )
