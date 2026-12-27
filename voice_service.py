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
# Hesapta doğrulanan, ElevenLabs Voice Library'deki hazır Türkçe erkek sesi.
# Kullanıcı kendi ELEVENLABS_VOICE_ID değerini tanımladıysa o değer önceliklidir.
DEFAULT_VOICE_ID = "WxzalgG0j2cVO7dNY5bf"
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
    """Zeta'nın sunucuda tanımlı ElevenLabs ses ayarını döndürür."""
    api_key = _server_secret("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    voice_id = _server_secret(
        "ELEVENLABS_VOICE_ID",
        "ELEVEN_LABS_VOICE_ID",
        "voice_id",
        DEFAULT_VOICE_ID,
    )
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
        reason = message or status or "API anahtarı, özellik veya ses erişim izni"
        return f"ElevenLabs erişimi reddetti (403): {reason[:180]}"
    if response.status_code == 402 or status in ("payment_required", "paid_plan_required"):
        reason = message or status or "plan veya kredi gereksinimi"
        return f"ElevenLabs hesap/abonelik yetkisi yetersiz (402): {reason[:180]}"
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
    """Aynı mikrofon akışından alınan kaydı ElevenLabs Scribe ile Türkçe çözer."""
    if not isinstance(audio_base64, str) or not audio_base64.strip():
        return "", "Ses kaydı alınamadı."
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
    api_key = _server_secret("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY", "api_key")
    if not api_key:
        return "", "Konuşma tanıma için ELEVENLABS_API_KEY sunucu Secrets içinde bulunamadı."
    mime = str(mime_type or "audio/webm").split(";", 1)[0].strip().lower()
    extensions = {"audio/webm":".webm","audio/mp4":".mp4","audio/mpeg":".mp3","audio/wav":".wav","audio/ogg":".ogg"}
    ext = extensions.get(mime, ".webm")
    try:
        response = requests.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": api_key},
            data={"model_id":"scribe_v1","language_code":"tur","tag_audio_events":"false","diarize":"false"},
            files={"file":(f"zeta-command{ext}",raw,mime)},
            timeout=(10,60),
        )
    except requests.RequestException as exc:
        return "", f"ElevenLabs konuşma tanıma sunucusuna ulaşılamadı ({type(exc).__name__})."
    if not response.ok:
        try:
            payload = response.json()
            detail = payload.get("detail", payload) if isinstance(payload, dict) else payload
            if isinstance(detail, dict):
                status = str(detail.get("status","") or "")
                message = str(detail.get("message","") or "")
            else:
                status, message = "", str(detail)
        except (ValueError, TypeError):
            status, message = "", response.text[:180]
        if response.status_code in (401,403):
            return "", "ElevenLabs konuşma tanıma izni yok. API anahtarında Sesten Metne erişimini açın."
        if response.status_code == 402 or status in ("payment_required","paid_plan_required"):
            return "", "ElevenLabs konuşma tanıma plan veya kredi gereksinimi karşılanmıyor."
        if response.status_code == 422:
            return "", f"Ses biçimi veya konuşma tanıma isteği desteklenmiyor: {message[:180]}"
        if response.status_code == 429:
            return "", "ElevenLabs konuşma tanıma istek sınırına ulaşıldı."
        return "", f"ElevenLabs konuşma tanıma HTTP {response.status_code}: {message[:180]}"
    try:
        payload = response.json()
    except ValueError:
        return "", "ElevenLabs geçerli bir metin yanıtı döndürmedi."
    transcript = " ".join(str(payload.get("text","") or "").split())[:900]
    if not transcript:
        return "", "Konuşma seçilemedi. Biraz daha net ve kısa konuşun."
    return transcript, "ElevenLabs Türkçe konuşma tanıma tamamlandı."
