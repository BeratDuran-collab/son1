"""Sayfalar arası kalıcı arayüz ayarları.

Streamlit, ekranda çizilmeyen bir widget'ın durumunu siler (ör. başka sayfaya geçince). Bu yüzden
ayarlar `cfg` sözlüğünde tutulur; widget'lar yalnızca bu değerleri gösterir ve on_change ile geri yazar.
Zeta aynı `cfg` sözlüğünü widget'lar çizilmeden ÖNCE değiştirdiği için komutlar güvenle uygulanır.
"""
from __future__ import annotations
import streamlit as st
from config import DEFAULT_GROUP_ID, DEFAULT_RECORD_NAME

PAGES = [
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
]
STIMULI = ["Dinlenme (Baseline)", "Aşama — Sakin Doğa", "Aşama — Odak / Görev",
           "Aşama — Yüksek Tempo"]

DEFAULTS = {
    "page": "Analiz", "auto_sync": True, "poll_interval": 1, "smooth": True, "test_mode": False,
    "test_scenario": "Dengeli", "group_id": DEFAULT_GROUP_ID, "record_name": DEFAULT_RECORD_NAME,
    "stimulus": STIMULI[0], "fs": 100.0,
}


def init_cfg() -> dict:
    cfg = st.session_state.setdefault("cfg", {})
    for k, v in DEFAULTS.items():
        cfg.setdefault(k, v)
    return cfg


def sync_widgets(cfg: dict) -> None:
    """Her çalıştırmada widget anahtarlarını cfg ile eşitler (widget'lar çizilmeden önce çağrılmalı)."""
    for k in DEFAULTS:
        st.session_state[f"w_{k}"] = cfg[k]


def writeback(name: str):
    def _cb():
        st.session_state.cfg[name] = st.session_state[f"w_{name}"]
    return _cb


def clean_group_id(value: str) -> str:
    return "".join(c for c in (value or "").lower().strip() if c.isalnum() or c in "_-") or DEFAULT_GROUP_ID
