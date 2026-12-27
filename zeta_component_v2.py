"""Zeta'nın eski dönen halkalı arayüzü için yerleşik Streamlit v1 köprüsü.

Ön yüz dosyaları Streamlit Components v1 iframe protokolünü kullandığından
bileşenler modül yüklenirken bir kez kaydedilir. Böylece her oturumda yeniden
declare edilmesi veya cache üzerinden taşınması engellenir.
"""
from __future__ import annotations

from pathlib import Path

import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
_COMPONENT_ROOT = ROOT / "zeta_component"
_PLAYER_ROOT = ROOT / "zeta_player"

if not (_COMPONENT_ROOT / "index.html").is_file():
    raise FileNotFoundError("Zeta ana arayüzü bulunamadı.")
if not (_COMPONENT_ROOT / "logo.png").is_file():
    raise FileNotFoundError("Zeta logosu bulunamadı.")
if not (_PLAYER_ROOT / "index.html").is_file():
    raise FileNotFoundError("Zeta ses oynatıcısı bulunamadı.")

# Streamlit'in resmi v1 component kaydı: uygulama modülü başına tek kayıt.
_MAIN_COMPONENT = components.declare_component(
    "spektral_zeta_main_v6",
    path=str(_COMPONENT_ROOT),
)
_PLAYER_COMPONENT = components.declare_component(
    "spektral_zeta_player_v5",
    path=str(_PLAYER_ROOT),
)


def render_main(data: dict | None = None, *, compact: bool = False):
    """Eski dönen halkalı Zeta arayüzünü gösterir ve tarayıcı olayını döndürür."""
    payload = data if isinstance(data, dict) else {}
    return _MAIN_COMPONENT(
        default=None,
        key="zeta_component_v6",
        compact=bool(compact),
        payload=payload,
    )


def render_player(data: dict | None):
    """Zeta'nın ElevenLabs veya tarayıcı konuşma yanıtını oynatır."""
    return _PLAYER_COMPONENT(
        default=None,
        key="zeta_player_v5",
        payload=data,
    )
