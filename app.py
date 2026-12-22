"""Spektral Nabız — giriş noktası: kimlik doğrulama, Zeta, gezinme ve sayfa yönlendirme."""

from __future__ import annotations

from pathlib import Path
import importlib

import streamlit as st

from config import PROJECT_TITLE, PROJECT_TAG


# ---------------------------------------------------------
# TEMEL YOLLAR VE SAYFA AYARLARI
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parent

LOGO_PATH = ROOT / "assets" / "logo.png"

PAGE_ICON = str(LOGO_PATH) if LOGO_PATH.is_file() else "⚡"

st.set_page_config(
    page_title=f"{PROJECT_TITLE} | {PROJECT_TAG}",
    page_icon=PAGE_ICON,
    layout="wide",
)


# ---------------------------------------------------------
# GÖRSEL TASARIM
# ---------------------------------------------------------

from styles import apply_theme

apply_theme()


# ---------------------------------------------------------
# ANA MODÜLLER
# ---------------------------------------------------------

import layout
import ui_state
import zeta_assistant as zeta

from auth import (
    ensure_fresh_token,
    logout,
    render_auth_gate,
)

from database import (
    load_subject_records,
    save_subject_records,
)

from file_analysis import render_file_analysis
from record_manager import reset_records


# ---------------------------------------------------------
# SAYFA MODÜLLERİNİ GÜVENLİ YÜKLEME
# ---------------------------------------------------------

def load_section_module(module_name: str):
    """
    sections klasöründeki ilgili sayfa modülünü yükler.

    Beklenen dosya yapısı:
        sections/
            __init__.py
            analysis.py
            info.py
            reports.py
            admin.py
            experiment.py
    """

    module_path = f"sections.{module_name}"

    try:
        return importlib.import_module(module_path)

    except ModuleNotFoundError as exc:
        missing_module = exc.name or module_path

        st.error(
            f"Sayfa modülü yüklenemedi: `{module_path}`\n\n"
            f"Eksik modül: `{missing_module}`\n\n"
            "GitHub deposunda aşağıdaki klasör ve dosyaların "
            "bulunduğunu kontrol et:\n\n"
            "- `sections/`\n"
            "- `sections/__init__.py`\n"
            "- `sections/analysis.py`\n"
            "- `sections/info.py`\n"
            "- `sections/reports.py`\n"
            "- `sections/admin.py`\n"
            "- `sections/experiment.py`"
        )

        st.stop()

    except Exception as exc:
        st.error(
            f"`{module_path}` yüklenirken hata oluştu:\n\n"
            f"{type(exc).__name__}: {exc}"
        )
        st.stop()


# ---------------------------------------------------------
# KİMLİK DOĞRULAMA
# ---------------------------------------------------------

if not render_auth_gate():
    st.stop()

ensure_fresh_token()

user = st.session_state.get("auth_user")

if not isinstance(user, dict) or not user.get("uid"):
    st.error(
        "Kullanıcı oturumu doğrulanamadı. "
        "Lütfen yeniden giriş yap."
    )
    st.stop()


# ---------------------------------------------------------
# UYGULAMA AYARLARI
# ---------------------------------------------------------

cfg = ui_state.init_cfg()

if not isinstance(cfg, dict):
    st.error(
        "`ui_state.init_cfg()` geçerli bir ayar sözlüğü döndürmedi."
    )
    st.stop()


# Gerekli oturum değişkenleri
SESSION_DEFAULTS = {
    "stream_buffer": [],
    "last_seq_seen": None,
    "last_payload": None,
    "record_seq": 1,
    "records_sync_pending": False,
}

for key, default in SESSION_DEFAULTS.items():
    st.session_state.setdefault(key, default)


# ---------------------------------------------------------
# GEÇMİŞ ÖLÇÜM KAYITLARINI YÜKLEME
# ---------------------------------------------------------

if "subject_records" not in st.session_state:

    try:
        records = load_subject_records(
            user["uid"],
            st.session_state.get("auth_token"),
        )

        if not isinstance(records, list):
            records = []

        st.session_state.subject_records = records

    except Exception as exc:
        st.session_state.subject_records = []

        st.warning(
            "Geçmiş raporlar Firebase'den yüklenemedi: "
            f"{exc}\n\n"
            "Uygulama devam ediyor. Firebase bağlantısını "
            "ve erişim izinlerini kontrol et."
        )

    records = st.session_state.subject_records

    seqs = []

    for record in records:
        if not isinstance(record, dict):
            continue

        sequence = record.get("Sıra", "")

        if str(sequence).isdigit():
            seqs.append(int(sequence))

    st.session_state.record_seq = max(
        seqs + [len(records)]
    ) + 1


# ---------------------------------------------------------
# ÜST BANNER
# ---------------------------------------------------------

layout.render_banner(user)


# ---------------------------------------------------------
# ZETA ASİSTAN
# ---------------------------------------------------------

# Zeta bütün sayfalarda görünür.
# Komutlar sayfa widget'ları çizilmeden önce işlenir.

page_before = cfg.get("page", "Analiz")

zeta_box = st.container()

with zeta_box:
    event = zeta.render_zeta(
        compact=(page_before != "Analiz")
    )


# Zeta'dan gelen komut veya ses olayını işle.
handled = zeta.process_event(event)


# ---------------------------------------------------------
# ZETA OTURUM KONTROLLERİ
# ---------------------------------------------------------

# Zeta üzerinden çıkış komutu verilmişse oturumu kapat.
if st.session_state.pop("zeta_do_logout", False):
    logout()
    st.stop()


# Zeta komutu sayfayı değiştirdiyse yeni sayfayı yeniden çiz.
current_page = cfg.get("page", "Analiz")

if handled and current_page != page_before:
    st.rerun()


# ---------------------------------------------------------
# WIDGET DURUMUNU EŞİTLE
# ---------------------------------------------------------

ui_state.sync_widgets(cfg)


# ---------------------------------------------------------
# ZETA SES OYNATICISI VE DURUM PANELİ
# ---------------------------------------------------------

with zeta_box:
    zeta.render_player()
    zeta.render_status_ui()


# ---------------------------------------------------------
# ÖLÇÜM KAYITLARINI SIFIRLAMA
# ---------------------------------------------------------

if st.session_state.pop("zeta_persist_reset", False):

    try:
        save_subject_records(
            user["uid"],
            [],
            st.session_state.get("auth_token"),
        )

    except Exception as exc:
        st.error(
            "Bulut kaydı temizlenemedi. "
            "Mevcut oturum kayıtları korundu.\n\n"
            f"Hata: {exc}"
        )

    else:
        reset_records()

        st.success(
            "Tüm ölçüm kayıtları buluttan ve bu oturumdan silindi."
        )


# ---------------------------------------------------------
# SOL GEZİNME MENÜSÜ
# ---------------------------------------------------------

layout.render_sidebar(user, cfg)


# ---------------------------------------------------------
# SAYFA SEÇİMİ VE YÖNLENDİRME
# ---------------------------------------------------------

PAGE_NAMES = (
    "Analiz",
    "Akıllı EKG Geçmişi",
    "Ölçüm Karşılaştırma",
    "Duygu–EKG İlişki Haritası",
    "Frekans Laboratuvarı",
    "Dosyadan EKG Analizi",
    "Donanım & Ön İşleme",
    "Frekans Rehberi",
    "Proje & Bilimsel Notlar",
    "Görsel Uyaran Deneyi",
    "Geliştirici Paneli",
)


# Geçersiz veya eski bir sayfa adı varsa Analiz'e dön.
selected_page = cfg.get("page", "Analiz")

if selected_page not in PAGE_NAMES:
    selected_page = "Analiz"
    cfg["page"] = "Analiz"


# Admin sayfası yalnızca doğrulanmış admin rolüne açılır.
if (
    selected_page == "Geliştirici Paneli"
    and not user.get("is_admin", False)
):
    selected_page = "Analiz"
    cfg["page"] = "Analiz"


# ---------------------------------------------------------
# SAYFA ÇALIŞTIRMA
# ---------------------------------------------------------

if selected_page == "Analiz":

    analysis = load_section_module("analysis")
    analysis.render(cfg, user)


elif selected_page == "Akıllı EKG Geçmişi":

    reports = load_section_module("reports")
    reports.render(user["uid"])


elif selected_page == "Ölçüm Karşılaştırma":

    compare = load_section_module("measurement_compare")
    compare.render()


elif selected_page == "Duygu–EKG İlişki Haritası":

    emotion_map = load_section_module("emotion_correlation")
    emotion_map.render()


elif selected_page == "Frekans Laboratuvarı":

    frequency_lab = load_section_module("frequency_lab")
    frequency_lab.render()


elif selected_page == "Dosyadan EKG Analizi":

    render_file_analysis()


elif selected_page == "Donanım & Ön İşleme":

    info = load_section_module("info")
    info.render_hardware()


elif selected_page == "Frekans Rehberi":

    info = load_section_module("info")
    info.render_frequencies()


elif selected_page == "Proje & Bilimsel Notlar":

    info = load_section_module("info")
    info.render_science()


elif selected_page == "Görsel Uyaran Deneyi":

    experiment = load_section_module("experiment")
    experiment.render(cfg, user)


elif selected_page == "Geliştirici Paneli":

    admin = load_section_module("admin")
    admin.render(user)


# ---------------------------------------------------------
# ALT BİLGİ
# ---------------------------------------------------------

layout.render_footer()
