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
 <div class="sn-banner-right"><strong class="sn-tag">{PROJECT_TAG}</strong></div>
</div>""", unsafe_allow_html=True)


def _set_page(page: str) -> None:
    """Sayfa seçimini Streamlit'in callback aşamasında, yeniden çizimden önce uygular."""
    current_cfg = st.session_state.get("cfg")
    if not isinstance(current_cfg, dict):
        current_cfg = {}
        st.session_state["cfg"] = current_cfg
    current_cfg["page"] = page


def render_top_navigation(user: dict, cfg: dict) -> None:
    """Küçük, tek satırlı obsidyen kapsül üst gezinme."""
    groups = {
        "Genel Bakış": ["Analiz"],
        "Analiz": ["Duygu–EKG İlişki Haritası", "Frekans Laboratuvarı", "Dosyadan EKG Analizi"],
        "Geçmiş": ["Akıllı EKG Geçmişi"],
        "Karşılaştırma": ["Ölçüm Karşılaştırma"],
        "Proje": ["Donanım & Ön İşleme", "Frekans Rehberi", "Proje & Bilimsel Notlar"],
    }
    if user.get("is_admin"):
        groups["Proje"].append("Geliştirici Paneli")

    selected = cfg.get("page", "Analiz")
    active_group = next((name for name, pages in groups.items() if selected in pages), "Genel Bakış")

    with st.container(key="sn-topnav"):
        nav_cols = st.columns([1, 1, 0.82, 1.12, 0.78], gap="small")
        for (group_name, pages), col in zip(groups.items(), nav_cols):
            with col:
                st.button(
                    group_name,
                    key=f"sn_group_{group_name}",
                    width="stretch",
                    type="primary" if group_name == active_group else "secondary",
                    on_click=_set_page,
                    args=(pages[0],),
                )

    # Alt sayfalar da callback ile seçilir; Streamlit tek bir normal rerun yapar.
    subpages = groups[active_group]
    if len(subpages) > 1:
        with st.expander(f"{active_group} bölümündeki diğer sayfalar", expanded=False):
            sub_cols = st.columns(len(subpages), gap="small")
            for page, col in zip(subpages, sub_cols):
                with col:
                    st.button(
                        page,
                        key=f"sn_sub_{page}",
                        width="stretch",
                        type="primary" if selected == page else "secondary",
                        on_click=_set_page,
                        args=(page,),
                    )


def render_footer() -> None:
    cards = "".join(f'<div class="sn-member"><div class="sn-member-name">{escape(m["name"])}</div>'
                    f'<div class="sn-member-role">{escape(m["role"])}</div><p>{escape(m["detail"])}</p></div>' for m in team.TEAM)
    st.markdown(f"""
<div class="sn-footer">
 <div class="sn-footer-title">PROJE EKİBİ</div>
 <div class="sn-members">{cards}</div>
 <div class="sn-advisor-card"><span>{escape(team.ADVISOR['role'])}</span><b>{escape(team.ADVISOR['name'])}</b></div>
 <div class="sn-quote-card"><div class="sn-quote">“{escape(team.QUOTE)}”<small>— {escape(team.QUOTE_AUTHOR)}</small></div></div>
 <div class="sn-disclaimer">Spektral Nabız — araştırma ve eğitim prototipi. Tıbbi tanı, teşhis veya tedavi amacı taşımaz.</div>
</div>""", unsafe_allow_html=True)

def render_live_settings() -> None:
    """Widget durumları ui_state.sync_widgets ile eşitlendikten sonra çağrılır."""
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

