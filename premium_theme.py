"""Restored graphite, chrome and Cormorant Garamond theme based on son1-main (2)."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;400;500;600;700&display=swap');
:root{
 --sn-obsidian:#050506;
 --sn-graphite:#101215;
 --sn-sapphire:#17191d;
 --sn-sapphire-light:#555d67;
 --sn-chrome:linear-gradient(135deg,#f4f6f9 0%,#9097a1 16%,#e3e6ea 32%,#5f666f 50%,#cfd4da 66%,#737a84 82%,#eef1f4 100%);
 --sn-blue-metal:linear-gradient(135deg,#f4f6f9 0%,#9097a1 16%,#e3e6ea 32%,#5f666f 50%,#cfd4da 66%,#737a84 82%,#eef1f4 100%);
 --sn-obsidian-metal:linear-gradient(160deg,#1d2025 0%,#101215 55%,#16191d 100%);
}
/* Site genelinde Zeta karakterindeki yazı ailesi: dik, sade ve düzenli. */
html,body,[data-testid="stApp"],.stApp{
 background-color:var(--sn-obsidian)!important;
 color:#e8edf4!important;
 font-family:'Cormorant Garamond',Arial,sans-serif!important;
 font-style:normal!important;
 font-weight:300!important;
 letter-spacing:.012em!important;
}
.stApp *:not(svg):not(path):not([data-testid="stIconMaterial"]):not(.material-symbols-rounded):not(.material-icons){
 font-family:'Cormorant Garamond',Arial,sans-serif!important;
 font-style:normal!important;
 font-weight:300!important;
}
.stApp h1,.stApp h2,.stApp h3,.sn-title,.sn-footer-title,.sn-member-name,.sn-hz,.auth-heading{
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;font-weight:400!important;
}
.stApp input,.stApp textarea,.stApp button,.stApp label,
.stApp [data-testid="stMarkdownContainer"],.stApp [data-testid="stCaptionContainer"]{
 font-family:'Cormorant Garamond',Arial,sans-serif!important;
 font-style:normal!important;font-weight:300!important;
}
.stApp{
 background:
  linear-gradient(115deg,transparent 0 36%,rgba(255,255,255,.045) 42%,transparent 48%,transparent 100%),
  linear-gradient(65deg,transparent 0 58%,rgba(190,200,215,.035) 64%,transparent 70%),
  radial-gradient(1100px 520px at 12% -8%,rgba(255,255,255,.085),transparent 62%),
  radial-gradient(900px 480px at 100% 0%,rgba(165,175,190,.055),transparent 60%),
  repeating-linear-gradient(90deg,rgba(255,255,255,.012) 0 1px,transparent 1px 3px),
  linear-gradient(180deg,#0e0f12 0%,#050506 40%,#0b0c0f 72%,#030304 100%)!important;
 background-attachment:fixed!important;
}
[data-testid="stMain"],[data-testid="stMainBlockContainer"],.main .block-container,
[data-testid="stMain"]>div{background:transparent!important}
.block-container{max-width:1660px;padding-top:1.35rem;padding-bottom:3.2rem}
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stBottom"],
[data-testid="stStatusWidget"]{background:transparent!important}
[data-testid="stSidebar"],[data-testid="stSidebarContent"]{
 background:
  linear-gradient(118deg,transparent 0 39%,rgba(255,255,255,.045) 47%,transparent 54%),
  repeating-linear-gradient(90deg,rgba(255,255,255,.014) 0 1px,transparent 1px 4px),
  linear-gradient(155deg,#1a1d21 0%,#0a0b0d 85%,#050506 100%)!important;
 border-right:1px solid rgba(177,202,226,.42);
 box-shadow:8px 0 36px rgba(0,0,0,.48);
}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],
[data-testid="stExpander"]{
 border:1px solid transparent!important;
 border-radius:9px!important;
 background:
  linear-gradient(160deg,#1b1e22,#0f1113 60%,#15181b) padding-box,
  var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 10px 28px rgba(0,0,0,.48)!important;
}
[data-testid="stMetric"]{
 position:relative;overflow:hidden;padding:14px 16px!important;
 border:1px solid #f0f2f5!important;border-radius:7px!important;
 background:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%)!important;
 box-shadow:inset 0 1px 0 #fff,inset 0 -12px 20px rgba(0,0,0,.12),0 8px 22px rgba(0,0,0,.55)!important;
}
/* Arşivdeki özgün kart dili: Cormorant Garamond gövde metni, Cormorant başlıklar ve nötr krom kenarlar. */
.sn-footer{text-align:center!important;padding:26px 22px 18px!important;border-radius:10px!important}
.sn-footer-title{text-align:center!important;letter-spacing:.38em!important;font-size:11px!important;margin-bottom:16px!important;color:#b8bfc8!important}
.sn-members{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))!important;gap:14px!important;align-items:stretch!important}
.sn-member{text-align:left!important;padding:14px 16px!important;border-radius:8px!important;position:relative!important;overflow:hidden!important}
.sn-member-name{display:block!important;font-size:1.35rem!important;letter-spacing:.05em!important;background:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%)!important;-webkit-background-clip:text!important;background-clip:text!important;color:transparent!important}
.sn-member-role{font-size:.7rem!important;letter-spacing:.16em!important;text-transform:uppercase!important;color:#aab2bc!important;margin:2px 0 8px!important}
.sn-member p{font-size:.84rem!important;color:#c3c9d0!important;line-height:1.55!important;margin:0!important}
.sn-member-name,.sn-member-role,.sn-member p{text-align:left!important}
.sn-advisor,.sn-quote{text-align:center!important;margin:18px auto!important;max-width:900px!important}
.sn-advisor{font-size:.9rem!important;color:#c9ced5!important}
.sn-advisor b{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.25rem!important;font-weight:500!important;color:#f1f3f5!important}
.sn-quote{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.7rem!important;font-style:normal!important;letter-spacing:.04em!important;background:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%)!important;-webkit-background-clip:text!important;background-clip:text!important;color:transparent!important}
.sn-quote small{display:block!important;font-family:'Cormorant Garamond',Arial,sans-serif!important;font-style:normal!important;font-size:.72rem!important;letter-spacing:.2em!important;color:#8f98a3!important;margin-top:4px!important;-webkit-text-fill-color:#8f98a3!important}
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel,.zeta-chat-heading{
 border:1px solid transparent!important;
 border-radius:9px!important;
 background:linear-gradient(160deg,#1d2024,#101214 55%,#16191d) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 10px 28px rgba(0,0,0,.48)!important;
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
 background:linear-gradient(118deg,rgba(255,255,255,.16),transparent 23%,transparent 70%,rgba(255,255,255,.07))!important;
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
 accent-color:#c4cbd3;
}
[data-testid="stMetric"] *{color:#0b0c0e!important}
[data-testid="stMetricLabel"]{color:#30353b!important}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"]{
 border:1px solid rgba(170,178,188,.24);
 border-radius:15px;overflow:hidden;
 background:linear-gradient(160deg,#17191d,#0b0c0e);
}
[data-testid="stDataFrame"],[data-testid="stTable"]{
 border:1px solid rgba(170,178,188,.30);border-radius:13px;overflow:hidden;
}
.stButton>button,.stDownloadButton>button,[data-testid="stLinkButton"] a,
[data-testid="stFormSubmitButton"]>button{
 min-height:2.45rem;border:1px solid #f4f6f8!important;border-radius:5px!important;
 color:#0c0e11!important;
 background:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%)!important;
 box-shadow:inset 0 1px 0 #fff,0 5px 16px rgba(0,0,0,.58)!important;
 font-weight:500!important;letter-spacing:.04em!important;
 transition:transform .16s ease,border-color .16s ease,filter .16s ease;
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stLinkButton"] a:hover{
 transform:translateY(-1px);filter:brightness(1.10);
 border-color:rgba(230,234,239,.88)!important;
}
.stButton>button:active,.stDownloadButton>button:active{transform:translateY(0)}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,
[data-testid="stMain"] [data-baseweb="select"]>div{
 background:linear-gradient(160deg,#1d2024,#0f1113)!important;
 color:#eceff2!important;border:1px solid #565e68!important;
 border-radius:5px!important;
}
[data-testid="stMain"] input:focus,[data-testid="stMain"] textarea:focus{
 border-color:#b9c0c8!important;
 box-shadow:0 0 0 1px rgba(190,198,208,.30),0 0 18px rgba(190,198,208,.10)!important;
}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary:hover{border-radius:14px!important}
[data-testid="stAlert"]{
 border-radius:7px!important;border:1px solid #646c76!important;
 background:linear-gradient(160deg,#23272c,#131518)!important;
}
h1,h2,h3{color:#e9f0f7!important}
a,[data-testid="stMarkdownContainer"] a{color:#c5cbd2}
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
 [data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:rgba(210,216,224,.55)!important}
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
/* Specificity override: auth-shell headings must use the original Cormorant face. */
.stApp .auth-heading{font-family:'Cormorant Garamond',Georgia,serif!important;font-style:normal!important;font-weight:400!important;}
.auth-shell{max-width:560px;margin:4vh auto 1.1rem;text-align:center}
.auth-kicker{font-family:'Cormorant Garamond',Arial,sans-serif!important;font-size:10px!important;letter-spacing:.35em!important;color:#c3cad2!important;font-weight:300!important}
.auth-heading{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:2.6rem!important;font-weight:300!important;font-style:normal!important;color:#f0f2f4!important;letter-spacing:.015em!important;margin-top:9px!important}
.auth-sub{font-family:'Cormorant Garamond',Arial,sans-serif!important;font-size:12px!important;color:#9da5af!important;font-weight:300!important;letter-spacing:.035em!important;line-height:1.7!important}
.sn-frequency-readout,.sn-phase-status{
 position:relative!important;overflow:hidden!important;margin:0 0 14px!important;padding:16px 18px!important;
 border:1.5px solid transparent!important;border-radius:9px!important;
 background:linear-gradient(160deg,#1d2024,#101214 55%,#16191d) padding-box,var(--sn-chrome) border-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 10px 28px rgba(0,0,0,.48)!important;
}
.sn-frequency-readout:before,.sn-phase-status:before{
 content:"";position:absolute;inset:0;pointer-events:none;
 background:linear-gradient(115deg,rgba(255,255,255,.16),rgba(255,255,255,.035) 22%,transparent 42%,transparent 72%,rgba(255,255,255,.06));
 opacity:.65!important;
}
.sn-frequency-readout span,.sn-phase-status span{
 position:relative;display:block;font-family:'Cormorant Garamond',Arial,sans-serif!important;
 font-size:9px!important;letter-spacing:.22em!important;color:#9da5af!important;text-transform:uppercase!important;
}
.sn-frequency-readout strong{
 position:relative;display:block;margin:3px 0 2px;
 font-family:'Cormorant Garamond',Georgia,serif!important;font-size:2.6rem!important;
 line-height:1.05!important;font-weight:400!important;letter-spacing:.04em!important;
 background:linear-gradient(150deg,#f1f3f5 0%,#c3c8ce 28%,#858c95 52%,#d4d9df 75%,#8a919a 100%);
 -webkit-background-clip:text;background-clip:text;color:transparent!important;
}
.sn-frequency-readout strong small{display:inline!important;font-family:'Cormorant Garamond',Arial,sans-serif!important;font-size:.85rem!important;color:#aeb6c0!important;-webkit-text-fill-color:#aeb6c0}
.sn-frequency-readout p{position:relative;margin:4px 0 0!important;color:#c3c9d0!important;font-size:.84rem!important;line-height:1.55!important}
.sn-phase-status b{position:relative;display:block;margin:3px 0;font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.7rem!important;font-weight:400!important;color:#e6e9ed!important}
.sn-phase-status small{position:relative;display:block;color:#9da5af!important;font-size:.78rem!important;line-height:1.5!important}
/* Yeni Spotify bileşeni de arşivdeki nötr krom ve Cormorant Garamond tipografisine uyar. */
.st-key-sn-spotify-panel{margin-top:1rem;padding:.15rem 0!important;border:0!important;border-radius:0!important;background:transparent!important;box-shadow:none!important}
.st-key-sn-spotify-panel h4,.st-key-sn-spotify-panel h3{color:#e9ecef!important;font-family:'Cormorant Garamond',Georgia,serif!important;font-style:normal!important;font-weight:400!important;letter-spacing:.04em!important}
.st-key-sn-spotify-panel p,.st-key-sn-spotify-panel label,.st-key-sn-spotify-panel [data-testid="stCaptionContainer"]{color:#c3c9d0!important}
.st-key-sn-spotify-panel [data-testid="stBaseButton-secondary"],.st-key-sn-spotify-panel [data-testid="stFormSubmitButton"] button,.st-key-sn-spotify-panel [data-testid="stBaseButton-primary"],.st-key-sn-spotify-panel [data-testid="stLinkButton"] a{background:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%)!important;color:#0c0e11!important;border:1px solid #f4f6f8!important;box-shadow:inset 0 1px 0 #fff,0 5px 16px rgba(0,0,0,.58)!important;font-family:'Cormorant Garamond',Arial,sans-serif!important;font-style:normal!important;font-weight:500!important}
.st-key-sn-spotify-panel input,.st-key-sn-spotify-panel textarea,.st-key-sn-spotify-panel [data-baseweb="select"]>div{background:linear-gradient(160deg,#1d2024,#0f1113)!important;border-color:#565e68!important;color:#eceff2!important}
.st-key-sn-spotify-panel [data-testid="stExpander"],.st-key-sn-spotify-panel [data-testid="stAlert"]{background:linear-gradient(160deg,#1b1e22,#0f1113)!important;border:1px solid #555e68!important;box-shadow:none!important}
.st-key-sn-spotify-panel [data-testid="stMarkdownContainer"] *,.st-key-sn-spotify-panel button{font-family:'Cormorant Garamond',Arial,sans-serif!important;font-style:normal!important}
[data-testid="stSidebar"] [data-testid="stImage"] img{
 background:transparent!important;mix-blend-mode:screen;
 filter:drop-shadow(0 0 9px rgba(190,198,208,.12));object-fit:contain;
}
.sn-avatar{border-radius:50%!important;object-fit:cover!important;border:2px solid rgba(232,239,247,.92)!important;
 box-shadow:0 0 0 3px rgba(205,218,232,.10),0 5px 16px rgba(0,0,0,.62),0 0 16px rgba(210,216,224,.12)!important;
 display:inline-block!important;vertical-align:middle!important}
.sn-profile-avatar{display:flex;justify-content:center;align-items:center;margin:8px 0 12px}
.sn-title,.sn-desc,.sn-tag{color:#08090b!important;text-shadow:none!important;font-style:normal!important}
.sn-title{font-weight:300!important;letter-spacing:.14em!important}


/* Üst navigasyon: işlevleri koruyarak yaklaşık %40 daha kompakt ölçüler. */
.st-key-sn-topnav{margin:5px 0 14px!important;padding:8px 16px!important}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{gap:7px!important}
.st-key-sn-topnav .stButton>button{min-height:25px!important;padding:4px 9px!important;font-size:10px!important;line-height:1.05!important}
.st-key-sn-topnav .sn-nav-profile,.st-key-sn-topnav .sn-nav-brand{min-height:25px!important}
.st-key-sn-topnav .sn-nav-profile .sn-avatar{width:25px!important;height:25px!important}
@media(max-width:900px){
 .st-key-sn-topnav{padding:7px 11px!important}
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{min-width:76px!important}
 .st-key-sn-topnav .stButton>button{min-height:25px!important;padding:4px 7px!important;font-size:9px!important}
}
@media(max-width:600px){
 .st-key-sn-topnav{padding:6px 8px!important;margin:4px 0 12px!important}
 .st-key-sn-topnav .stButton>button{min-height:24px!important;padding:4px 6px!important;font-size:9px!important}
}
</style>
"""


def apply_premium_theme() -> None:
    """Apply shared Plotly defaults and the responsive material design."""
    try:
        pio.templates["spektral_nabiz"] = go.layout.Template(
            layout=go.Layout(
                font={"family": "Cormorant Garamond, Arial, sans-serif", "color": "#dce2e9"},
                paper_bgcolor="#080a0d",
                plot_bgcolor="#0e1115",
                colorway=["#dce3ec", "#aeb8c6", "#eef1f4", "#8995a4", "#c4ccd6"],
                hoverlabel={"bgcolor": "#171c23", "bordercolor": "#657181", "font": {"color": "#e5e8ec"}},
                xaxis={"gridcolor": "#292e35", "zerolinecolor": "#3b414a"},
                yaxis={"gridcolor": "#292e35", "zerolinecolor": "#3b414a"},
            )
        )
        pio.templates.default = "spektral_nabiz"
    except Exception:
        # A theme failure must never interrupt EKG acquisition or analysis.
        pass
    st.markdown(CSS, unsafe_allow_html=True)
