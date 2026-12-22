
import streamlit as st


# ---------------------------------------------------------
# SPEKTRAL NABIZ - GLOBAL ARKA PLAN VE TEMA
# ---------------------------------------------------------

GLOBAL_BACKGROUND_FIX = r"""
<style>

/* ---------------------------------------------------------
   GENEL UYGULAMA ZEMİNİ
--------------------------------------------------------- */

@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@300;400;500;600;700;800&display=swap');

html,
body,
[data-testid="stApp"],
.stApp {
    background-color: #090a0c !important;
    color: #e5e8ec !important;
    color-scheme: dark;
    font-family: 'Manrope', sans-serif !important;
}

/* Ana uygulama katmanları */
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
section[data-testid="stMain"],
.main,
.main > div,
[data-testid="stMainBlockContainer"] {
    background-color: #090a0c !important;
    color: #e5e8ec !important;
}

/* Metalik siyah arka plan */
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

/* Ana içerik alanı */
[data-testid="stMain"] > div,
[data-testid="stMainBlockContainer"],
.main .block-container {
    background: transparent !important;
}

/* Üst başlık ve araç çubukları */
[data-testid="stHeader"],
[data-testid="stToolbar"] {
    background: transparent !important;
}

/* Alt araç çubukları */
[data-testid="stBottom"],
[data-testid="stStatusWidget"] {
    background-color: transparent !important;
}

/* Sol menü */
[data-testid="stSidebar"],
[data-testid="stSidebarContent"] {
    background-color: #0b0c0f !important;
    color: #e5e8ec !important;
}

/* Genel metinler */
[data-testid="stMain"] p,
[data-testid="stMain"] span,
[data-testid="stMain"] label,
[data-testid="stMain"] li,
[data-testid="stMain"] small,
[data-testid="stMain"] .stMarkdown {
    color: #d5dae1;
}

/* Başlıklar */
[data-testid="stMain"] h1,
[data-testid="stMain"] h2,
[data-testid="stMain"] h3,
[data-testid="stMain"] h4 {
    color: #e7ebf0 !important;
}

/* Giriş alanları */
[data-testid="stMain"] input,
[data-testid="stMain"] textarea,
[data-testid="stMain"] [data-baseweb="select"] > div {
    background-color: #14171b !important;
    color: #e5e8ec !important;
    border-color: #555e69 !important;
}

/* Grafik alanları */
[data-testid="stPlotlyChart"],
[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"] {
    background: transparent !important;
}

/* Tablo alanları */
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    background-color: #111418 !important;
    border-color: #555e69 !important;
}

/* Bilgi kutuları */
[data-testid="stAlert"] {
    background-color: #171b20 !important;
    color: #e5e8ec !important;
}

/* İç bloklar */
[data-testid="stMain"] [data-testid="stVerticalBlock"] {
    background-color: transparent;
}

/* Butonlar */
[data-testid="stMain"] button {
    border-color: #626b77;
}


/* ---------------------------------------------------------
   GİRİŞ EKRANI - BAŞLIK VE AÇIKLAMA
--------------------------------------------------------- */

/* Giriş ekranındaki özel kapsayıcı */
.auth-shell {
    width: 100% !important;
    max-width: 100% !important;
    margin-left: auto !important;
    margin-right: auto !important;
    text-align: center !important;
    font-family: 'Manrope', sans-serif !important;
}

/* Giriş ekranı başlığı */
.auth-shell h1,
.auth-shell h2,
.auth-shell .auth-title,
.auth-shell .sn-title {
    width: 100% !important;
    text-align: center !important;
    font-family: 'Manrope', sans-serif !important;
    font-weight: 700 !important;
    letter-spacing: -1.2px !important;
    color: #e5e8ec !important;
    margin-left: auto !important;
    margin-right: auto !important;
}

/* Giriş ekranı açıklaması */
.auth-shell p,
.auth-shell .auth-description,
.auth-shell .sn-description {
    width: 100% !important;
    max-width: 680px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    text-align: center !important;
    font-family: 'Manrope', sans-serif !important;
    font-weight: 400 !important;
    line-height: 1.8 !important;
    color: #aeb6c1 !important;
}

/* Giriş ekranındaki başlık ve açıklama içeren
   Streamlit HTML bloklarının hizası */
[data-testid="stMain"] .auth-shell {
    text-align: center !important;
}

/* Giriş ekranında genel hizalama */
.auth-shell * {
    box-sizing: border-box;
}


/* ---------------------------------------------------------
   MOBİL GÖRÜNÜM
--------------------------------------------------------- */

@media (max-width: 768px) {
    .block-container {
        padding-top: 1rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }

    .auth-shell {
        padding-left: 8px !important;
        padding-right: 8px !important;
    }

    .auth-shell h1,
    .auth-shell h2,
    .auth-shell .auth-title,
    .auth-shell .sn-title {
        letter-spacing: -0.6px !important;
    }

    .auth-shell p,
    .auth-shell .auth-description,
    .auth-shell .sn-description {
        font-size: 14px !important;
    }
}

</style>
"""


# ---------------------------------------------------------
# TEMA UYGULAMA
# ---------------------------------------------------------

def apply_theme():
    st.markdown(
        GLOBAL_BACKGROUND_FIX,
        unsafe_allow_html=True
    )
