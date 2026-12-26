"""Shared reflective obsidian, sapphire and chrome theme."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
:root{
 --sn-obsidian:#05080d;
 --sn-graphite:#111923;
 --sn-sapphire:#0d2946;
 --sn-sapphire-light:#245b86;
 --sn-chrome:linear-gradient(128deg,#f3f6fa 0%,#8593a4 14%,#e6edf5 27%,#536477 42%,#c7d2df 58%,#6b7b8d 75%,#eef3f8 100%);
 --sn-blue-metal:linear-gradient(132deg,#d8e8f8 0%,#4e81aa 14%,#122f4e 32%,#79add7 48%,#183b5c 66%,#bfdcf4 82%,#355a7d 100%);
 --sn-obsidian-metal:linear-gradient(145deg,#4a5664 0%,#111923 18%,#05080d 44%,#273442 62%,#080c12 82%,#34404d 100%);
}
html,body,[data-testid="stApp"],.stApp{
 background-color:var(--sn-obsidian)!important;
 color:#e8edf4!important;
}
.stApp{
 background:
  radial-gradient(ellipse 950px 520px at 88% -5%,rgba(25,91,145,.22),transparent 68%),
  radial-gradient(ellipse 780px 460px at 8% 8%,rgba(191,207,226,.10),transparent 67%),
  linear-gradient(115deg,transparent 0 37%,rgba(201,221,240,.035) 42%,transparent 49%),
  repeating-linear-gradient(90deg,rgba(215,229,244,.012) 0 1px,transparent 1px 4px),
  linear-gradient(180deg,#111a25 0%,#060a10 42%,#090e15 72%,#03060a 100%)!important;
 background-attachment:scroll!important;
}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],.main .block-container,
[data-testid="stMain"]>div{background:transparent!important}
.block-container{max-width:1660px;padding-top:1.35rem;padding-bottom:3.2rem}
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stBottom"],
[data-testid="stStatusWidget"]{background:transparent!important}
[data-testid="stSidebar"],[data-testid="stSidebarContent"]{
 background:
  linear-gradient(118deg,transparent 0 39%,rgba(224,237,250,.055) 47%,transparent 54%),
  repeating-linear-gradient(90deg,rgba(210,225,240,.014) 0 1px,transparent 1px 4px),
  linear-gradient(155deg,#1b2633 0%,#0a111b 44%,#05090f 100%)!important;
 border-right:1px solid rgba(177,202,226,.42);
 box-shadow:8px 0 36px rgba(0,0,0,.48);
}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],
[data-testid="stExpander"]{
 border:1px solid transparent!important;
 border-radius:16px!important;
 background:
  linear-gradient(150deg,rgba(32,45,60,.94),rgba(10,16,24,.98) 58%,rgba(19,29,41,.96)) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(244,249,255,.14),
  inset 0 -18px 28px rgba(0,0,0,.28),0 15px 34px rgba(0,0,0,.34)!important;
}
[data-testid="stMetric"]{
 border:1px solid rgba(181,207,232,.48)!important;
 border-radius:14px!important;
 overflow:hidden;
 background:
  linear-gradient(145deg,rgba(216,230,244,.16),transparent 30%),
  linear-gradient(155deg,#23364a 0%,#101c2a 44%,#0b111a 100%)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.22),
  inset 0 -13px 20px rgba(0,0,0,.35),0 8px 24px rgba(0,0,0,.36)!important;
}
/* Shared deep-material treatment for the existing custom components. */
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{
 border:1px solid transparent!important;
 border-radius:16px!important;
 background:
  radial-gradient(ellipse at 92% 0%,rgba(77,139,190,.16),transparent 48%),
  linear-gradient(145deg,rgba(218,235,250,.075),transparent 28%),
  linear-gradient(155deg,#1b2938 0%,#0b121b 54%,#111d2a 100%) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.16),
  inset 0 -16px 26px rgba(0,0,0,.30),0 13px 30px rgba(0,0,0,.36)!important;
}
.sn-banner{
 border-radius:17px!important;
 background:
  linear-gradient(145deg,rgba(255,255,255,.42),transparent 25%),
  linear-gradient(115deg,#f1f5f9 0%,#aab5c1 18%,#e1e7ee 34%,#596777 52%,#c7d2df 70%,#778697 86%,#eef3f8 100%)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.72),
  inset 0 -15px 24px rgba(0,0,0,.20),0 14px 34px rgba(0,0,0,.38)!important;
}
.sn-card:before,.sn-footer:before,.sn-member:before,.sn-emotion-panel:before{
 background:linear-gradient(118deg,rgba(255,255,255,.16),transparent 23%,transparent 70%,rgba(120,177,221,.08))!important;
 opacity:.72!important;
}
.sn-chip{
 border-radius:999px!important;
 background:var(--sn-chrome)!important;
}
.stTextInput input,.stNumberInput input,.stTextArea textarea,
[data-baseweb="select"]>div,[data-testid="stDateInput"] input{
 border-radius:13px!important;
}
[data-testid="stCheckbox"],[data-testid="stRadio"],[data-testid="stMultiSelect"]{
 accent-color:#80b8e5;
}
[data-testid="stMetric"] *{color:#edf4fb!important}
[data-testid="stMetricLabel"]{color:#aebfd0!important}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"]{
 border:1px solid rgba(116,155,190,.28);
 border-radius:15px;overflow:hidden;
 background:linear-gradient(145deg,rgba(28,51,73,.28),rgba(6,11,17,.52));
}
[data-testid="stDataFrame"],[data-testid="stTable"]{
 border:1px solid rgba(166,194,220,.36);border-radius:13px;overflow:hidden;
}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,
[data-testid="stFormSubmitButton"]>button{
 min-height:2.55rem;border:1px solid transparent!important;border-radius:13px!important;
 color:#edf4fb!important;
 background:
  linear-gradient(145deg,rgba(228,241,253,.16),transparent 32%),
  linear-gradient(155deg,#315577 0%,#142b43 42%,#0a1726 100%) padding-box,
  var(--sn-blue-metal) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.24),
  inset 0 -9px 16px rgba(0,0,0,.28),0 6px 17px rgba(0,0,0,.34)!important;
 transition:transform .16s ease,border-color .16s ease,filter .16s ease;
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stLinkButton"] a:hover{
 transform:translateY(-1px);filter:brightness(1.10);
 border-color:rgba(198,225,248,.88)!important;
}
.stButton>button:active,.stDownloadButton>button:active{transform:translateY(0)}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,
[data-testid="stMain"] [data-baseweb="select"]>div{
 background:linear-gradient(145deg,#172332,#0b121b)!important;
 color:#edf4fb!important;border-color:rgba(130,164,195,.62)!important;
 border-radius:12px!important;
}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{
 border-color:#83b9e3!important;
 box-shadow:0 0 0 1px rgba(91,163,216,.45),0 0 18px rgba(55,128,183,.13)!important;
}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary:hover{border-radius:14px!important}
[data-testid="stAlert"]{
 border-radius:13px!important;border:1px solid rgba(133,169,201,.48)!important;
 background:linear-gradient(145deg,rgba(33,52,72,.92),rgba(12,20,30,.96))!important;
}
h1,h2,h3{color:#e9f0f7!important}
a,[data-testid="stMarkdownContainer"] a{color:#9bc9ed}
.sn-spotify-result{
 display:flex;align-items:center;justify-content:space-between;gap:14px;
 margin:8px 0;padding:13px 16px;text-decoration:none!important;
 border:1px solid transparent;border-radius:13px;color:#edf4fb!important;
 background:linear-gradient(145deg,rgba(228,241,253,.12),transparent 32%),
  linear-gradient(155deg,#21354a,#0a121c 75%) padding-box,var(--sn-chrome) border-box;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.15),0 8px 20px rgba(0,0,0,.26);
}
.sn-spotify-result span{font-weight:600}
.sn-spotify-result small{color:#a8bfd4}
@media(hover:hover){
 [data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:rgba(179,210,238,.65)!important}
}
@media(max-width:760px){
 .block-container{padding-left:.8rem!important;padding-right:.8rem!important}
 [data-testid="stMetric"]{padding:10px!important}
 .sn-spotify-result{align-items:flex-start;flex-direction:column}
}
@media(prefers-reduced-motion:reduce){
 *,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;
 animation-iteration-count:1!important;transition-duration:.01ms!important}
}

/* 2026 UX refresh: brighter silver surfaces, restrained cyan and readable typography. */
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');
:root{
 --sn-obsidian:#dce2e8;
 --sn-graphite:#aeb8c3;
 --sn-sapphire:#245b78;
 --sn-sapphire-light:#63b9d1;
}
html,body,[data-testid="stApp"],.stApp{
 color:#202a34!important;
 background-color:#dce2e8!important;
}
.stApp{
 background:
  radial-gradient(ellipse 1000px 520px at 82% -8%,rgba(95,190,211,.28),transparent 68%),
  radial-gradient(ellipse 800px 460px at 8% 4%,rgba(255,255,255,.88),transparent 66%),
  linear-gradient(115deg,transparent 0 37%,rgba(255,255,255,.55) 43%,transparent 50%),
  repeating-linear-gradient(90deg,rgba(75,91,108,.025) 0 1px,transparent 1px 4px),
  linear-gradient(180deg,#e8edf1 0%,#cbd3dc 55%,#e0e5ea 100%)!important;
}
[data-testid="stSidebar"],[data-testid="stSidebarContent"]{
 background:
  linear-gradient(125deg,rgba(255,255,255,.55),transparent 36%),
  linear-gradient(155deg,#d4dce4 0%,#aeb9c5 50%,#cbd4dd 100%)!important;
 border-right:1px solid rgba(71,91,110,.35);
 box-shadow:5px 0 24px rgba(42,55,68,.12);
}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],[data-testid="stExpander"]{
 background:
  linear-gradient(145deg,rgba(255,255,255,.96),rgba(222,229,236,.97) 58%,rgba(199,210,221,.96)) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.95),inset 0 -10px 20px rgba(76,94,112,.08),0 10px 25px rgba(53,69,85,.13)!important;
}
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{
 background:
  radial-gradient(ellipse at 92% 0%,rgba(84,190,213,.18),transparent 48%),
  linear-gradient(145deg,rgba(255,255,255,.88),transparent 28%),
  linear-gradient(155deg,#e8edf1 0%,#cbd4dd 54%,#e2e7ec 100%) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.9),inset 0 -12px 20px rgba(77,93,110,.08),0 10px 25px rgba(52,68,84,.13)!important;
}
[data-testid="stMetric"]{
 background:linear-gradient(145deg,#f8fafb 0%,#cbd5df 52%,#eef2f5 100%)!important;
 box-shadow:inset 0 1px 0 #fff,0 7px 18px rgba(49,65,82,.13)!important;
}
[data-testid="stMetric"] *{color:#202b35!important}
[data-testid="stMetricLabel"]{color:#586875!important}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,[data-testid="stMain"] [data-baseweb="select"]>div{
 background:linear-gradient(145deg,#fbfcfd,#e2e8ed)!important;
 color:#202a34!important;
 border-color:rgba(91,112,132,.48)!important;
}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{
 border-color:#27a9c4!important;
 box-shadow:0 0 0 2px rgba(39,169,196,.18),0 0 15px rgba(39,169,196,.12)!important;
}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,[data-testid="stFormSubmitButton"]>button{
 color:#f8fcfd!important;
 background:linear-gradient(145deg,rgba(255,255,255,.35),transparent 34%),linear-gradient(155deg,#279bb4 0%,#17657f 55%,#16465d 100%) padding-box,linear-gradient(130deg,#eafaff,#55c4d9,#47758c) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.5),inset 0 -7px 12px rgba(0,0,0,.13),0 5px 14px rgba(30,105,128,.18)!important;
}
h1,h2,h3,h4,[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li,
[data-testid="stSidebar"] *{color:#26333e!important}
a,[data-testid="stMarkdownContainer"] a{color:#087f9b!important}
[data-testid="stAlert"]{
 background:linear-gradient(145deg,#f5fafc,#dce8ed)!important;
 border-color:rgba(49,147,169,.35)!important;
}
[data-testid="stPlotlyChart"]{background:rgba(246,249,251,.55)!important;border-color:rgba(92,118,139,.22)!important}
.sn-spotify-result{
 background:linear-gradient(145deg,#f8fbfc,#dce7ed) padding-box,var(--sn-chrome) border-box!important;
 color:#26333e!important;
}
.sn-spotify-result small{color:#526b7b!important}
*{font-style:normal!important;font-family:'Manrope','Arial',sans-serif!important;letter-spacing:normal!important}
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
