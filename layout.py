"""Sayfa iskeleti: banner, sol panel (gezinme), altbilgi (ekip + söz) ve profil görseli."""
from __future__ import annotations
from html import escape
from pathlib import Path
import streamlit as st

import team
import ui_state
from auth import logout
from config import PROJECT_TITLE, PROJECT_TAG, PROJECT_ONE_LINE_DESC

ROOT = Path(__file__).resolve().parent
LOGO_PATH = ROOT / "assets" / "logo.png"


def avatar_html(user: dict, size: int = 46) -> str:
    """Giriş yapan hesabın profil fotoğrafı varsa gösterilir; yoksa baş harfli metalik daire."""
    label = escape(user.get("name") or user.get("email", ""))
    photo = user.get("photo")
    if photo and photo.startswith("https://"):
        return (f'<img class="sn-avatar" src="{escape(photo, quote=True)}" alt="{label}" title="{label}" referrerpolicy="no-referrer" '
                f'style="width:{size}px;height:{size}px">')
    initial = escape((user.get("name") or user.get("email") or "?").strip()[:1].upper())
    return (f'<span class="sn-avatar sn-avatar-fallback" title="{label}" style="width:{size}px;height:{size}px;'
            f'font-size:{int(size * .42)}px">{initial}</span>')


def render_banner(user: dict) -> None:
    st.markdown(f"""
<div class="sn-banner">
 <div><h1 class="sn-title">{PROJECT_TITLE}</h1><p class="sn-desc">{PROJECT_ONE_LINE_DESC}</p></div>
 <div class="sn-banner-right"><strong class="sn-tag">{PROJECT_TAG}</strong>{avatar_html(user, 48)}</div>
</div>""", unsafe_allow_html=True)


def _go(page: str):
    def _cb():
        st.session_state.cfg["page"] = page
    return _cb


def render_sidebar(user: dict, cfg: dict) -> None:
    with st.sidebar:
        if LOGO_PATH.is_file():
            st.image(str(LOGO_PATH), width=74)
        else:
            st.warning("Logo dosyası bulunamadı: assets/logo.png")
        st.markdown("## SPEKTRAL NABIZ")
        st.markdown(avatar_html(user, 56), unsafe_allow_html=True)
        if user.get("is_admin"):
            st.caption("ADMIN · GELİŞTİRİCİ OTURUMU")
        st.divider()
        pages = [p for p in ui_state.PAGES if p != "Anket Değerlendirme"] + (["Geliştirici Paneli"] if user.get("is_admin") else [])
        if cfg.get("page") not in pages:
            cfg["page"] = "Analiz"
        page_icons = {
            "Analiz": ":material/monitor_heart:",
            "Akıllı EKG Geçmişi": ":material/history:",
            "Ölçüm Karşılaştırma": ":material/compare_arrows:",
            "Duygu–EKG İlişki Haritası": ":material/insights:",
            "Frekans Laboratuvarı": ":material/graphic_eq:",
            "Dosyadan EKG Analizi": ":material/ecg:",
            "Donanım & Ön İşleme": ":material/developer_board:",
            "Frekans Rehberi": ":material/waves:",
            "Proje & Bilimsel Notlar": ":material/science:",
            "Görsel Uyaran Deneyi": ":material/experiment:",
            "Geliştirici Paneli": ":material/settings:",
        }
        for i, page in enumerate(pages):      # seçili bölüm gümüş metalik kutuda; yuvarlak yok
            st.button(page, key=f"nav_{i}", icon=page_icons.get(page), use_container_width=True, on_click=_go(page),
                      type="primary" if cfg["page"] == page else "secondary")
        st.divider()
        st.toggle("Canlı akışı otomatik yenile", key="w_auto_sync", on_change=ui_state.writeback("auto_sync"))
        st.slider("Yenileme aralığı (sn)", 1, 10, key="w_poll_interval", on_change=ui_state.writeback("poll_interval"))
        st.button("Oturumu kapat", use_container_width=True, key="logout_btn", on_click=logout)


def render_footer() -> None:
    cards = "".join(f'<div class="sn-member"><div class="sn-member-name">{escape(m["name"])}</div>'
                    f'<div class="sn-member-role">{escape(m["role"])}</div><p>{escape(m["detail"])}</p></div>' for m in team.TEAM)
    st.markdown(f"""
<div class="sn-footer">
 <div class="sn-footer-title">PROJE EKİBİ</div>
 <div class="sn-members">{cards}</div>
 <div class="sn-advisor"><span>{escape(team.ADVISOR['role'])}</span> <b>{escape(team.ADVISOR['name'])}</b></div>
 <div class="sn-quote">“{escape(team.QUOTE)}”<small>— {escape(team.QUOTE_AUTHOR)}</small></div>
 <div class="sn-disclaimer">Spektral Nabız — araştırma ve eğitim prototipi. Tıbbi tanı, teşhis veya tedavi amacı taşımaz.</div>
</div>""", unsafe_allow_html=True)
