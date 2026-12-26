"""Shared reflective obsidian, sapphire and chrome theme."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;400;500;600&family=Manrope:wght@300;400;500;600;700&family=DM+Sans:wght@400;500;600;700;800&display=swap');
:root{
 --sn-obsidian:#05080d;
 --sn-graphite:#111923;
 --sn-sapphire:#0d2946;
 --sn-sapphire-light:#245b86;
 --sn-chrome:linear-gradient(128deg,#f3f6fa 0%,#8593a4 14%,#e6edf5 27%,#536477 42%,#c7d2df 58%,#6b7b8d 75%,#eef3f8 100%);
 --sn-blue-metal:linear-gradient(132deg,#d8e8f8 0%,#4e81aa 14%,#122f4e 32%,#79add7 48%,#183b5c 66%,#bfdcf4 82%,#355a7d 100%);
 --sn-obsidian-metal:linear-gradient(145deg,#4a5664 0%,#111923 18%,#05080d 44%,#273442 62%,#080c12 82%,#34404d 100%);
}
/* Site genelinde Zeta karakterindeki yazı ailesi: dik, sade ve düzenli. */
html,body,[data-testid="stApp"],.stApp{
 background-color:var(--sn-obsidian)!important;
 color:#e8edf4!important;
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;
 font-weight:400!important;
}
.stApp *:not(svg):not(path):not([data-testid="stIconMaterial"]):not(.material-symbols-rounded):not(.material-icons){
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;
 font-weight:400!important;
}
.stApp h1,.stApp h2,.stApp h3,.sn-title,.sn-footer-title,.sn-member-name{
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;font-weight:400!important;
}
.stApp input,.stApp textarea,.stApp button,.stApp label,
.stApp [data-testid="stMarkdownContainer"],.stApp [data-testid="stCaptionContainer"]{
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;font-weight:400!important;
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
.sn-footer{text-align:center!important;padding:26px 24px!important}
.sn-footer-title{text-align:center!important;letter-spacing:.18em!important;margin-bottom:18px!important}
.sn-members{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))!important;gap:16px!important;align-items:stretch!important}
.sn-member{text-align:center!important;padding:18px!important}
.sn-member-name,.sn-member-role,.sn-member p,.sn-advisor,.sn-quote{text-align:center!important}
.sn-advisor,.sn-quote{margin:18px auto!important;max-width:900px!important}
.sn-quote{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.35rem!important;font-style:italic!important}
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
 color:#08090b!important;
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

/* Giriş ekranı da ana siteyle aynı dik Cormorant tipografisini kullanır. */
.auth-shell{max-width:560px;margin:4vh auto 1.1rem;text-align:center}
.auth-heading{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:2.35rem;font-weight:400!important;font-style:normal!important;color:#edf4fb!important;letter-spacing:.025em}
.auth-sub,.auth-kicker{font-family:'Cormorant Garamond',Georgia,serif!important;color:#a8bfd4!important;font-weight:400!important;font-style:normal!important}
/* Spotify is intentionally the only green-accented area. Keep its parent Zeta card dark. */
.st-key-sn-spotify-panel{
 margin-top:1rem;padding:.15rem 0!important;border:0!important;border-radius:0!important;
 background:transparent!important;box-shadow:none!important;
}
.st-key-sn-spotify-panel h4,.st-key-sn-spotify-panel h3{
 color:#f2faf4!important;font-family:'SpotifyMix','Circular Std','DM Sans',sans-serif!important;font-style:normal!important;
 font-weight:800!important;letter-spacing:-.025em!important;
}
.st-key-sn-spotify-panel p,.st-key-sn-spotify-panel label,
.st-key-sn-spotify-panel [data-testid="stCaptionContainer"]{color:#c2d6c8!important}
.st-key-sn-spotify-panel [data-testid="stBaseButton-secondary"],
.st-key-sn-spotify-panel [data-testid="stFormSubmitButton"] button,
.st-key-sn-spotify-panel [data-testid="stBaseButton-primary"],
.st-key-sn-spotify-panel [data-testid="stLinkButton"] a{
 background:linear-gradient(145deg,#25e36f 0%,#1ed760 58%,#16b954 100%)!important;
 color:#000000!important;border:1px solid rgba(29,185,84,.65)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.42),0 4px 13px rgba(29,185,84,.18)!important;
 font-family:'SpotifyMix','Circular Std','DM Sans',sans-serif!important;font-style:normal!important;font-weight:800!important;
}
.st-key-sn-spotify-panel input,.st-key-sn-spotify-panel textarea,
.st-key-sn-spotify-panel [data-baseweb="select"]>div{
 background:linear-gradient(145deg,#101c19,#162820)!important;
 border-color:rgba(29,185,84,.34)!important;color:#edf8f0!important;
}
.st-key-sn-spotify-panel [data-testid="stExpander"]{
 background:linear-gradient(145deg,#14231c,#101b19)!important;
 border-color:rgba(29,185,84,.18)!important;box-shadow:none!important;
}
.st-key-sn-spotify-panel [data-testid="stAlert"]{
 background:linear-gradient(145deg,#14251c,#101c17)!important;
 border-color:rgba(29,185,84,.25)!important;color:#e0f1e5!important;
}
.st-key-sn-spotify-panel [data-testid="stMarkdownContainer"] *,
.st-key-sn-spotify-panel button{
 font-family:'SpotifyMix','Circular Std','DM Sans',sans-serif!important;
 font-style:normal!important;
}
[data-testid="stSidebar"] [data-testid="stImage"] img{
 background:transparent!important;mix-blend-mode:screen;
 filter:drop-shadow(0 0 9px rgba(82,105,235,.24));object-fit:contain;
}
.sn-avatar{border-radius:50%!important;object-fit:cover!important;border:2px solid rgba(232,239,247,.92)!important;
 box-shadow:0 0 0 3px rgba(205,218,232,.10),0 5px 16px rgba(0,0,0,.62),0 0 16px rgba(177,202,226,.16)!important;
 display:inline-block!important;vertical-align:middle!important}
.sn-profile-avatar{display:flex;justify-content:center;align-items:center;margin:8px 0 12px}
.sn-title,.sn-desc,.sn-tag{color:#08090b!important;text-shadow:none!important;font-style:normal!important}
.sn-title{font-weight:300!important;letter-spacing:.14em!important}

</style>
"""


def apply_premium_theme() -> None:
    """Apply shared Plotly defaults and the responsive material design."""
    try:
        pio.templates["spektral_nabiz"] = go.layout.Template(
            layout=go.Layout(
                font={"family": "Manrope, Arial, sans-serif", "color": "#dce6f2"},
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#091321",
                colorway=["#dce8f4", "#80b8e5", "#547fa6", "#aab7c6", "#2e6d9f"],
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
