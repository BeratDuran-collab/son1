from __future__ import annotations
import os
import streamlit as st

PROJECT_TITLE = "Spektral Nabız"
PROJECT_TAG = "TÜBİTAK 2204-A"
PROJECT_ONE_LINE_DESC = ("ESP32 ve EKG ile ölçülen kalp sinyalinden nabız ve kalp hızı değişkenliğini analiz eden; "
                         "kişiye özel ses frekansı ve günlük yaşam önerileri sunan, sesli asistan Zeta ile yönetilen araştırma platformu.")
FIREBASE_DB_URL = "https://spektral-nabiz-default-rtdb.europe-west1.firebasedatabase.app"
DEFAULT_GROUP_ID = "grup1"          # ESP32'nin yazdığı Firebase yolu (veri hattı)
DEFAULT_RECORD_NAME = "Grup 1"      # raporlarda görünen ad
STALE_DATA_SECONDS = 15
BUFFER_SECONDS = 90                 # canlı tampon süresi (HRV için >= 60 sn gerekir)
PLOT_SECONDS = 10                   # grafikte gösterilen son saniye sayısı
ELEVENLABS_VOICE_ID = "WxzalgG0j2cVO7dNY5bf"            # boş: Secrets'teki ELEVENLABS_VOICE_ID zorunlu


def _secret_value(name: str):
    """Önce Streamlit Secrets, ardından aynı isimli ortam değişkenini okur."""
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    if value is None or value == "" or value == []:
        value = os.environ.get(name)
    return value


def secret(name: str, default: str = "") -> str:
    """Secrets/ortam değişkenindeki metni okur; gizli değerleri loglamaz veya arayüze taşımaz."""
    value = _secret_value(name)
    if value is None:
        return default
    text = str(value).strip().strip("'\"").strip()
    if not text or text.upper().startswith(("YOUR_", "GENERATE_")):
        return default
    return text


def secret_list(name: str) -> list[str]:
    """TOML dizisi veya virgülle ayrılmış Secrets/ortam değişkeni listesini normalize eder."""
    value = _secret_value(name) or []
    if isinstance(value, str):
        values = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        values = value
    else:
        values = []
    return [str(item).strip().lower() for item in values if str(item).strip()]

