from __future__ import annotations

import os
import streamlit as st

PROJECT_TITLE = "Spektral Nabız"
PROJECT_TAG = "TÜBİTAK 2204-A"
PROJECT_ONE_LINE_DESC = (
    "ESP32 ve EKG ile ölçülen kalp sinyalinden nabız ve kalp hızı değişkenliğini analiz eden; "
    "kişiye özel ses frekansı ve günlük yaşam önerileri sunan, sesli asistan Zeta ile yönetilen araştırma platformu."
)

FIREBASE_DB_URL = (
    "https://spektral-nabiz-default-rtdb.europe-west1.firebasedatabase.app"
)
DEFAULT_GROUP_ID = "grup1"
DEFAULT_RECORD_NAME = "Grup 1"
STALE_DATA_SECONDS = 15
BUFFER_SECONDS = 90
PLOT_SECONDS = 10

# ElevenLabs Voice ID burada sabit yazılmaz. Streamlit Secrets'taki
# ELEVENLABS_VOICE_ID kullanılır; böylece kullanıcı arayüzüne taşınmaz.


def _secret_value(name: str):
    """Önce Streamlit Secrets, sonra aynı isimli ortam değişkenini oku."""
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None

    if value is None or value == "" or value == []:
        value = os.environ.get(name)
    return value


def secret(name: str, default: str = "") -> str:
    """Gizli değeri sunucu tarafında oku; değerini loglama veya arayüze taşıma."""
    value = _secret_value(name)
    if value is None:
        return default

    if isinstance(value, (dict, list, tuple, set)):
        return default

    normalized = str(value).strip().strip("'\\\"").strip()
    if not normalized or normalized.upper().startswith(("YOUR_", "GENERATE_")):
        return default
    return normalized


def secret_list(name: str) -> list[str]:
    """TOML dizisini veya virgülle ayrılmış metni normalize et."""
    value = _secret_value(name) or []
    if isinstance(value, str):
        values = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        values = value
    else:
        values = []
    return [str(item).strip().lower() for item in values if str(item).strip()]
