"""Shared reflective obsidian, sapphire and chrome theme."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
:root{
 --sn-ink:#273744;--sn-muted:#5b6c79;--sn-cyan:#19a9bd;
 --sn-chrome:linear-gradient(125deg,#ffffff 0%,#a9b7c2 15%,#f8fafb 31%,#8797a4 48%,#e9eef2 66%,#9aa9b5 83%,#ffffff 100%);
}
html,body,[data-testid="stApp"],[data-testid="stAppViewContainer"],.stApp{
 color:var(--sn-ink)!important;background:#dce4e9!important;
 font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;
}
.stApp{
 background:
  radial-gradient(ellipse 980px 540px at 88% -8%,rgba(31,178,194,.23),transparent 66%),
  radial-gradient(ellipse 860px 520px at 5% 0%,rgba(255,255,255,.96),transparent 68%),
  linear-gradient(115deg,transparent 0 35%,rgba(255,255,255,.65) 43%,transparent 51%),
  linear-gradient(180deg,#f0f3f5 0%,#d1dae1 53%,#e8edf0 100%)!important;
 background-attachment:fixed!important;
}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],.main,.main .block-container,
[data-testid="stMain"]>div{background:transparent!important}
.block-container{max-width:1540px;padding-top:1.1rem;padding-bottom:2.6rem}
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stBottom"],[data-testid="stStatusWidget"]{background:transparent!important}
section[data-testid="stSidebar"],[data-testid="stSidebar"],[data-testid="stSidebarContent"]{
 background:linear-gradient(125deg,rgba(255,255,255,.82),transparent 38%),
 linear-gradient(155deg,#edf1f4 0%,#c5d0d9 54%,#e0e7ec 100%)!important;
 border-right:1px solid rgba(75,96,115,.25);box-shadow:7px 0 25px rgba(43,60,76,.10);
}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],[data-testid="stExpander"]{
 border:1px solid transparent!important;border-radius:17px!important;
 background:linear-gradient(145deg,#fbfcfd 0%,#e1e8ed 55%,#cbd6de 100%) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.98),inset 0 -10px 18px rgba(71,88,104,.055),0 8px 22px rgba(49,66,82,.11)!important;
}
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{
 border:1px solid transparent!important;border-radius:17px!important;
 background:radial-gradient(ellipse at 92% 0%,rgba(39,174,193,.13),transparent 48%),
 linear-gradient(145deg,rgba(255,255,255,.9),transparent 30%),
 linear-gradient(155deg,#f7f9fa 0%,#d0dbe3 55%,#edf1f4 100%) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.98),inset 0 -10px 18px rgba(75,91,107,.07),0 9px 23px rgba(52,68,84,.12)!important;
}
.sn-banner{
 border-radius:18px!important;
 background:linear-gradient(145deg,rgba(255,255,255,.58),transparent 30%),
 linear-gradient(115deg,#fbfcfd 0%,#b7c3cc 20%,#f1f4f6 39%,#91a1ae 56%,#eaf0f3 76%,#b7c4cd 100%)!important;
 box-shadow:inset 0 1px 0 #fff,inset 0 -12px 20px rgba(55,71,86,.10),0 11px 27px rgba(50,67,83,.13)!important;
}
.sn-card:before,.sn-footer:before,.sn-member:before,.sn-emotion-panel:before{
 background:linear-gradient(118deg,rgba(255,255,255,.34),transparent 27%,transparent 70%,rgba(50,174,193,.08))!important;opacity:.7!important;
}
.sn-chip{border-radius:999px!important;background:var(--sn-chrome)!important;color:#263744!important}
[data-testid="stMetric"]{
 border:1px solid rgba(105,126,145,.34)!important;border-radius:15px!important;overflow:hidden;
 background:linear-gradient(145deg,#ffffff 0%,#d7e0e6 52%,#f5f7f8 100%)!important;
 box-shadow:inset 0 1px 0 #fff,0 6px 16px rgba(49,65,82,.11)!important;
}
[data-testid="stMetric"] *{color:#253541!important}
[data-testid="stMetricLabel"]{color:#586b79!important}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,[data-testid="stMain"] [data-baseweb="select"]>div{
 background:linear-gradient(145deg,#fff,#e8eef2)!important;color:#273744!important;
 border:1px solid rgba(91,112,132,.38)!important;border-radius:12px!important;
}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{
 border-color:#20aabd!important;box-shadow:0 0 0 2px rgba(34,169,189,.17),0 0 13px rgba(34,169,189,.10)!important;
}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,[data-testid="stFormSubmitButton"]>button{
 min-height:2.5rem;border:1px solid transparent!important;border-radius:13px!important;color:#f8fcfd!important;
 background:linear-gradient(145deg,rgba(255,255,255,.38),transparent 34%),
 linear-gradient(155deg,#35b6c7 0%,#208da3 55%,#17677b 100%) padding-box,
 linear-gradient(130deg,#f5ffff,#64d0df,#66899b) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.58),inset 0 -6px 11px rgba(0,0,0,.12),0 4px 12px rgba(30,105,128,.15)!important;
 transition:transform .16s ease,filter .16s ease;
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stLinkButton"] a:hover{transform:translateY(-1px);filter:brightness(1.07)}
[data-testid="stAlert"]{
 border-radius:13px!important;border:1px solid rgba(49,147,169,.27)!important;
 background:linear-gradient(145deg,#fbfdfe,#e1edf0)!important;color:#30434f!important;
}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],[data-testid="stArrowVegaLiteChart"]{
 border:1px solid rgba(92,118,139,.23);border-radius:15px;overflow:hidden;background:rgba(246,249,251,.76)!important;
}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid rgba(106,128,147,.28);border-radius:13px;overflow:hidden}
html,body,button,input,textarea,select,[data-testid="stMarkdownContainer"],[data-testid="stSidebar"],[data-testid="stMain"]{
 font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;
}
h1,h2,h3,h4{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;color:#253744!important;font-weight:700!important;letter-spacing:-.025em!important}
p,li,label,small,[data-testid="stCaptionContainer"],[data-testid="stMarkdownContainer"]{color:#344956}
a,[data-testid="stMarkdownContainer"] a{color:#087f96!important}
.sn-title{font-size:clamp(1.55rem,3vw,2.15rem)!important;font-weight:800!important;letter-spacing:-.04em!important;color:#253744!important;text-shadow:0 1px 0 #fff}
.sn-desc{color:#435866!important;font-size:.9rem!important;font-weight:500!important}
.sn-tag{color:#176f83!important;font-size:.76rem!important;font-weight:800!important;letter-spacing:.14em!important}
.sn-avatar{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;border:1px solid #fff;background:linear-gradient(145deg,#fff,#9eabb6);color:#263744!important;box-shadow:inset 0 1px 0 #fff,0 4px 12px rgba(45,65,82,.16)}
.sn-footer-title{font-weight:800;color:#2d414f;letter-spacing:.12em}
.sn-member-name{font-weight:700;color:#2c3d49}
.sn-member-role{color:#087f96;font-weight:600}
.sn-advisor{color:#435866}
.sn-quote{color:#31566a;font-size:1.25rem;font-weight:600}
.sn-disclaimer{color:#62727e;font-size:.75rem}
.auth-shell{max-width:560px;margin:4vh auto 1.1rem;text-align:center}
.auth-heading{font-size:2rem;font-weight:800;color:#263744!important;letter-spacing:-.04em}
.auth-sub,.auth-kicker{color:#596c79!important;font-weight:500}
[data-testid="stSidebar"] *{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;color:#2c3d49}
.sn-spotify-result{
 display:flex;align-items:center;justify-content:space-between;gap:14px;margin:7px 0;padding:12px 15px;
 text-decoration:none!important;border:1px solid transparent;border-radius:13px;color:#26333e!important;
 background:linear-gradient(145deg,#fff,#dfe9ee) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 #fff,0 6px 15px rgba(49,65,82,.10);
}
.sn-spotify-result small{color:#526b7b!important}
*{font-style:normal!important;font-family:'Manrope',Arial,sans-serif!important}
@media(max-width:760px){.block-container{padding-left:.8rem!important;padding-right:.8rem!important}[data-testid="stMetric"]{padding:10px!important}.sn-spotify-result{align-items:flex-start;flex-direction:column}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}

/* Spotify-specific compact treatment, scoped to the unified Zeta card. */
.st-key-sn-spotify-panel{margin-top:1rem;padding:1rem 1.1rem!important;border:1px solid rgba(29,185,84,.32)!important;border-radius:18px!important;background:linear-gradient(145deg,#f7fff9 0%,#e7f6ec 48%,#f4faf6 100%)!important;box-shadow:inset 0 1px 0 #fff,0 8px 20px rgba(20,90,48,.08)!important}
.st-key-sn-spotify-panel h4{color:#153d28!important;font-family:'Manrope',Arial,sans-serif!important;font-weight:800!important;letter-spacing:-.025em!important}
.st-key-sn-spotify-panel p,.st-key-sn-spotify-panel label,.st-key-sn-spotify-panel [data-testid="stCaptionContainer"]{color:#355846!important}
.st-key-sn-spotify-panel [data-testid="stBaseButton-secondary"],.st-key-sn-spotify-panel [data-testid="stFormSubmitButton"] button{background:linear-gradient(145deg,#25d366,#169b49)!important;color:#fff!important;border:1px solid rgba(10,110,49,.25)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.45),0 4px 12px rgba(24,145,70,.18)!important}
.st-key-sn-spotify-panel [data-testid="stBaseButton-primary"]{background:linear-gradient(145deg,#1ed760,#159447)!important;color:#082a16!important;border:1px solid rgba(13,115,53,.35)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.58),0 5px 14px rgba(29,185,84,.2)!important;font-weight:800!important}
.st-key-sn-spotify-panel input,.st-key-sn-spotify-panel textarea,.st-key-sn-spotify-panel [data-baseweb="select"]>div{background:#fff!important;border-color:rgba(29,145,73,.28)!important;color:#183d29!important}
.st-key-sn-spotify-panel [data-testid="stExpander"]{background:linear-gradient(145deg,#f7fff9,#e8f5ec)!important;border-color:rgba(29,185,84,.22)!important;box-shadow:none!important}
.st-key-sn-spotify-panel [data-testid="stAlert"]{background:#f3fbf5!important;border-color:rgba(29,185,84,.25)!important;color:#244b32!important}
@media(max-width:760px){.st-key-sn-spotify-panel{padding:.75rem!important}}

</style>
"""


def apply_premium_theme() -> None:
    """Apply shared Plotly defaults and the responsive material design."""
    try:
        pio.templates["spektral_nabiz"] = go.layout.Template(
            layout=go.Layout(
                font={"family": "Manrope, Arial, sans-serif", "color": "#26333e"},
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#eef2f5",
                colorway=["#7f8e9b", "#1aa5bb", "#536d83", "#a4b2be", "#236b82"],
                hoverlabel={"bgcolor": "#122033", "bordercolor": "#7595b3", "font": {"color": "#eef5fc"}},
                xaxis={"gridcolor": "rgba(76,105,126,.15)", "zerolinecolor": "rgba(76,105,126,.26)"},
                yaxis={"gridcolor": "rgba(76,105,126,.15)", "zerolinecolor": "rgba(76,105,126,.26)"},
            )
        )
        pio.templates.default = "spektral_nabiz"
    except Exception:
        # A theme failure must never interrupt EKG acquisition or analysis.
        pass
    st.markdown(CSS, unsafe_allow_html=True)
