"""Spektral Nabız — giriş noktası: kimlik doğrulama, Zeta, gezinme ve sayfa yönlendirme."""
from __future__ import annotations
from pathlib import Path
import streamlit as st

from config import PROJECT_TITLE, PROJECT_TAG

ROOT = Path(__file__).resolve().parent
LOGO_PATH = ROOT / "assets" / "logo.png"
PAGE_ICON = str(LOGO_PATH) if LOGO_PATH.is_file() else "⚡"
st.set_page_config(page_title=f"{PROJECT_TITLE} | {PROJECT_TAG}", page_icon=PAGE_ICON, layout="wide")

from styles import apply_theme
apply_theme()

import layout
import ui_state
import zeta_assistant as zeta
from auth import ensure_fresh_token, logout, render_auth_gate
from database import load_subject_records, save_subject_records
from sections import analysis, info, reports, admin, experiment
from file_analysis import render_file_analysis
from zeta_chat import render as render_zeta_chat
from record_manager import reset_records

if not render_auth_gate():
    st.stop()
ensure_fresh_token()

user = st.session_state.auth_user
cfg = ui_state.init_cfg()
for key, default in (("stream_buffer", []), ("last_seq_seen", None), ("last_payload", None), ("record_seq", 1)):
    st.session_state.setdefault(key, default)
if "subject_records" not in st.session_state:
    try:
        st.session_state.subject_records = load_subject_records(user["uid"], st.session_state.auth_token)
    except Exception as exc:
        st.session_state.subject_records = []
        st.warning(f"Geçmiş raporlar Firebase'den yüklenemedi: {exc}. Uygulama devam ediyor; bağlantı/izinleri kontrol edin.")
    seqs = [int(r["Sıra"]) for r in st.session_state.subject_records if str(r.get("Sıra", "")).isdigit()]
    st.session_state.record_seq = max(seqs + [len(st.session_state.subject_records)]) + 1

layout.render_banner(user)

# Zeta tüm sayfalarda yer alır; komutları widget'lar çizilmeden ÖNCE uygulanır.
page_before = cfg["page"]
zeta_box = st.container()
with zeta_box:
    event = zeta.render_zeta(compact=cfg["page"] != "Analiz")
handled = zeta.process_event(event)
if st.session_state.pop("zeta_do_logout", False):
    logout()
    st.rerun()
if handled and cfg["page"] != page_before:
    st.rerun()                      # bileşeni yeni sayfanın kipinde (tam/kompakt) yeniden çiz
ui_state.sync_widgets(cfg)
with zeta_box:
    zeta.render_player()
    zeta.render_status_ui()
if st.session_state.pop("zeta_persist_reset", False):
    try:
        save_subject_records(user["uid"], [], st.session_state.auth_token)
    except Exception as exc:
        st.error(f"Bulut kaydı temizlenemedi; mevcut oturum kayıtları korundu: {exc}")
    else:
        reset_records()
        st.success("Tüm ölçüm kayıtları buluttan ve bu oturumdan silindi.")

layout.render_sidebar(user, cfg)

PAGE_VIEWS = {
    "Analiz": lambda: analysis.render(cfg, user),
    "Geçmiş / Raporlar": lambda: reports.render(user["uid"]),
    "Dosyadan EKG Analizi": render_file_analysis,
    "Donanım & Ön İşleme": info.render_hardware,
    "Frekans Rehberi": info.render_frequencies,
    "Proje & Bilimsel Notlar": info.render_science,
    "Görsel Uyaran Deneyi": lambda: experiment.render(cfg, user),
    "Geliştirici Paneli": lambda: admin.render(user),
    "Zeta Sohbet": render_zeta_chat,
}
# Admin sayfası yalnızca sunucu tarafında doğrulanmış admin rolüne açılır.
if cfg["page"] == "Geliştirici Paneli" and not user.get("is_admin"):
    cfg["page"] = "Analiz"
PAGE_VIEWS[cfg["page"]]()

layout.render_footer()
