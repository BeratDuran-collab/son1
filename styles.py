
import streamlit as st


# ---------------------------------------------------------
# SPEKTRAL NABIZ - ANA METALİK TEMA
# ---------------------------------------------------------

CSS = """
<style>

@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@300;400;500;600;700&display=swap');

:root{
 --chrome:linear-gradient(135deg,#f4f6f9 0%,#9097a1 16%,#e3e6ea 32%,#5f666f 50%,#cfd4da 66%,#737a84 82%,#eef1f4 100%);
 --silver:linear-gradient(150deg,#eceff2 0%,#c3c8ce 22%,#8e949d 48%,#b9bec6 70%,#7b828b 100%);
 --glass:linear-gradient(160deg,#1d2025 0%,#101215 55%,#16191d 100%);
 --gloss:linear-gradient(115deg,rgba(255,255,255,.20) 0%,rgba(255,255,255,.05) 22%,transparent 38%,transparent 70%,rgba(255,255,255,.07) 100%);
}

html,body,[class*="css"]{
 font-family:'Cormorant Garamond',sans-serif;
 font-weight:300;
 letter-spacing:.012em
}

/* ---------- yansımalı metalik siyah zemin ---------- */

.stApp{
 background:
 linear-gradient(115deg,transparent 0 36%,rgba(255,255,255,.05) 42%,transparent 48%,transparent 100%),
 linear-gradient(65deg,transparent 0 58%,rgba(190,200,215,.045) 64%,transparent 70%),
 radial-gradient(1100px 520px at 12% -8%,rgba(255,255,255,.10),transparent 62%),
 radial-gradient(900px 480px at 100% 0%,rgba(165,175,190,.08),transparent 60%),
 repeating-linear-gradient(90deg,rgba(255,255,255,.012) 0 1px,transparent 1px 3px),
 linear-gradient(180deg,#0e0f12 0%,#050506 40%,#0b0c0f 72%,#030304 100%);
 background-attachment:fixed;
 color:#e7e9ed
}

.block-container{
 max-width:1660px;
 padding-top:1.25rem;
 padding-bottom:3rem
}

[data-testid="stHeader"]{
 background:transparent
}

/* ---------- sol panel ---------- */

[data-testid="stSidebar"]{
 background:
 linear-gradient(115deg,transparent 0 40%,rgba(255,255,255,.05) 48%,transparent 56%),
 repeating-linear-gradient(90deg,rgba(255,255,255,.014) 0 1px,transparent 1px 3px),
 linear-gradient(180deg,#1a1d21,#0a0b0d 85%);
 border-right:1px solid transparent;
 border-image:linear-gradient(180deg,#d9dde3,#5b626b 30%,#aeb4bc 60%,#4a5058) 1;
 box-shadow:6px 0 40px #000a
}

[data-testid="stSidebar"] *{
 font-weight:300
}

[data-testid="stSidebar"] .stButton>button[kind="secondary"],
[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-secondary"]{
 background:var(--glass);
 color:#d6dbe1;
 border:1px solid #3b4047;
 box-shadow:inset 0 1px 0 #ffffff12;
 justify-content:flex-start;
 text-align:left;
 font-weight:300
}

[data-testid="stSidebar"] .stButton>button[kind="secondary"]:hover,
[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-secondary"]:hover{
 border-color:#a9b0b9;
 background:linear-gradient(160deg,#2a2e34,#15181b);
 color:#fff
}

[data-testid="stSidebar"] .stButton>button{
 padding:.62rem .9rem;
 margin-bottom:2px
}

[data-testid="stSidebar"] .stButton>button[kind="primary"],
[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-primary"]{
 justify-content:flex-start;
 font-weight:600;
 border-color:#f6f8fa;
 box-shadow:inset 0 1px 0 #fff,inset 0 -10px 18px #0003,0 6px 22px #000b
}

[data-testid="stToggle"],
[data-testid="stCheckbox"],
[data-testid="stSlider"]{
 filter:grayscale(1) brightness(1.75) contrast(1.08) drop-shadow(0 0 3px #ffffff30)
}

[data-testid="stSlider"] [role="slider"]{
 background:var(--silver)!important;
 box-shadow:0 0 0 1px #fff8,0 2px 8px #000a!important
}

.sn-avatar{
 border-radius:50%;
 object-fit:cover;
 border:2px solid #eef1f4;
 box-shadow:0 0 0 1px #0008,0 4px 14px #000a;
 display:inline-block;
 vertical-align:middle
}

.sn-avatar-fallback{
 display:inline-flex;
 align-items:center;
 justify-content:center;
 background:var(--silver);
 color:#0b0c0e;
 font-weight:600
}

.sn-banner-right{
 display:flex;
 align-items:center;
 gap:16px;
 position:relative;
 z-index:2
}

[data-testid="stSidebar"] .sn-avatar{
 margin:2px 0 4px
}

/* ---------- altbilgi ---------- */

.sn-footer{
 margin-top:2.2rem;
 padding:26px 22px 18px;
 border-radius:10px;
 border:1.5px solid transparent;
 text-align:center;
 background:linear-gradient(160deg,#17191d,#0b0c0e) padding-box,var(--chrome) border-box;
 box-shadow:0 14px 40px #000b
}

.sn-footer-title{
 letter-spacing:.38em;
 font-size:11px;
 color:#b8bfc8;
 margin-bottom:16px
}

.sn-members{
 display:grid;
 grid-template-columns:repeat(auto-fit,minmax(240px,1fr));
 gap:14px;
 text-align:left
}

.sn-member{
 position:relative;
 overflow:hidden;
 border-radius:8px;
 padding:14px 16px;
 background:linear-gradient(150deg,#1f2226,#111316);
 border:1px solid #4a5159;
 box-shadow:inset 0 1px 0 #ffffff14
}

.sn-member:before{
 content:"";
 position:absolute;
 inset:0;
 background:var(--gloss);
 opacity:.45;
 pointer-events:none
}

.sn-member-name{
 font-family:'Cormorant Garamond',serif;
 font-size:1.35rem;
 letter-spacing:.05em;
 background:var(--silver);
 -webkit-background-clip:text;
 background-clip:text;
 color:transparent
}

.sn-member-role{
 font-size:.7rem;
 letter-spacing:.16em;
 text-transform:uppercase;
 color:#aab2bc;
 margin:2px 0 8px
}

.sn-member p{
 font-size:.84rem;
 color:#c3c9d0;
 line-height:1.55;
 margin:0
}

.sn-advisor{
 margin:18px 0 4px;
 font-size:.9rem;
 color:#c9ced5
}

.sn-advisor span{
 letter-spacing:.14em;
 text-transform:uppercase;
 font-size:.7rem;
 color:#97a0ab;
 margin-right:8px
}

.sn-advisor b{
 font-family:'Cormorant Garamond',serif;
 font-size:1.25rem;
 font-weight:500;
 color:#f1f3f5
}

.sn-quote{
 margin:20px auto 10px;
 max-width:720px;
 font-family:'Cormorant Garamond',serif;
 font-style:italic;
 font-size:1.7rem;
 letter-spacing:.04em;
 background:var(--silver);
 -webkit-background-clip:text;
 background-clip:text;
 color:transparent
}

.sn-quote small{
 display:block;
 font-family:Cormorant Garamond,sans-serif;
 font-style:normal;
 font-size:.72rem;
 letter-spacing:.2em;
 color:#8f98a3;
 margin-top:4px;
 -webkit-text-fill-color:#8f98a3
}

.sn-disclaimer{
 margin-top:14px;
 font-size:.72rem;
 color:#7d858f
}

/* ---------- bannerlar ve kutucuklar ---------- */

.sn-banner{
 position:relative;
 overflow:hidden;
 display:flex;
 justify-content:space-between;
 align-items:center;
 gap:14px;
 flex-wrap:wrap;
 border-radius:10px;
 padding:24px 28px;
 margin-bottom:18px;
 border:1px solid #f1f3f6;
 background:var(--silver);
 color:#0c0d0f;
 box-shadow:inset 0 1px 0 #fff,inset 0 -18px 30px #0003,0 18px 50px #000c
}

.sn-banner:before{
 content:"";
 position:absolute;
 inset:0;
 background:var(--gloss);
 pointer-events:none
}

.sn-banner:after{
 content:"";
 position:absolute;
 top:-40%;
 bottom:-40%;
 width:18%;
 left:-30%;
 transform:skewX(-20deg);
 background:linear-gradient(90deg,transparent,#ffffff77,transparent);
 animation:snsheen 8s ease-in-out infinite
}

@keyframes snsheen{
 0%,60%{left:-30%}
 100%{left:130%}
}

.sn-title{
 font-family:'Cormorant Garamond',serif;
 font-size:2.3rem;
 font-weight:400;
 letter-spacing:.14em;
 margin:0;
 color:#0a0b0d!important;
 text-shadow:0 1px 0 #ffffffaa
}

.sn-desc{
 color:#1d2126;
 margin:5px 0 0;
 font-weight:400;
 letter-spacing:.03em
}

.sn-tag{
 color:#16191d;
 letter-spacing:.22em;
 font-weight:600
}

[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stPopover"]{
 position:relative;
 border:1.5px solid transparent!important;
 border-radius:9px!important;
 background:linear-gradient(160deg,#1b1e22,#0f1113 60%,#15181b) padding-box,var(--chrome) border-box!important;
 box-shadow:inset 0 1px 0 #ffffff14,0 14px 36px #000a
}

div[data-testid="stMetric"]{
 position:relative;
 overflow:hidden;
 background:var(--silver);
 border:1px solid #f0f2f5;
 padding:14px 16px;
 border-radius:7px;
 box-shadow:inset 0 1px 0 #fff,inset 0 -12px 20px #0002,0 8px 22px #000a
}

div[data-testid="stMetric"]:before{
 content:"";
 position:absolute;
 inset:0;
 background:var(--gloss);
 pointer-events:none
}

div[data-testid="stMetric"] *{
 color:#0b0c0e!important
}

[data-testid="stExpander"]{
 border:1.5px solid transparent!important;
 border-radius:8px!important;
 background:linear-gradient(160deg,#1b1e22,#0f1113) padding-box,var(--chrome) border-box!important
}

[data-testid="stAlert"]{
 border-radius:7px;
 border:1px solid #646c76;
 background:linear-gradient(160deg,#23272c,#131518)
}

[data-testid="stDataFrame"]{
 border:1px solid #626a73;
 border-radius:6px
}

.sn-card{
 position:relative;
 overflow:hidden;
 border-radius:9px;
 padding:16px 18px;
 margin:0 0 12px;
 border:1.5px solid transparent;
 background:linear-gradient(160deg,#1d2024,#101214) padding-box,var(--chrome) border-box;
 box-shadow:inset 0 1px 0 #ffffff14,0 10px 28px #000a
}

.sn-card:before{
 content:"";
 position:absolute;
 inset:0;
 background:var(--gloss);
 opacity:.5;
 pointer-events:none
}

.sn-hz{
 font-family:'Cormorant Garamond',serif;
 font-size:2rem;
 letter-spacing:.06em;
 background:var(--silver);
 -webkit-background-clip:text;
 background-clip:text;
 color:transparent
}

.sn-chip{
 display:inline-block;
 padding:2px 10px;
 border-radius:20px;
 font-size:10px;
 letter-spacing:.14em;
 text-transform:uppercase;
 margin-left:10px;
 color:#0b0c0e;
 background:var(--silver)
}

.sn-card p{
 margin:.35rem 0;
 color:#cfd4da;
 font-size:.9rem;
 line-height:1.55
}

.sn-card b{
 color:#f0f2f4;
 font-weight:500
}

/* ---------- düğmeler / girişler ---------- */

.stButton>button,
.stDownloadButton>button,
[data-testid="stLinkButton"] a,
[data-testid="stFormSubmitButton"]>button{
 position:relative;
 overflow:hidden;
 background:var(--silver);
 color:#0c0e11;
 border:1px solid #f4f6f8;
 border-radius:5px;
 font-weight:500;
 letter-spacing:.04em;
 box-shadow:inset 0 1px 0 #fff,0 5px 16px #000a
}

.stButton>button:hover,
.stDownloadButton>button:hover,
[data-testid="stLinkButton"] a:hover{
 border-color:#fff;
 filter:brightness(1.12);
 color:#000
}

.stButton>button:disabled{
 opacity:.45
}

.stTextInput input,
.stNumberInput input,
.stSelectbox>div>div,
.stTextArea textarea{
 background:linear-gradient(160deg,#1d2024,#0f1113);
 color:#eceff2;
 border:1px solid #565e68;
 border-radius:5px
}

[data-testid="stToggle"] [data-checked="true"]{
 background:#c5cbd2!important
}

hr{
 border-color:#3a4047
}

h1,h2,h3{
 font-family:'Cormorant Garamond',serif!important;
 font-weight:400!important;
 letter-spacing:.045em
}

p,small{
 font-weight:300
}

/* ---------- giriş ekranı: ESKİ TASARIM KORUNDU ---------- */

.auth-shell{
 text-align:center;
 margin:4vh auto 1.1rem;
 max-width:560px
}

.auth-kicker{
 font-size:10px;
 letter-spacing:.35em;
 color:#c3cad2
}

.auth-heading{
 font-family:'Cormorant Garamond',serif;
 font-size:2.6rem;
 color:#f0f2f4;
 margin-top:9px;
 font-weight:300
}

.auth-sub{
 font-size:12px;
 color:#9da5af;
 letter-spacing:.035em;
 line-height:1.7
}


/* Sabit, kompakt ve yarı saydam üst navigasyon */
.st-key-sn-topnav{position:sticky!important;top:0!important;z-index:999!important;width:100%!important;margin:0 auto 14px!important;padding:4px 8px!important;border:1px solid rgba(190,200,215,.22)!important;border-radius:999px!important;background:rgba(10,12,15,.66)!important;-webkit-backdrop-filter:blur(16px) saturate(135%)!important;backdrop-filter:blur(16px) saturate(135%)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.10),0 7px 22px rgba(0,0,0,.24)!important;overflow:visible!important}
.st-key-sn-topnav:before{content:none!important}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{display:flex!important;flex-wrap:nowrap!important;gap:4px!important;overflow:visible!important}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{min-width:0!important;flex:1 1 0!important;width:auto!important}
.st-key-sn-topnav .stButton,.st-key-sn-topnav .stButton>button{width:100%!important}
.st-key-sn-topnav .stButton>button{min-height:27px!important;height:27px!important;padding:3px 7px!important;margin:0!important;border-radius:999px!important;border:1px solid rgba(190,200,215,.12)!important;background:rgba(16,19,23,.54)!important;color:#d5dbe3!important;box-shadow:none!important;font-family:'Manrope',sans-serif!important;font-size:clamp(8px,.76vw,10px)!important;font-weight:500!important;letter-spacing:.015em!important;white-space:nowrap!important;line-height:1!important}
.st-key-sn-topnav .stButton>button:hover{background:rgba(75,83,94,.42)!important;color:#fff!important;filter:none!important}
.st-key-sn-topnav .stButton>button[kind="primary"],.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{background:rgba(205,213,223,.20)!important;color:#fff!important;border-color:rgba(220,228,238,.42)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.15)!important}
@media(max-width:600px){.st-key-sn-topnav{top:0!important;padding:3px 5px!important}.st-key-sn-topnav [data-testid="stHorizontalBlock"]{gap:2px!important}.st-key-sn-topnav .stButton>button{min-height:25px!important;height:25px!important;padding:2px 3px!important;font-size:8px!important}}

/* ---------- SEÇİLİ SEKME: GÜMÜŞ KENARDA DIŞA TAŞAN BEYAZ IŞIK ---------- */
.st-key-sn-topnav .stButton>button[kind="primary"],
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{
  border:1px solid rgba(255,255,255,.96)!important;
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,.98),
    inset 0 -1px 0 rgba(255,255,255,.34),
    0 0 0 1px rgba(255,255,255,.38),
    0 0 10px rgba(255,255,255,.62),
    0 0 22px rgba(255,255,255,.34),
    0 0 38px rgba(255,255,255,.18)!important;
  filter:drop-shadow(0 0 7px rgba(255,255,255,.24))!important;
  animation:snSelectedWhiteAura 2.8s ease-in-out infinite!important;
}
@keyframes snSelectedWhiteAura{
  0%,100%{
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,.98),
      inset 0 -1px 0 rgba(255,255,255,.34),
      0 0 0 1px rgba(255,255,255,.32),
      0 0 8px rgba(255,255,255,.48),
      0 0 18px rgba(255,255,255,.25),
      0 0 30px rgba(255,255,255,.12);
  }
  50%{
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,1),
      inset 0 -1px 0 rgba(255,255,255,.42),
      0 0 0 1px rgba(255,255,255,.62),
      0 0 13px rgba(255,255,255,.78),
      0 0 28px rgba(255,255,255,.42),
      0 0 46px rgba(255,255,255,.22);
  }
}
@media(prefers-reduced-motion:reduce){
  .st-key-sn-topnav .stButton>button[kind="primary"],
  .st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{
    animation:none!important;
  }
}

</style>
"""


# ---------------------------------------------------------
# SAYFA GEÇİŞLERİ, ZETA VE DUYGU KÜRELERİ
# ---------------------------------------------------------

CSS = CSS.replace("</style>", r"""

/* ---------- akıcı sayfa geçişleri ---------- */

@keyframes snPageIn{
 from{opacity:0;transform:translate3d(0,9px,0);filter:blur(2px)}
 to{opacity:1;transform:translate3d(0,0,0);filter:blur(0)}
}

.main .block-container{
 animation:snPageIn .38s cubic-bezier(.2,.7,.2,1) both
}


/* ---------- Zeta sohbet ---------- */

.zeta-chat-heading{
 position:relative;
 padding:22px 24px;
 margin:0 0 16px;
 border:1px solid transparent;
 border-radius:9px;
 background:linear-gradient(155deg,#1a2029,#090d13 70%) padding-box,linear-gradient(125deg,#b5c2d4,#566274 45%,#a8b5c7) border-box;
 box-shadow:inset 0 1px 0 #ffffff16,0 16px 40px #000a
}

.zeta-chat-heading:after{
 content:"";
 position:absolute;
 right:0;
 top:0;
 bottom:0;
 width:34%;
 pointer-events:none;
 background:radial-gradient(ellipse at 80% 50%,#355f9b25,transparent 70%)
}

.zeta-chat-heading h2{
 margin:5px 0 4px;
 color:#edf2f7!important;
 font-family:Cormorant Garamond,sans-serif!important;
 font-size:1.45rem!important;
 font-weight:500!important;
 letter-spacing:.04em
}

.zeta-chat-heading p{
 margin:0;
 color:#aeb8c6;
 font-size:.88rem;
 max-width:800px
}

.zeta-chat-kicker,
.zeta-quick-label,
.sn-micro-label{
 color:#94a3b6;
 font-size:9px;
 letter-spacing:.22em;
 font-weight:500
}

.zeta-quick-label{
 margin:20px 0 8px
}

[data-testid="stChatMessage"]{
 border:1px solid #606b7b;
 border-radius:8px;
 padding:12px 14px;
 margin:10px 0;
 box-shadow:inset 0 1px 0 #ffffff12,0 10px 28px #0007
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){
 background:linear-gradient(145deg,#11264a,#09162d 64%,#0c1d3b);
 border-color:#355786;
 box-shadow:inset 0 1px 0 #a5c6ff22,0 9px 28px #0008
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]){
 background:linear-gradient(155deg,#20252c,#11151a 72%,#171c22);
 border-color:#7c8796;
 box-shadow:inset 0 1px 0 #ffffff18,0 12px 32px #0009
}

[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li{
 color:#e1e7ef;
 line-height:1.65
}

[data-testid="stChatMessage"] a{
 color:#a9d5ff;
 text-decoration-color:#5b8ec6
}

[data-testid="stChatInput"]{
 border:1px solid #65758c!important;
 border-radius:8px!important;
 background:linear-gradient(145deg,#151e2b,#090f19 72%)!important;
 box-shadow:inset 0 1px 0 #ffffff16,0 8px 24px #0008!important
}

[data-testid="stChatInput"] textarea{
 background:transparent!important;
 color:#eef4fc!important;
 border:0!important;
 box-shadow:none!important
}

[data-testid="stChatInput"] textarea::placeholder{
 color:#8797ad!important
}

[data-testid="stChatInput"] button{
 background:linear-gradient(145deg,#dce3ec,#8a95a4)!important;
 border:1px solid #cbd5e1!important;
 color:#10151c!important
}


/* ---------- duygu küreleri ---------- */

.sn-emotion-panel{
 margin:15px 0 17px;
 padding:17px 18px;
 border:1px solid transparent;
 border-radius:9px;
 background:linear-gradient(150deg,#1c2025,#0c0f13 70%) padding-box,var(--chrome) border-box;
 box-shadow:inset 0 1px 0 #ffffff12,0 14px 30px #0009;
 position:relative;
 overflow:hidden
}

.sn-emotion-panel:before{
 content:"";
 position:absolute;
 inset:0;
 pointer-events:none;
 background:radial-gradient(ellipse at 85% 0%,#b9965c13,transparent 48%)
}

.sn-emotion-head{
 position:relative;
 display:flex;
 justify-content:space-between;
 align-items:flex-start;
 gap:15px;
 flex-wrap:wrap;
 margin-bottom:13px
}

.sn-emotion-head h3{
 font-family:Cormorant Garamond,sans-serif!important;
 font-size:1rem!important;
 font-weight:500!important;
 color:#edf0f4!important;
 margin:4px 0 0
}

.sn-emotion-current{
 display:flex;
 flex-direction:column;
 gap:3px;
 text-align:right;
 max-width:50%
}

.sn-emotion-current span{
 font-size:8px;
 letter-spacing:.16em;
 color:#8e99a6
}

.sn-emotion-current b{
 font-size:12px;
 color:#e4d4b3;
 font-weight:500
}

.sn-emotion-current small{
 font-size:9px;
 color:#9099a5
}

.sn-emotion-grid{
 position:relative;
 display:grid;
 grid-template-columns:repeat(6,minmax(0,1fr));
 gap:9px
}

.sn-emotion-item{
 --planet:#aab5c5;
 --land:#e4edf8;
 --glow:#aab5c5;
 min-width:0;
 text-align:center;
 padding:10px 4px 8px;
 border:1px solid #424850;
 border-radius:7px;
 background:linear-gradient(150deg,#202329,#111418);
 opacity:.76;
 transition:transform .22s,border-color .22s,opacity .22s,box-shadow .22s
}

.sn-emotion-item[data-emotion="calm"]{
 --planet:#579b79;
 --land:#c3f6d4;
 --glow:#76e6a5
}

.sn-emotion-item[data-emotion="happy"]{
 --planet:#bd962f;
 --land:#fff0a5;
 --glow:#ffe36b
}

.sn-emotion-item[data-emotion="sad"]{
 --planet:#3476b4;
 --land:#b5e2ff;
 --glow:#65bfff
}

.sn-emotion-item[data-emotion="stress"]{
 --planet:#a94d42;
 --land:#ffd0a2;
 --glow:#ff855f
}

.sn-emotion-item[data-emotion="excited"]{
 --planet:#825cb5;
 --land:#f0d4ff;
 --glow:#d49aff
}

.sn-emotion-item[data-emotion="neutral"]{
 --planet:#737d8b;
 --land:#e5ebf2;
 --glow:#c7d2df
}

.sn-emotion-item[data-emotion="calm"] .sn-sphere-map{
 animation-duration:29s
}

.sn-emotion-item[data-emotion="happy"] .sn-sphere-map{
 animation-duration:21s
}

.sn-emotion-item[data-emotion="sad"] .sn-sphere-map{
 animation-duration:34s
}

.sn-emotion-item[data-emotion="stress"] .sn-sphere-map{
 animation-duration:15s
}

.sn-emotion-item[data-emotion="excited"] .sn-sphere-map{
 animation-duration:23s
}

.sn-emotion-item[data-emotion="neutral"] .sn-sphere-map{
 animation-duration:31s
}

.sn-emotion-item.is-active{
 opacity:1;
 border-color:var(--glow);
 box-shadow:inset 0 1px 0 #ffffff22,0 0 22px color-mix(in srgb,var(--glow) 25%,transparent);
 transform:translateY(-2px)
}

.sn-emotion-sphere{
 position:relative;
 width:76px;
 height:76px;
 margin:0 auto 8px;
 border-radius:50%;
 overflow:hidden;
 isolation:isolate;
 perspective:180px;
 background:radial-gradient(circle at 31% 23%,#fff 0%,color-mix(in srgb,var(--land) 78%,white) 3%,var(--planet) 18%,color-mix(in srgb,var(--planet) 43%,#101722) 49%,#080b10 78%,#020306 100%);
 box-shadow:inset -14px -14px 22px #000e,inset 6px 6px 14px #ffffff66,0 0 18px color-mix(in srgb,var(--glow) 32%,transparent)
}

.sn-sphere-map{
 position:absolute;
 inset:-2%;
 width:104%;
 height:104%;
 transform-origin:center;
 transform-style:preserve-3d;
 filter:drop-shadow(0 0 5px var(--glow));
 animation:snPlanetRotate 24s linear infinite
}

.sn-sphere-meridians{
 position:absolute;
 inset:-8%;
 border-radius:50%;
 pointer-events:none;
 opacity:.24;
 background:repeating-radial-gradient(ellipse at 50% 50%,transparent 0 9px,#ffffff35 9.5px 10px,transparent 10.5px 18px),repeating-linear-gradient(90deg,transparent 0 17px,#ffffff26 17.5px 18px,transparent 18.5px 34px);
 transform:perspective(150px) rotateY(-28deg) scale(1.08);
 mask-image:radial-gradient(circle,#000 42%,transparent 72%);
 animation:snMeridianOrbit 18s linear infinite
}

.sn-sphere-atmosphere{
 position:absolute;
 inset:0;
 border-radius:50%;
 pointer-events:none;
 background:linear-gradient(112deg,transparent 16%,#fff8 29%,transparent 45%,#d5e5ff24 66%,transparent 81%);
 transform:rotate(25deg);
 animation:snSphereShine 6s ease-in-out infinite alternate
}

.sn-sphere-particles{
 position:absolute;
 inset:0;
 border-radius:50%;
 pointer-events:none;
 opacity:.56;
 background:radial-gradient(circle at 17% 32%,#fff 0 1px,transparent 1.8px),radial-gradient(circle at 73% 22%,var(--land) 0 1px,transparent 2px),radial-gradient(circle at 61% 72%,#fff 0 1px,transparent 2px),radial-gradient(circle at 28% 79%,var(--land) 0 1px,transparent 2px),radial-gradient(circle at 83% 54%,#fff 0 1px,transparent 2px);
 filter:drop-shadow(0 0 3px var(--glow));
 animation:snParticleDrift 8s ease-in-out infinite alternate
}

.sn-emotion-item.is-active .sn-emotion-sphere{
 box-shadow:inset -14px -14px 22px #000e,inset 6px 6px 14px #ffffff70,0 0 28px color-mix(in srgb,var(--glow) 62%,transparent)
}

.sn-emotion-name{
 font-size:9px;
 letter-spacing:.09em;
 color:#e6eaf0;
 font-weight:600;
 white-space:nowrap
}

.sn-emotion-state{
 font-size:7px;
 letter-spacing:.06em;
 color:#89929e;
 margin-top:4px;
 white-space:nowrap
}

.sn-emotion-item.is-active .sn-emotion-state{
 color:var(--glow)
}

.sn-emotion-note{
 position:relative;
 margin:12px 0 0!important;
 color:#929ca8!important;
 font-size:9px!important;
 line-height:1.55
}

@keyframes snPlanetRotate{
 to{transform:rotateY(360deg) rotateZ(12deg)}
}

@keyframes snMeridianOrbit{
 0%{transform:perspective(150px) rotateY(-28deg) rotateZ(0deg) scale(1.08)}
 50%{transform:perspective(150px) rotateY(28deg) rotateZ(180deg) scale(1.08)}
 100%{transform:perspective(150px) rotateY(-28deg) rotateZ(360deg) scale(1.08)}
}

@keyframes snSphereShine{
 to{transform:rotate(70deg) translateX(4px)}
}

@keyframes snParticleDrift{
 to{transform:translate3d(3px,-3px,4px) rotate(24deg);opacity:.85}
}


/* ---------- mobil ve hareket azaltma ---------- */

@media(max-width:850px){
 .sn-emotion-grid{
  grid-template-columns:repeat(3,minmax(0,1fr))
 }

 .sn-emotion-current{
  max-width:100%;
  text-align:left
 }
}

@media(max-width:480px){
 .sn-emotion-panel{
  padding:14px 10px
 }

 .sn-emotion-grid{
  gap:6px
 }

 .sn-emotion-sphere{
  width:58px;
  height:58px
 }

 .sn-emotion-name{
  font-size:8px
 }

 .sn-emotion-state{
  font-size:6px
 }

 .zeta-chat-heading{
  padding:17px 15px
 }
}

@media(prefers-reduced-motion:reduce){
 .main .block-container{
  animation:none!important
 }

 .sn-sphere-map,
 .sn-sphere-meridians,
 .sn-sphere-atmosphere,
 .sn-sphere-particles{
  animation:none!important
 }

 .sn-emotion-item{
  transition:none!important
 }
}


/* FINAL OVERRIDE: compacta la navegación superior también en móvil. */
.st-key-sn-topnav{
  margin:4px 0 10px!important;
  padding:5px 9px!important;
  border-radius:9999px!important;
}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{
  gap:5px!important;
  align-items:center!important;
}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
  min-width:0!important;
  flex:1 1 0!important;
}
.st-key-sn-topnav .stButton>button{
  min-height:24px!important;
  height:24px!important;
  padding:3px 5px!important;
  font-size:9px!important;
  line-height:1!important;
  white-space:nowrap!important;
  border-radius:999px!important;
}
@media(max-width:600px){
  .st-key-sn-topnav{padding:4px 6px!important;margin:3px 0 9px!important}
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]{gap:3px!important}
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
    min-width:0!important;flex:1 1 0!important;width:0!important;
  }
  .st-key-sn-topnav .stButton>button{
    min-height:22px!important;height:22px!important;
    padding:2px 3px!important;font-size:8px!important;
    letter-spacing:-.02em!important;
  }
}
</style>""")


# ---------------------------------------------------------
# GLOBAL ARKA PLAN KATMAN DÜZELTMESİ
# NOT: Font, yazı boyutu ve hizalama kurallarına dokunmaz.
# ---------------------------------------------------------

CSS = CSS.replace("</style>", r"""

/* Streamlit ana uygulama katmanlarının koyu kalması */
html,
body,
[data-testid="stApp"],
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
section[data-testid="stMain"],
.main,
.main > div,
[data-testid="stMainBlockContainer"] {
    background-color: #090a0c !important;
    color-scheme: dark;
}

/* Mevcut metalik arka planı koru */
.stApp {
    background:
        linear-gradient(
            115deg,
            transparent 0 36%,
            rgba(255,255,255,.035) 42%,
            transparent 48%,
            transparent 100%
        ),
        radial-gradient(
            1100px 520px at 12% -8%,
            rgba(255,255,255,.075),
            transparent 62%
        ),
        radial-gradient(
            900px 480px at 100% 0%,
            rgba(165,175,190,.055),
            transparent 60%
        ),
        linear-gradient(
            180deg,
            #0e0f12 0%,
            #050506 40%,
            #0b0c0f 72%,
            #030304 100%
        ) !important;

    background-attachment: fixed !important;
}

/* İçerik kutularının arka planını saydam tut */
[data-testid="stMain"] > div,
[data-testid="stMainBlockContainer"],
.main .block-container {
    background-color: transparent !important;
}

/* Üst ve alt Streamlit katmanları */
[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stBottom"],
[data-testid="stStatusWidget"] {
    background-color: transparent !important;
}

/* Sidebar arka planı */
[data-testid="stSidebar"],
[data-testid="stSidebarContent"] {
    background-color: #0b0c0f !important;
}

/* Grafik ve tablo dış katmanları */
[data-testid="stPlotlyChart"],
[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"] {
    background-color: transparent !important;
}

[data-testid="stDataFrame"],
[data-testid="stTable"] {
    background-color: #111418 !important;
}

/* Form alanları */
[data-testid="stMain"] input,
[data-testid="stMain"] textarea {
    background-color: #14171b !important;
    color: #e5e8ec !important;
    border-color: #555e69 !important;
}

/* Mobil görünümde mevcut yerleşimi koru */
@media(max-width:768px){
 .block-container{
  padding-left:1rem!important;
  padding-right:1rem!important
 }
}

</style>""")


# ---------------------------------------------------------
# TEMA UYGULAMA
# ---------------------------------------------------------


# Son navigasyon cilasi: yalnızca oval ana kapsül ekrana sabitlenir.
CSS = CSS.replace("</style>", r"""
/* Kompakt, ekranda sabit kalan tek parça üst navigasyon */
.st-key-sn-topnav{
 position:fixed!important;
 top:9px!important;
 left:50%!important;
 right:auto!important;
 transform:translateX(-50%)!important;
 z-index:10000!important;
 width:min(760px,calc(100vw - 28px))!important;
 max-width:760px!important;
 margin:0!important;
 padding:5px 9px!important;
 border-radius:9999px!important;
 background:linear-gradient(112deg,rgba(255,255,255,.13),transparent 30%,rgba(255,255,255,.045) 72%,rgba(255,255,255,.10)),linear-gradient(150deg,rgba(39,43,49,.94),rgba(8,10,12,.96) 55%,rgba(27,30,35,.94))!important;
 border:1px solid rgba(222,231,241,.28)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.20),0 9px 28px rgba(0,0,0,.48)!important;
 -webkit-backdrop-filter:blur(20px) saturate(130%)!important;
 backdrop-filter:blur(20px) saturate(130%)!important;
}
.st-key-sn-topnav:before{pointer-events:none!important}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{
 gap:6px!important;
 align-items:center!important;
}
.st-key-sn-topnav .stButton>button{
 min-height:30px!important;
 height:30px!important;
 padding:4px 10px!important;
 font-size:10px!important;
 letter-spacing:.025em!important;
 border-radius:9999px!important;
}
.st-key-sn-topnav .stButton>button[kind="primary"],
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{
 box-shadow:inset 0 1px 0 rgba(255,255,255,.92),inset 0 -5px 9px rgba(18,23,29,.15),0 3px 11px rgba(0,0,0,.28)!important;
}
[data-testid="stMainBlockContainer"],.main .block-container{
 padding-top:4.6rem!important;
}
@media(max-width:900px){
 .st-key-sn-topnav{
  top:7px!important;
  width:calc(100vw - 20px)!important;
  padding:4px 6px!important;
 }
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]{
  gap:4px!important;
  overflow-x:auto!important;
  overflow-y:hidden!important;
  flex-wrap:nowrap!important;
  scrollbar-width:none!important;
 }
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]::-webkit-scrollbar{display:none!important}
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
  flex:1 0 auto!important;
  min-width:0!important;
 }
 .st-key-sn-topnav .stButton>button{
  min-height:29px!important;
  height:29px!important;
  padding:4px 7px!important;
  font-size:9px!important;
 }
 [data-testid="stMainBlockContainer"],.main .block-container{padding-top:4.35rem!important}
}
@media(max-width:480px){
 .st-key-sn-topnav{width:calc(100vw - 14px)!important;padding:4px!important}
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]{gap:3px!important}
 .st-key-sn-topnav .stButton>button{padding:4px 5px!important;font-size:8px!important}
}
</style>""")

def apply_theme():
    st.markdown(
        CSS,
        unsafe_allow_html=True
    )


# Hedefli metalik gümüş kart ve dik/italik olmayan Cormorant tipografi kuralları
CSS = CSS.replace("</style>", r"""

/* ---------- FREKANS REHBERİ + PROJE EKİBİ: METALİK GÜMÜŞ ---------- */
.sn-frequency-card,
.sn-member,
.sn-advisor-card,
.sn-quote-card{
 position:relative;
 isolation:isolate;
 overflow:hidden;
 border:1.5px solid #e5e9ee!important;
 border-radius:9px;
 background:
  linear-gradient(112deg,transparent 0 24%,rgba(255,255,255,.72) 31%,transparent 39% 67%,rgba(255,255,255,.38) 74%,transparent 82%),
  linear-gradient(145deg,#f5f7f9 0%,#c5cbd2 17%,#eef1f4 34%,#9ba3ad 51%,#dce1e6 68%,#aab2bc 84%,#f4f6f8 100%)!important;
 color:#11151a!important;
 box-shadow:inset 0 1px 0 #fff, inset 0 -12px 20px rgba(25,32,40,.16),0 10px 26px #0008!important;
}
.sn-frequency-card:before,
.sn-member:before,
.sn-advisor-card:before,
.sn-quote-card:before{
 content:"";
 position:absolute;
 inset:0;
 z-index:-1;
 pointer-events:none;
 background:linear-gradient(118deg,transparent 12%,rgba(255,255,255,.52) 27%,transparent 43%,rgba(255,255,255,.18) 68%,transparent 82%);
}
.sn-frequency-card,
.sn-frequency-card *,
.sn-member,
.sn-member *,
.sn-advisor-card,
.sn-advisor-card *,
.sn-quote-card,
.sn-quote-card *{
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-style:normal!important;
 color:#11151a!important;
 text-shadow:0 1px 0 rgba(255,255,255,.5);
}
.sn-frequency-card{padding:18px 20px;margin:0 0 14px;min-height:220px}
.sn-frequency-card .sn-hz{
 display:inline-block;
 font-size:2.25rem;
 font-weight:600;
 letter-spacing:.035em;
 color:#11151a!important;
 background:none!important;
 -webkit-text-fill-color:#11151a!important;
}
.sn-frequency-card .sn-chip{
 color:#11151a!important;
 background:linear-gradient(145deg,#f8fafb,#aab2bc 55%,#e8ebef)!important;
 border:1px solid #7e8792;
 font-family:'Cormorant Garamond',Georgia,serif!important;
 font-size:.88rem;
}
.sn-frequency-card p{
 color:#171b20!important;
 font-size:1.12rem;
 line-height:1.42;
 margin:.48rem 0;
}
.sn-frequency-card p b{font-weight:700;color:#080b0e!important}
.sn-members{align-items:stretch}
.sn-member{padding:16px 18px;min-height:160px}
.sn-member-name{font-size:1.65rem;font-weight:700;color:#101419!important;background:none!important;-webkit-text-fill-color:#101419!important}
.sn-member-role{font-size:1.05rem;font-weight:600;letter-spacing:.04em;color:#242a31!important;text-transform:none}
.sn-member p{font-size:1.08rem;line-height:1.42;color:#20262d!important}
.sn-advisor-card{margin:16px auto 0;padding:12px 20px;max-width:620px}
.sn-advisor-card span{display:block;font-size:.98rem;font-weight:600;letter-spacing:.04em;color:#252b32!important}
.sn-advisor-card b{display:block;font-size:1.55rem;font-weight:700;color:#101419!important}
.sn-quote-card{margin:16px auto 0;padding:18px 22px;max-width:900px}
.sn-quote-card .sn-quote{margin:0 auto 4px;font-size:1.8rem;line-height:1.3;color:#101419!important;background:none!important;-webkit-text-fill-color:#101419!important}
.sn-quote-card .sn-quote small{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.05rem;font-style:normal!important;letter-spacing:.06em;color:#252b32!important;-webkit-text-fill-color:#252b32!important}
.sn-footer-title{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:1.3rem;letter-spacing:.2em;color:#d7dce2}
.sn-disclaimer{font-family:'Cormorant Garamond',Georgia,serif!important;font-size:.95rem;color:#aeb6c0}
@media(max-width:600px){
 .sn-frequency-card{padding:15px;min-height:0}
 .sn-frequency-card .sn-hz{font-size:1.9rem}
 .sn-member{min-height:0}
 .sn-quote-card .sn-quote{font-size:1.45rem}
}

</style>""")



CSS = CSS.replace("</style>", r"""
:root{
 --sn-void:#050607;
 --sn-glass:rgba(17,19,22,.72);
 --sn-glass-hi:rgba(36,39,44,.82);
 --sn-silver:#d8dde4;
 --sn-edge:rgba(210,220,232,.28);
 --sn-ease:cubic-bezier(.22,.72,.18,1);
}
html,body,[data-testid="stApp"],.stApp{
 background-color:var(--sn-void)!important;
}
.stApp{
 background:
  radial-gradient(ellipse at 50% -18%,rgba(220,228,239,.12),transparent 42%),
  radial-gradient(ellipse at 4% 18%,rgba(160,174,190,.055),transparent 34%),
  linear-gradient(132deg,transparent 0 35%,rgba(255,255,255,.045) 42%,transparent 49%),
  linear-gradient(180deg,#111316 0%,#070809 34%,#030405 100%)!important;
 background-attachment:fixed!important;
}
[data-testid="stSidebar"],[data-testid="stSidebarContent"],
[data-testid="stSidebarCollapsedControl"]{
 display:none!important;
 width:0!important;
 min-width:0!important;
}
section[data-testid="stMain"]{
 margin-left:0!important;
}
[data-testid="stMainBlockContainer"],.main .block-container{
 max-width:1540px!important;
 padding-top:1rem!important;
 padding-left:clamp(14px,3vw,42px)!important;
 padding-right:clamp(14px,3vw,42px)!important;
}
[data-testid="stHeader"]{
 background:linear-gradient(180deg,rgba(5,6,7,.72),transparent)!important;
}
.sn-banner{
 border-radius:24px!important;
 background:
  linear-gradient(112deg,rgba(255,255,255,.34),transparent 22%,rgba(255,255,255,.07) 54%,transparent 78%),
  linear-gradient(145deg,#25292e 0%,#111316 34%,#08090b 72%,#1a1d21 100%)!important;
 color:#eef1f5!important;
 border:1px solid rgba(224,231,240,.32)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 -22px 34px rgba(0,0,0,.42),0 18px 48px rgba(0,0,0,.48)!important;
}
.sn-title,.sn-desc,.sn-tag{color:#edf0f4!important}
.sn-title{letter-spacing:.16em!important;text-shadow:0 1px 18px rgba(255,255,255,.14)!important}

/* Ana navigasyon kapsülü */
.st-key-sn-topnav{
 position:relative;
 margin:8px 0 24px!important;
 padding:14px clamp(12px,2vw,24px) 13px!important;
 border:1px solid rgba(221,229,239,.24)!important;
 border-radius:999px!important;
 background:
  linear-gradient(112deg,rgba(255,255,255,.13),transparent 24%,rgba(255,255,255,.035) 56%,rgba(255,255,255,.09) 100%),
  linear-gradient(155deg,rgba(37,40,45,.78),rgba(10,11,13,.82) 52%,rgba(25,28,32,.78))!important;
 box-shadow:
  inset 0 1px 0 rgba(255,255,255,.22),
  inset 0 -12px 22px rgba(0,0,0,.42),
  0 14px 34px rgba(0,0,0,.38),
  0 1px 0 rgba(255,255,255,.08)!important;
 -webkit-backdrop-filter:blur(22px) saturate(125%);
 backdrop-filter:blur(22px) saturate(125%);
 overflow:visible;
}
.st-key-sn-topnav:before{
 content:"";
 position:absolute;
 inset:1px;
 border-radius:inherit;
 pointer-events:none;
 background:linear-gradient(112deg,transparent 8%,rgba(255,255,255,.12) 18%,transparent 29%,transparent 73%,rgba(255,255,255,.08) 88%,transparent 96%);
 opacity:.78;
}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{
 position:relative;
 z-index:1;
 align-items:center!important;
 gap:clamp(5px,1vw,13px)!important;
}
.sn-nav-profile,.sn-nav-brand{
 min-height:38px;
 display:flex;
 align-items:center;
 gap:10px;
 color:#cbd1d9;
 font-size:11px;
 letter-spacing:.12em;
 white-space:nowrap;
}
.sn-nav-profile{font-size:10px;letter-spacing:.04em}
.sn-nav-profile .sn-avatar{width:34px!important;height:34px!important;border:1px solid rgba(236,241,248,.7);box-shadow:0 0 0 3px rgba(255,255,255,.04),0 5px 14px #000a}
.sn-nav-brand{justify-content:center;letter-spacing:.2em;color:#e3e7ec;font-size:12px}
.sn-nav-brand b{font-weight:600;color:#fff}
.sn-nav-brand-mark{
 width:30px;height:30px;display:inline-flex;align-items:center;justify-content:center;
 border-radius:50%;font-size:9px;letter-spacing:.04em;color:#0b0d10;
 background:linear-gradient(145deg,#f0f3f6,#7e8792 55%,#e1e5e9);
 box-shadow:inset 0 1px 0 #fff,0 3px 12px #0009;
}
.st-key-sn-topnav .stButton>button{
 position:relative!important;
 isolation:isolate;
 overflow:hidden!important;
 min-height:38px!important;
 padding:7px 13px!important;
 border-radius:999px!important;
 border:1px solid rgba(218,226,236,.16)!important;
 background:linear-gradient(145deg,rgba(255,255,255,.055),rgba(0,0,0,.12))!important;
 color:#b9c0c9!important;
 font-size:clamp(10px,.9vw,12px)!important;
 letter-spacing:.035em!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.08)!important;
 transition:transform .28s var(--sn-ease),border-color .28s var(--sn-ease),background .28s var(--sn-ease),color .28s var(--sn-ease),box-shadow .28s var(--sn-ease)!important;
}
.st-key-sn-topnav .stButton>button:hover{
 transform:translateY(-1px);
 border-color:rgba(235,241,248,.48)!important;
 color:#fff!important;
 background:linear-gradient(145deg,rgba(255,255,255,.14),rgba(255,255,255,.035))!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 5px 16px rgba(0,0,0,.2)!important;
}
.st-key-sn-topnav .stButton>button[kind="primary"],
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{
 color:#090b0e!important;
 font-weight:600!important;
 border:1px solid rgba(250,252,255,.88)!important;
 background:linear-gradient(145deg,#f1f4f7 0%,#b7bec7 32%,#e5e9ed 58%,#8d96a1 100%)!important;
 box-shadow:inset 0 1px 0 #fff,inset 0 -5px 9px rgba(20,25,31,.16),0 4px 16px rgba(0,0,0,.32)!important;
}
.st-key-sn-topnav .stButton>button[kind="primary"]:before,
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]:before{
 content:"";
 position:absolute;
 z-index:-1;
 top:-35%;bottom:-35%;left:-48%;
 width:34%;
 transform:skewX(-22deg);
 background:linear-gradient(90deg,transparent,rgba(255,255,255,.92),transparent);
 animation:snNavGlide 1.35s cubic-bezier(.16,.78,.22,1) 1 both;
}
@keyframes snNavGlide{
 0%{left:-48%;opacity:0}
 16%{opacity:.9}
 72%{opacity:.55}
 100%{left:125%;opacity:0}
}
.st-key-sn-topnav .st-key-sn_nav_logout button{
 min-height:34px!important;
 font-size:10px!important;
}
.sn-subnav-label{
 position:relative;z-index:1;
 margin:12px 0 5px 8px;
 color:#8f99a5;font-size:8px;letter-spacing:.2em;
}
.st-key-sn-topnav [data-testid="stExpander"]{
 position:relative;z-index:1;
 border:1px solid rgba(210,220,232,.15)!important;
 border-radius:16px!important;
 background:rgba(6,8,10,.46)!important;
}
.st-key-sn-topnav [data-testid="stExpander"] summary{
 color:#b9c1cb!important;font-size:11px!important;
}

/* Derinlikli obsidyen kartlar: gümüş kenar, yumuşak yansıma */
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stPopover"],[data-testid="stExpander"],
.sn-card,.sn-footer,.sn-member,.sn-emotion-panel{
 border:1px solid rgba(205,215,228,.22)!important;
 border-radius:18px!important;
 background:
  linear-gradient(118deg,rgba(255,255,255,.085),transparent 26%,rgba(255,255,255,.018) 62%,rgba(255,255,255,.055) 100%),
  linear-gradient(155deg,rgba(35,38,43,.88),rgba(10,11,13,.96) 58%,rgba(24,27,31,.9)) padding-box!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.12),inset 0 -16px 28px rgba(0,0,0,.32),0 12px 30px rgba(0,0,0,.34)!important;
}
.sn-footer{
 margin-top:42px!important;
 padding:clamp(24px,4vw,46px)!important;
 border-radius:26px!important;
 background:
  radial-gradient(ellipse at 50% 0%,rgba(230,237,246,.12),transparent 48%),
  linear-gradient(145deg,#202328 0%,#0b0d0f 48%,#171a1e 100%) padding-box!important;
}
.sn-footer-title{
 color:#dce2e9!important;
 font-size:12px!important;
 letter-spacing:.34em!important;
 margin-bottom:22px!important;
}
.sn-members{gap:16px!important}
.sn-member{
 min-height:100%!important;
 padding:20px!important;
 border-radius:17px!important;
 background:linear-gradient(145deg,rgba(255,255,255,.07),transparent 34%),linear-gradient(155deg,#202328,#0b0d10 72%,#181b1f)!important;
}
.sn-member-name{
 color:#e7ebf0!important;
 background:none!important;
 -webkit-text-fill-color:#e7ebf0!important;
 font-size:1.55rem!important;
 letter-spacing:.025em!important;
}
.sn-member-role{
 color:#aeb8c4!important;
 font-size:.72rem!important;
 letter-spacing:.12em!important;
}
.sn-member p{color:#c5ccd5!important;font-size:.95rem!important;line-height:1.65!important}
.sn-advisor-card{
 max-width:560px!important;margin:22px auto 0!important;padding:16px 24px!important;
 border:1px solid rgba(215,225,238,.22)!important;border-radius:18px!important;
 background:linear-gradient(145deg,rgba(255,255,255,.08),transparent 45%),#101215!important;
 box-shadow:inset 0 1px 0 #ffffff18,0 10px 24px #0008!important;
}
.sn-advisor-card span{color:#9da8b5!important;letter-spacing:.15em!important;font-size:.72rem!important}
.sn-advisor-card b{color:#e8edf3!important;font-size:1.4rem!important}
.sn-quote-card{
 position:relative;overflow:hidden;
 max-width:1040px!important;margin:26px auto 0!important;padding:clamp(24px,4vw,42px)!important;
 border:1px solid rgba(222,231,241,.3)!important;border-radius:22px!important;
 background:
  linear-gradient(112deg,transparent 12%,rgba(255,255,255,.09) 25%,transparent 39%,transparent 74%,rgba(255,255,255,.05) 87%,transparent),
  linear-gradient(150deg,#25292f,#0b0d10 62%,#1a1e23)!important;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.18),inset 0 -20px 30px rgba(0,0,0,.3),0 18px 36px #0009!important;
}
.sn-quote-card .sn-quote{
 color:#eef1f5!important;background:none!important;-webkit-text-fill-color:#eef1f5!important;
 font-size:clamp(1.35rem,2.5vw,2.05rem)!important;line-height:1.42!important;letter-spacing:.025em!important;
}
.sn-quote-card .sn-quote small{color:#aeb8c4!important;-webkit-text-fill-color:#aeb8c4!important;font-size:.78rem!important;letter-spacing:.2em!important}
.sn-disclaimer{color:#7f8995!important;font-size:.78rem!important;margin-top:24px!important}
@media(max-width:900px){
 .st-key-sn-topnav{border-radius:28px!important;padding:12px!important}
 .st-key-sn-topnav .sn-nav-profile span{display:none}
 .st-key-sn-topnav .sn-nav-brand{font-size:10px;letter-spacing:.12em}
 .st-key-sn-topnav .stButton>button{padding:7px 6px!important;font-size:10px!important}
}
@media(max-width:600px){
 .st-key-sn-topnav{margin:5px 0 18px!important;border-radius:22px!important;padding:10px 9px!important}
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]{gap:5px!important}
 .st-key-sn-topnav .stButton>button{min-height:36px!important;padding:6px 4px!important;font-size:9px!important;white-space:normal!important;line-height:1.1!important}
 .sn-nav-brand{font-size:9px!important;letter-spacing:.08em!important}
 .sn-nav-brand-mark{width:26px;height:26px}
 .sn-quote-card{padding:22px 16px!important}
 .sn-member{padding:16px!important}
}
@media(prefers-reduced-motion:reduce){
 .st-key-sn-topnav .stButton>button,
 .st-key-sn-topnav .stButton>button:before{animation:none!important;transition:none!important}
 .main .block-container{animation:none!important}
}

/* ---------- SON CİLA: CAM KAPSÜL, IŞIK GEÇİŞİ VE MOBİL AKIŞ ---------- */
.st-key-sn-topnav{
  border-radius:9999px!important;
  background:
    linear-gradient(112deg,rgba(255,255,255,.15),rgba(255,255,255,.018) 25%,transparent 48%,rgba(255,255,255,.035) 72%,rgba(255,255,255,.105)),
    linear-gradient(150deg,rgba(47,51,58,.78),rgba(7,9,11,.88) 52%,rgba(28,32,37,.78))!important;
  border-color:rgba(225,233,243,.30)!important;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.28),inset 0 -15px 26px rgba(0,0,0,.48),0 16px 38px rgba(0,0,0,.48),0 0 0 1px rgba(255,255,255,.025)!important;
}
.st-key-sn-topnav:before{
  background:linear-gradient(108deg,transparent 4%,rgba(255,255,255,.15) 16%,transparent 27%,transparent 69%,rgba(255,255,255,.09) 84%,transparent 96%)!important;
  opacity:.9!important;
}
.st-key-sn-topnav .stButton>button[kind="primary"],
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]{
  position:relative!important;isolation:isolate!important;overflow:hidden!important;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.98),inset 0 -7px 12px rgba(18,23,29,.18),0 4px 17px rgba(0,0,0,.34),0 0 18px rgba(218,228,240,.10)!important;
}
.st-key-sn-topnav .stButton>button[kind="primary"]:before,
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]:before{content:none!important}
.st-key-sn-topnav .stButton>button[kind="primary"]:after,
.st-key-sn-topnav .stButton>button[data-testid="stBaseButton-primary"]:after{
  content:""!important;position:absolute!important;z-index:3!important;top:-42%!important;bottom:-42%!important;
  left:-58%!important;width:32%!important;pointer-events:none!important;transform:skewX(-23deg)!important;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.98) 48%,rgba(255,255,255,.18) 72%,transparent)!important;
  filter:blur(.25px)!important;
  animation:snNavGlideRefined 1.18s cubic-bezier(.12,.74,.18,1) both!important;
}
@keyframes snNavGlideRefined{
  0%{left:-58%;opacity:0}
  9%{opacity:.98}
  34%{opacity:.9}
  68%{opacity:.52}
  100%{left:138%;opacity:0}
}
.st-key-sn-topnav .stButton>button:focus-visible{
  outline:2px solid rgba(232,239,248,.82)!important;outline-offset:3px!important;
}
.st-key-sn-topnav [data-testid="stExpander"]{
  border-color:rgba(210,220,232,.19)!important;
  background:linear-gradient(145deg,rgba(255,255,255,.045),rgba(0,0,0,.24)),rgba(8,10,12,.62)!important;
  -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);
}
.main .block-container{animation:snPageIn .46s cubic-bezier(.18,.72,.2,1) both!important}
.sn-footer{
  border-color:rgba(218,228,240,.34)!important;
  background:
    radial-gradient(ellipse at 50% 0%,rgba(220,230,242,.105),transparent 43%),
    linear-gradient(115deg,rgba(255,255,255,.075),transparent 23%,transparent 72%,rgba(255,255,255,.04)),
    linear-gradient(150deg,#24282e 0%,#0b0d10 48%,#191d22 100%) padding-box!important;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.20),inset 0 -24px 40px rgba(0,0,0,.48),0 24px 58px rgba(0,0,0,.55)!important;
}
.sn-member{border-color:rgba(204,215,229,.24)!important}
.sn-quote-card{
  background:
    linear-gradient(112deg,transparent 10%,rgba(255,255,255,.105) 23%,transparent 37%,transparent 72%,rgba(255,255,255,.055) 86%,transparent),
    radial-gradient(ellipse at 50% 0%,rgba(219,229,241,.10),transparent 58%),
    linear-gradient(150deg,#292e35,#0b0d10 65%,#1b2026)!important;
}
@media(max-width:900px){
  .st-key-sn-topnav{border-radius:9999px!important}
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]{
    overflow-x:auto!important;overflow-y:hidden!important;scrollbar-width:none!important;
    flex-wrap:nowrap!important;max-width:100%!important;
  }
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]::-webkit-scrollbar{display:none!important}
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
    flex:0 0 auto!important;width:auto!important;min-width:82px!important;
  }
}
@media(max-width:600px){
  .st-key-sn-topnav{border-radius:9999px!important;padding:9px 10px!important}
  .st-key-sn-topnav .stButton>button{font-size:10px!important;white-space:nowrap!important;padding:7px 9px!important}
  .sn-footer{border-radius:22px!important}
}
@media(prefers-reduced-motion:reduce){
  .st-key-sn-topnav .stButton>button:after{animation:none!important}
  .main .block-container{animation:none!important}
}
/* ---------- SON DÜZELTME: NAVİGASYONU GERÇEKTEN SABİTLE ---------- */
.st-key-sn-topnav{
 position:fixed!important;
 top:10px!important;
 left:50%!important;
 right:auto!important;
 transform:translateX(-50%)!important;
 width:min(760px,calc(100vw - 28px))!important;
 max-width:calc(100vw - 28px)!important;
 margin:0!important;
 z-index:100000!important;
 padding:7px 10px!important;
 border-radius:9999px!important;
}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{
 flex-wrap:nowrap!important;
 overflow:visible!important;
}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
 min-width:0!important;
 flex:1 1 0!important;
 width:auto!important;
}
.st-key-sn-topnav .stButton>button{
 min-height:32px!important;
 height:32px!important;
 padding:5px 8px!important;
 font-size:clamp(9px,.82vw,11px)!important;
 white-space:nowrap!important;
}
[data-testid="stMainBlockContainer"],.main .block-container{
 padding-top:5.25rem!important;
}
@media(max-width:600px){
 .st-key-sn-topnav{
  top:7px!important;
  width:calc(100vw - 18px)!important;
  max-width:calc(100vw - 18px)!important;
  padding:6px 7px!important;
 }
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]{
  gap:3px!important;
 }
 .st-key-sn-topnav [data-testid="stHorizontalBlock"]>[data-testid="column"]{
  min-width:0!important;
  flex:1 1 0!important;
 }
 .st-key-sn-topnav .stButton>button{
  min-height:29px!important;
  height:29px!important;
  padding:4px 3px!important;
  font-size:clamp(8px,2.15vw,10px)!important;
 }
 [data-testid="stMainBlockContainer"],.main .block-container{
  padding-top:4.6rem!important;
 }
}
/* GEZİNME TIKLAMA DÜZELTMESİ:
   Sabit konumlandırma Streamlit üst katmanıyla çakışıp tıklamaları engelleyebiliyordu.
   Navigasyonu normal belge akışına al; butonların üstünde görünmez katman bırakma. */
.st-key-sn-topnav{
  position:relative!important;
  top:auto!important;left:auto!important;right:auto!important;
  transform:none!important;
  z-index:20!important;
  width:100%!important;max-width:100%!important;
  margin:8px 0 18px!important;
  overflow:visible!important;
  pointer-events:auto!important;
}
.st-key-sn-topnav *{pointer-events:auto}
.st-key-sn-topnav [data-testid="stHorizontalBlock"]{
  position:relative!important;z-index:2!important;
  overflow:visible!important;
}
.st-key-sn-topnav .stButton,
.st-key-sn-topnav .stButton>div,
.st-key-sn-topnav .stButton>button{
  position:relative!important;
  z-index:3!important;
  pointer-events:auto!important;
}
.st-key-sn-topnav .stButton>button{
  cursor:pointer!important;
  touch-action:manipulation!important;
}
[data-testid="stMainBlockContainer"],.main .block-container{
  padding-top:1.25rem!important;
}
@media(max-width:600px){
  .st-key-sn-topnav{width:100%!important;max-width:100%!important;margin:6px 0 14px!important}
  .st-key-sn-topnav [data-testid="stHorizontalBlock"]{overflow-x:auto!important}
}

</style>""")
