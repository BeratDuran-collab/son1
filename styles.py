
# ---------------------------------------------------------
# STREAMLIT ANA ARKA PLAN VE KATMAN DÜZELTMESİ
# ---------------------------------------------------------

GLOBAL_BACKGROUND_FIX = r"""
<style>
/* Tarayıcı ve Streamlit ana uygulama zemini */
html,
body,
[data-testid="stApp"],
.stApp {
    background-color: #090a0c !important;
    color: #e5e8ec !important;
    color-scheme: dark;
}

/* Ana uygulama içerik katmanları */
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
section[data-testid="stMain"],
.main,
.main > div,
[data-testid="stMainBlockContainer"] {
    background-color: #090a0c !important;
    color: #e5e8ec !important;
}

/* İçerik alanına mevcut metalik siyah arka planı uygula */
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

/* Ana içerik kutusu şeffaf kalmalı */
[data-testid="stMain"] > div,
[data-testid="stMainBlockContainer"],
.main .block-container {
    background: transparent !important;
}

/* Üst Streamlit başlığı */
[data-testid="stHeader"],
[data-testid="stToolbar"] {
    background: transparent !important;
}

/* Alt durum ve araç çubukları */
[data-testid="stBottom"],
[data-testid="stStatusWidget"] {
    background-color: transparent !important;
}

/* Sol menü arka planını koru */
[data-testid="stSidebar"],
[data-testid="stSidebarContent"] {
    background-color: #0b0c0f !important;
    color: #e5e8ec !important;
}

/* Genel metin renkleri */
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

/* Form ve giriş alanları */
[data-testid="stMain"] input,
[data-testid="stMain"] textarea,
[data-testid="stMain"] [data-baseweb="select"] > div {
    background-color: #14171b !important;
    color: #e5e8ec !important;
    border-color: #555e69 !important;
}

/* Grafiklerin dış alanı */
[data-testid="stPlotlyChart"],
[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"] {
    background: transparent !important;
}

/* Tablo dış alanları */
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

/* Beyaz arka planı zorlayan genel içerik kapsayıcılarını engelle */
[data-testid="stMain"] [data-testid="stVerticalBlock"] {
    background-color: transparent;
}

/* Mobil görünüm */
@media (max-width: 768px) {
    .block-container {
        padding-top: 1rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
}
</style>
"""


# ---------------------------------------------------------
# TEMA UYGULAMA
# ---------------------------------------------------------

def apply_theme():
    st.markdown(
        CSS + GLOBAL_BACKGROUND_FIX,
        unsafe_allow_html=True
    )
