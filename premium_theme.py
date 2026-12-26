"""Shared obsidian, graphite, sapphire and chrome theme."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=DM+Sans:wght@400;500;600;700;800&display=swap');
:root{--sn-ink:#e8eef6;--sn-muted:#9eacbd;--sn-cyan:#28b8ce;--sn-chrome:linear-gradient(125deg,#68798b 0%,#d7e0e8 18%,#718296 38%,#26384b 58%,#aebdcb 78%,#506176 100%)}
html,body,[data-testid="stApp"],[data-testid="stAppViewContainer"],.stApp{color:var(--sn-ink)!important;background:#080d14!important;font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important}
.stApp{background:radial-gradient(ellipse 980px 540px at 88% -8%,rgba(20,111,145,.18),transparent 66%),radial-gradient(ellipse 860px 520px at 5% 0%,rgba(78,91,125,.15),transparent 68%),linear-gradient(115deg,transparent 0 35%,rgba(91,121,151,.08) 43%,transparent 51%),linear-gradient(180deg,#0a111b 0%,#080d14 53%,#0d1420 100%)!important;background-attachment:fixed!important}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],.main,.main .block-container,[data-testid="stMain"]>div{background:transparent!important}
.block-container{max-width:1540px;padding-top:1.1rem;padding-bottom:2.6rem}
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stBottom"],[data-testid="stStatusWidget"]{background:transparent!important}
section[data-testid="stSidebar"],[data-testid="stSidebar"],[data-testid="stSidebarContent"]{background:linear-gradient(125deg,rgba(115,145,174,.10),transparent 38%),linear-gradient(155deg,#111c2a 0%,#0b1420 54%,#121d2a 100%)!important;border-right:1px solid rgba(126,153,180,.22);box-shadow:7px 0 25px rgba(0,0,0,.24)}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],[data-testid="stExpander"]{border:1px solid transparent!important;border-radius:17px!important;background:linear-gradient(145deg,#172434 0%,#101a28 55%,#0d1723 100%) padding-box,var(--sn-chrome) border-box!important;box-shadow:inset 0 1px 0 rgba(220,235,248,.09),inset 0 -10px 18px rgba(0,0,0,.18),0 8px 22px rgba(0,0,0,.24)!important}
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{border:1px solid transparent!important;border-radius:17px!important;background:radial-gradient(ellipse at 92% 0%,rgba(39,174,193,.10),transparent 48%),linear-gradient(145deg,rgba(130,158,186,.10),transparent 30%),linear-gradient(155deg,#172434 0%,#101a28 55%,#0d1723 100%) padding-box,var(--sn-chrome) border-box!important;box-shadow:inset 0 1px 0 rgba(220,235,248,.10),inset 0 -10px 18px rgba(0,0,0,.18),0 9px 23px rgba(0,0,0,.25)!important}
.sn-banner{border-radius:18px!important;background:linear-gradient(145deg,rgba(125,158,190,.13),transparent 30%),linear-gradient(115deg,#1a293b 0%,#0f1b2a 20%,#1b2b3e 39%,#101d2c 56%,#26384d 76%,#121e2d 100%)!important;box-shadow:inset 0 1px 0 rgba(220,235,248,.12),inset 0 -12px 20px rgba(0,0,0,.22),0 11px 27px rgba(0,0,0,.25)!important}
.sn-card:before,.sn-footer:before,.sn-member:before,.sn-emotion-panel:before{background:linear-gradient(118deg,rgba(175,205,231,.12),transparent 27%,transparent 70%,rgba(50,174,193,.08))!important;opacity:.7!important}
.sn-chip{border-radius:999px!important;background:var(--sn-chrome)!important;color:#172434!important}
[data-testid="stMetric"]{border:1px solid rgba(105,126,145,.34)!important;border-radius:15px!important;overflow:hidden;background:linear-gradient(145deg,#1b2a3c 0%,#111c2a 52%,#1a293a 100%)!important;box-shadow:inset 0 1px 0 rgba(220,235,248,.10),0 6px 16px rgba(0,0,0,.22)!important}
[data-testid="stMetric"] *{color:#e7eef6!important}[data-testid="stMetricLabel"]{color:#9eafc1!important}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,[data-testid="stMain"] [data-baseweb="select"]>div{background:linear-gradient(145deg,#111d2b,#172638)!important;color:#e8eef6!important;border:1px solid rgba(112,139,164,.38)!important;border-radius:12px!important}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{border-color:#20aabd!important;box-shadow:0 0 0 2px rgba(34,169,189,.17),0 0 13px rgba(34,169,189,.10)!important}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,[data-testid="stFormSubmitButton"]>button{min-height:2.5rem;border:1px solid transparent!important;border-radius:13px!important;color:#f0f7fc!important;background:linear-gradient(145deg,rgba(255,255,255,.10),transparent 34%),linear-gradient(155deg,#287f98 0%,#1b617a 55%,#16465d 100%) padding-box,linear-gradient(130deg,#8caebf,#31566d,#7696a8) border-box!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 -6px 11px rgba(0,0,0,.18),0 4px 12px rgba(0,0,0,.20)!important;transition:transform .16s ease,filter .16s ease}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stLinkButton"] a:hover{transform:translateY(-1px);filter:brightness(1.12)}
[data-testid="stAlert"]{border-radius:13px!important;border:1px solid rgba(49,147,169,.27)!important;background:linear-gradient(145deg,#18283a,#101b29)!important;color:#dce8f3!important}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],[data-testid="stArrowVegaLiteChart"]{border:1px solid rgba(92,118,139,.23);border-radius:15px;overflow:hidden;background:rgba(8,16,27,.68)!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid rgba(106,128,147,.28);border-radius:13px;overflow:hidden}
html,body,button,input,textarea,select,[data-testid="stMarkdownContainer"],[data-testid="stSidebar"],[data-testid="stMain"]{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important}
h1,h2,h3,h4{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;color:#e8eef6!important;font-weight:700!important;letter-spacing:-.025em!important}
p,li,label,small,[data-testid="stCaptionContainer"],[data-testid="stMarkdownContainer"]{color:#c2cfdd}
a,[data-testid="stMarkdownContainer"] a{color:#61c5d7!important}
.sn-title{font-size:clamp(1.55rem,3vw,2.15rem)!important;font-weight:800!important;letter-spacing:-.04em!important;color:#eef4fa!important;text-shadow:0 1px 0 #0a111b}
.sn-desc{color:#aebdcb!important;font-size:.9rem!important;font-weight:500!important}
.sn-tag{color:#79cddd!important;font-size:.76rem!important;font-weight:800!important;letter-spacing:.14em!important}
.sn-avatar{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;border:1px solid #8fa5b8;background:linear-gradient(145deg,#25384b,#111c2a);color:#e7eef6!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.15),0 4px 12px rgba(0,0,0,.25)}
.sn-footer-title{font-weight:800;color:#dce7f1;letter-spacing:.12em}.sn-member-name{font-weight:700;color:#e1eaf3}.sn-member-role{color:#70c5d5;font-weight:600}.sn-advisor{color:#aebdcb}.sn-quote{color:#9dc8d5;font-size:1.25rem;font-weight:600}.sn-disclaimer{color:#8293a5;font-size:.75rem}
.auth-shell{max-width:560px;margin:4vh auto 1.1rem;text-align:center}.auth-heading{font-size:2rem;font-weight:800;color:#eaf1f8!important;letter-spacing:-.04em}.auth-sub,.auth-kicker{color:#a8b8c8!important;font-weight:500}
[data-testid="stSidebar"] *{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;color:#d5e0eb}
[data-testid="stSidebar"] [data-testid="stImage"] img{background:transparent!important;mix-blend-mode:screen;filter:drop-shadow(0 0 9px rgba(82,105,235,.24));object-fit:contain}
.sn-spotify-result{display:flex;align-items:center;justify-content:space-between;gap:14px;margin:7px 0;padding:12px 15px;text-decoration:none!important;border:1px solid rgba(29,185,84,.28);border-radius:13px;color:#e9f5ed!important;background:linear-gradient(145deg,#14251d,#101b19)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 6px 15px rgba(0,0,0,.18)}
.sn-spotify-result small{color:#a7c5b2!important}
*{font-style:normal!important;font-family:'Manrope',Arial,sans-serif!important}
@media(max-width:760px){.block-container{padding-left:.8rem!important;padding-right:.8rem!important}[data-testid="stMetric"]{padding:10px!important}.sn-spotify-result{align-items:flex-start;flex-direction:column}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
/* Spotify controls only: transparent inner area, no extra pale card. */
.st-key-sn-spotify-panel{margin-top:1rem;padding:.2rem 0!important;border:0!important;border-radius:0!important;background:transparent!important;box-shadow:none!important}
.st-key-sn-spotify-panel h4,.st-key-sn-spotify-panel h3{color:#f2faf4!important;font-family:'Circular Std','SpotifyMix','DM Sans',sans-serif!important;font-weight:800!important;letter-spacing:-.025em!important}
.st-key-sn-spotify-panel p,.st-key-sn-spotify-panel label,.st-key-sn-spotify-panel [data-testid="stCaptionContainer"]{color:#c2d6c8!important}
.st-key-sn-spotify-panel [data-testid="stBaseButton-secondary"],.st-key-sn-spotify-panel [data-testid="stFormSubmitButton"] button,.st-key-sn-spotify-panel [data-testid="stBaseButton-primary"],.st-key-sn-spotify-panel [data-testid="stLinkButton"] a{background:linear-gradient(145deg,#25e36f 0%,#1ed760 58%,#16b954 100%)!important;color:#071b0e!important;border:1px solid rgba(29,185,84,.65)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.42),0 4px 13px rgba(29,185,84,.18)!important;font-family:'Circular Std','SpotifyMix','DM Sans',sans-serif!important;font-weight:800!important}
.st-key-sn-spotify-panel input,.st-key-sn-spotify-panel textarea,.st-key-sn-spotify-panel [data-baseweb="select"]>div{background:linear-gradient(145deg,#101c19,#162820)!important;border-color:rgba(29,185,84,.34)!important;color:#edf8f0!important}
.st-key-sn-spotify-panel [data-testid="stExpander"]{background:linear-gradient(145deg,#14231c,#101b19)!important;border-color:rgba(29,185,84,.18)!important;box-shadow:none!important}
.st-key-sn-spotify-panel [data-testid="stAlert"]{background:linear-gradient(145deg,#14251c,#101c17)!important;border-color:rgba(29,185,84,.25)!important;color:#e0f1e5!important}
.st-key-sn-spotify-panel [data-testid="stMarkdownContainer"] *{font-family:'Circular Std','SpotifyMix','DM Sans',sans-serif!important}
@media(max-width:760px){.st-key-sn-spotify-panel{padding:.2rem 0!important}}
</style>
"""


def apply_premium_theme() -> None:
    """Apply shared Plotly defaults and responsive dark theme."""
    try:
        pio.templates["spektral_nabiz"] = go.layout.Template(
            layout=go.Layout(
                font={"family": "Manrope, Arial, sans-serif", "color": "#dce6f2"},
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#0b1420",
                colorway=["#7f9bb5", "#20aabd", "#536d83", "#a4b2be", "#236b82"],
                hoverlabel={"bgcolor": "#122033", "bordercolor": "#7595b3", "font": {"color": "#eef5fc"}},
                xaxis={"gridcolor": "rgba(110,155,195,.14)", "zerolinecolor": "rgba(110,155,195,.22)"},
                yaxis={"gridcolor": "rgba(110,155,195,.14)", "zerolinecolor": "rgba(110,155,195,.22)"},
            )
        )
        pio.templates.default = "spektral_nabiz"
    except Exception:
        pass
    st.markdown(CSS, unsafe_allow_html=True)
