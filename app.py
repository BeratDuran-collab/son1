"""Spektral Nabız — giriş noktası: kimlik doğrulama, Zeta, gezinme ve sayfa yönlendirme."""

from __future__ import annotations

from pathlib import Path
import importlib
import time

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

# Widget anahtarlarını, uygulamadaki herhangi bir widget çizilmeden önce eşitle.
ui_state.sync_widgets(cfg)


# Gerekli oturum değişkenleri
SESSION_DEFAULTS = {
    "stream_buffer": [],
    "last_seq_seen": None,
    "last_payload": None,
    "record_seq": 1,
    "records_sync_pending": False,
    "subject_records": [],
    "subject_records_loaded": False,
    "subject_records_load_failed": False,
}

for key, default in SESSION_DEFAULTS.items():
    st.session_state.setdefault(key, default)


def _merge_record_lists(cloud_records: list, local_records: list) -> list[dict]:
    """Bulut kayıtlarını ve oturumda bekleyen kayıtları kimlikle birleştirir."""
    merged: dict[str, dict] = {}
    for index, row in enumerate(cloud_records + local_records):
        if not isinstance(row, dict):
            continue
        record = dict(row)
        record_id = str(record.get("Kayıt ID") or f"legacy-{index}")
        # Yerel kopya, aynı kimlikli kayıt için daha güncel olabilir.
        merged[record_id] = record
    result = list(merged.values())
    result.sort(key=lambda row: (str(row.get("Kayıt Zamanı") or ""), int(row.get("Sıra") or 0) if str(row.get("Sıra") or "0").isdigit() else 0))
    return result


# Oturum değişse bile bu tarayıcı oturumunda Firebase'e henüz yazılamayan
# kayıtları UID bazında tut; başka kullanıcıya hiçbir zaman göstermeyiz.
pending_by_uid = st.session_state.setdefault("pending_subject_records_by_uid", {})
if not isinstance(pending_by_uid, dict):
    pending_by_uid = {}
    st.session_state["pending_subject_records_by_uid"] = pending_by_uid

current_uid = str(user["uid"])
owner_uid = st.session_state.get("subject_records_owner_uid")
if owner_uid and owner_uid != current_uid:
    st.session_state["subject_records"] = list(pending_by_uid.get(current_uid, []))
    st.session_state["records_sync_pending"] = bool(st.session_state["subject_records"])
    st.session_state["subject_records_loaded"] = False
    st.session_state["subject_records_load_failed"] = False
    st.session_state.pop("subject_records_retry_at", None)
elif not owner_uid:
    restored = pending_by_uid.get(current_uid, [])
    if isinstance(restored, list) and restored:
        st.session_state["subject_records"] = [row for row in restored if isinstance(row, dict)]
        st.session_state["records_sync_pending"] = True
    st.session_state["subject_records_owner_uid"] = current_uid

# Bulut arşivini kullanıcı başına bir kez yükle. Bağlantı geçici olarak
# kesilirse yerel veriyi koru ve 30 saniyelik aralıklarla yeniden dene.
now = time.time()
retry_at = float(st.session_state.get("subject_records_retry_at", 0) or 0)
if not st.session_state.get("subject_records_loaded") and now >= retry_at:
    local_records = [row for row in st.session_state.get("subject_records", []) if isinstance(row, dict)]
    try:
        cloud_records = load_subject_records(current_uid, st.session_state.get("auth_token"))
        if not isinstance(cloud_records, list):
            raise TypeError("Firebase kayıt arşivi beklenen liste biçiminde değil.")
        records = _merge_record_lists(cloud_records, local_records)
        st.session_state["subject_records"] = records
        st.session_state["subject_records_loaded"] = True
        st.session_state["subject_records_load_failed"] = False
        st.session_state["subject_records_owner_uid"] = current_uid
        st.session_state.pop("subject_records_retry_at", None)
        pending_by_uid.pop(current_uid, None)
    except Exception as exc:
        st.session_state["subject_records"] = local_records
        st.session_state["subject_records_load_failed"] = True
        st.session_state["subject_records_retry_at"] = now + 30
        st.warning(
            "Geçmiş EKG kayıtları Firebase'den yüklenemedi; mevcut oturum verileri korunuyor. "
            f"Bağlantı tekrar denenecek. Ayrıntı: {exc}"
        )

records = [row for row in st.session_state.get("subject_records", []) if isinstance(row, dict)]
seqs = [int(row.get("Sıra")) for row in records if str(row.get("Sıra", "")).isdigit()]
st.session_state["record_seq"] = max(seqs + [len(records)]) + 1

# Daha önce buluta yazılamamış ölçümleri yeni token ile otomatik tekrar dene.
if st.session_state.get("records_sync_pending") and records:
    retry_save_at = float(st.session_state.get("records_save_retry_at", 0) or 0)
    if now >= retry_save_at:
        try:
            save_subject_records(current_uid, records, st.session_state.get("auth_token"))
        except Exception:
            st.session_state["records_sync_pending"] = True
            st.session_state["records_save_retry_at"] = now + 30
            pending_by_uid[current_uid] = records
        else:
            st.session_state["records_sync_pending"] = False
            st.session_state.pop("records_save_retry_at", None)
            pending_by_uid.pop(current_uid, None)


# ---------------------------------------------------------
# ÜST BANNER
# ---------------------------------------------------------

# İnce üst gezinme kapsülü bannerın üzerinde yer alır.
layout.render_top_navigation(user, cfg)

# Proje bannerı gezinme kapsülünün hemen altında görünür.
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


# Ayar widget'larını Zeta komutları işlendikten sonra çiz.
# Eski/önbellekte kalmış layout.py sürümlerinde bu yardımcı bulunmayabilir.
# Ayarlar panelini burada güvenli biçimde oluştur; böylece modül sürümü uyuşmazlığı
# uygulamanın tamamını durdurmaz.
_render_live_settings = getattr(layout, "render_live_settings", None)
if callable(_render_live_settings):
    _render_live_settings()
else:
    with st.expander("Görünüm ve canlı bağlantı ayarları", expanded=False):
        c1, c2 = st.columns([1.3, 1])
        with c1:
            st.toggle(
                "Canlı akışı otomatik yenile",
                key="w_auto_sync",
                on_change=ui_state.writeback("auto_sync"),
            )
        with c2:
            st.slider(
                "Yenileme aralığı (sn)",
                1, 10,
                key="w_poll_interval",
                on_change=ui_state.writeback("poll_interval"),
            )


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



elif selected_page == "Geliştirici Paneli":

    admin = load_section_module("admin")
    admin.render(user)


# ---------------------------------------------------------
# ALT BİLGİ
# ---------------------------------------------------------

layout.render_footer()
