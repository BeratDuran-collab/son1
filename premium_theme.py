"""Shared reflective obsidian, sapphire and chrome theme."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
:root{
 --sn-silver:#dfe5ea;
 --sn-silver-light:#f5f7f9;
 --sn-graphite:#34414d;
 --sn-blue:#315d78;
 --sn-cyan:#20a9bd;
 --sn-chrome:linear-gradient(125deg,#ffffff 0%,#9caab7 16%,#f4f7f9 32%,#8493a1 48%,#e6edf2 66%,#8e9dab 82%,#ffffff 100%);
}
html,body,[data-testid="stApp"],.stApp{
 color:#26333e!important;
 background-color:#dce3e9!important;
 font-family:'Manrope',Arial,sans-serif!important;
}
.stApp{
 background:
  radial-gradient(ellipse 1000px 560px at 86% -8%,rgba(57,183,201,.22),transparent 67%),
  radial-gradient(ellipse 850px 520px at 7% 0%,rgba(255,255,255,.96),transparent 68%),
  linear-gradient(115deg,transparent 0 36%,rgba(255,255,255,.62) 43%,transparent 51%),
  repeating-linear-gradient(90deg,rgba(65,83,99,.018) 0 1px,transparent 1px 4px),
  linear-gradient(180deg,#edf1f4 0%,#d0d8df 52%,#e5eaee 100%)!important;
 background-attachment:fixed!important;
}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],.main .block-container,
[data-testid="stMain"]>div{background:transparent!important}
.block-container{max-width:1660px;padding-top:1.25rem;padding-bottom:3rem}
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stBottom"],
[data-testid="stStatusWidget"]{background:transparent!important}
[data-testid="stSidebar"],[data-testid="stSidebarContent"]{
 background:
  linear-gradient(120deg,rgba(255,255,255,.72),transparent 38%),
  linear-gradient(155deg,#e9eef2 0%,#c2ccd5 54%,#dce3e9 100%)!important;
 border-right:1px solid rgba(75,96,115,.30);
 box-shadow:7px 0 28px rgba(43,60,76,.12);
}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],
[data-testid="stExpander"]{
 border:1px solid transparent!important;border-radius:16px!important;
 background:
  linear-gradient(145deg,rgba(255,255,255,.98),rgba(229,235,240,.98) 56%,rgba(204,214,223,.98)) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.98),
  inset 0 -12px 20px rgba(71,88,104,.08),0 10px 26px rgba(49,66,82,.14)!important;
}
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{
 border:1px solid transparent!important;border-radius:16px!important;
 background:
  radial-gradient(ellipse at 92% 0%,rgba(39,174,193,.15),transparent 48%),
  linear-gradient(145deg,rgba(255,255,255,.88),transparent 30%),
  linear-gradient(155deg,#f4f7f9 0%,#cbd5de 55%,#e8edf1 100%) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.95),
  inset 0 -12px 20px rgba(75,91,107,.08),0 10px 25px rgba(52,68,84,.13)!important;
}
.sn-banner{
 border-radius:17px!important;
 background:linear-gradient(145deg,rgba(255,255,255,.52),transparent 30%),
  linear-gradient(115deg,#f7f9fa 0%,#aab6c1 19%,#eef2f5 37%,#8796a3 55%,#e2e8ed 75%,#aebbc6 100%)!important;
 box-shadow:inset 0 1px 0 #fff, inset 0 -14px 22px rgba(55,71,86,.13),0 13px 30px rgba(50,67,83,.16)!important;
}
.sn-card:before,.sn-footer:before,.sn-member:before,.sn-emotion-panel:before{
 background:linear-gradient(118deg,rgba(255,255,255,.30),transparent 26%,transparent 70%,rgba(50,174,193,.09))!important;
 opacity:.72!important;
}
.sn-chip{border-radius:999px!important;background:var(--sn-chrome)!important;color:#26333e!important}
[data-testid="stMetric"]{
 border:1px solid rgba(105,126,145,.38)!important;border-radius:14px!important;overflow:hidden;
 background:linear-gradient(145deg,#fbfcfd 0%,#d2dbe3 52%,#f0f3f6 100%)!important;
 box-shadow:inset 0 1px 0 #fff,0 7px 18px rgba(49,65,82,.13)!important;
}
[data-testid="stMetric"] *{color:#202b35!important}
[data-testid="stMetricLabel"]{color:#586875!important}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,
[data-testid="stMain"] [data-baseweb="select"]>div{
 background:linear-gradient(145deg,#ffffff,#e6edf2)!important;
 color:#26333e!important;border:1px solid rgba(91,112,132,.45)!important;
 border-radius:12px!important;
}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{
 border-color:#22a9bd!important;box-shadow:0 0 0 2px rgba(34,169,189,.18),0 0 15px rgba(34,169,189,.12)!important;
}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,
[data-testid="stFormSubmitButton"]>button{
 min-height:2.55rem;border:1px solid transparent!important;border-radius:13px!important;
 color:#f8fcfd!important;
 background:linear-gradient(145deg,rgba(255,255,255,.34),transparent 34%),
  linear-gradient(155deg,#31aabd 0%,#19788e 54%,#15576b 100%) padding-box,
  linear-gradient(130deg,#f1fdff,#53c6d9,#587d90) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.55),inset 0 -7px 12px rgba(0,0,0,.13),
  0 5px 14px rgba(30,105,128,.18)!important;
 transition:transform .16s ease,filter .16s ease;
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stLinkButton"] a:hover{
 transform:translateY(-1px);filter:brightness(1.08)
}
[data-testid="stAlert"]{
 border-radius:13px!important;border:1px solid rgba(49,147,169,.30)!important;
 background:linear-gradient(145deg,#f8fbfc,#dce9ed)!important;color:#30434f!important;
}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],[data-testid="stArrowVegaLiteChart"]{
 border:1px solid rgba(92,118,139,.25);border-radius:15px;overflow:hidden;
 background:rgba(246,249,251,.7)!important;
}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid rgba(106,128,147,.32);border-radius:13px;overflow:hidden}
h1,h2,h3,h4,[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li,
[data-testid="stSidebar"] *{font-family:'Manrope',Arial,sans-serif!important;font-style:normal!important;color:#293844}
h1,h2,h3{font-weight:700!important;letter-spacing:-.025em!important}
p,li,small,label{font-weight:400}
a,[data-testid="stMarkdownContainer"] a{color:#087f96!important}
.sn-spotify-result{
 display:flex;align-items:center;justify-content:space-between;gap:14px;margin:8px 0;padding:13px 16px;
 text-decoration:none!important;border:1px solid transparent;border-radius:13px;color:#26333e!important;
 background:linear-gradient(145deg,#fbfcfd,#dce7ed) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 #fff,0 7px 18px rgba(49,65,82,.12);
}
.sn-spotify-result small{color:#526b7b!important}
*{font-style:normal!important;font-family:'Manrope','Arial',sans-serif!important}
@media(max-width:760px){
 .block-container{padding-left:.8rem!important;padding-right:.8rem!important}
 [data-testid="stMetric"]{padding:10px!important}
 .sn-spotify-result{align-items:flex-start;flex-direction:column}
}
@media(prefers-reduced-motion:reduce){
 *,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}
}
</style>
"""


def apply_premium_theme() -> None:
    """Apply shared Plotly defaults and the responsive material design."""
    try:
        pio.templates["spektral_nabiz"] = go.layout.Template(
            layout=go.Layout(
                font={"family": "Manrope, Arial, sans-serif", "color": "#26333e"},
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#091321",
                colorway=["#b8c3ce", "#36b3cb", "#6c879c", "#8799a8", "#1b6c87"],
                hoverlabel={"bgcolor": "#122033", "bordercolor": "#7595b3", "font": {"color": "#eef5fc"}},
                xaxis={"gridcolor": "rgba(110,155,195,.14)", "zerolinecolor": "rgba(160,190,220,.28)"},
                yaxis={"gridcolor": "rgba(110,155,195,.14)", "zerolinecolor": "rgba(160,190,220,.28)"},
            )
        )
        pio.templates.default = "spektral_nabiz"
    except Exception:
        # A theme failure must never interrupt EKG acquisition or analysis.
        pass
    st.markdown(CSS, unsafe_allow_html=True)
