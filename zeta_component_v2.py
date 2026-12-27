"""Zeta için kararlı Streamlit v1 bileşen köprüsü.

Ön yüz HTML dosyaları zaten Streamlit'in v1 iframe protokolünü içerir.
Bu nedenle burada JavaScript'i yeniden yazmadan, yerleşik declare_component
köprüsüyle sunulur. Böylece v2 dönüştürme katmanının başlatma hataları önlenir.
"""
from __future__ import annotations

from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent
_COMPONENT_ROOT = ROOT / "zeta_component"
_PLAYER_ROOT = ROOT / "zeta_player"


@st.cache_resource(show_spinner=False)
def _register_main_component():
    if not (_COMPONENT_ROOT / "index.html").is_file():
        raise FileNotFoundError("Zeta ana arayüzü bulunamadı.")
    if not (_COMPONENT_ROOT / "logo.png").is_file():
        raise FileNotFoundError("Zeta logosu bulunamadı.")
    return st.components.v1.declare_component(
        "spektral_zeta_main_v4",
        path=str(_COMPONENT_ROOT),
    )


@st.cache_resource(show_spinner=False)
def _register_player_component():
    if not (_PLAYER_ROOT / "index.html").is_file():
        raise FileNotFoundError("Zeta ses oynatıcısı bulunamadı.")
    return st.components.v1.declare_component(
        "spektral_zeta_player_v3",
        path=str(_PLAYER_ROOT),
    )


def render_main(data: dict, *, compact: bool):
    """Ana Zeta arayüzünü gösterir ve varsa tarayıcı olayını döndürür."""
    component = _register_main_component()
    return component(
        default=None,
        key="zeta_component_v4",
        compact=bool(compact),
        width="stretch",
    )


def render_player(data: dict | None):
    """Zeta'nın sesli yanıt oynatıcısını gösterir."""
    component = _register_player_component()
    return component(
        default=None,
        key="zeta_player_v3",
        payload=data,
        width="stretch",
    )
