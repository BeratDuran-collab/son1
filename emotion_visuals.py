
"""Spektral Nabız - 3D duygu küresi görselleştirmesi."""

from __future__ import annotations

from html import escape
from uuid import uuid4


EMOTIONS = [
    "HEYECANLI", "SAKİN", "MUTLU",
    "ÜZGÜN", "STRESLİ", "NÖTR"
]

_SUPPORTED = {
    "excited": "HEYECANLI",
    "calm": "SAKİN",
    "stress": "STRESLİ",
    "high_arousal": "STRESLİ",
    "balanced": "NÖTR",
    "low_energy": "NÖTR",
}

_EMOTION_SLUGS = {
    "SAKİN": "calm",
    "MUTLU": "happy",
    "ÜZGÜN": "sad",
    "STRESLİ": "stress",
    "HEYECANLI": "excited",
    "NÖTR": "neutral",
}

_COLORS = {
    "calm": "#32D5CE",
    "happy": "#E9BD67",
    "sad": "#5798E8",
    "stress": "#A77BEF",
    "excited": "#F18470",
    "neutral": "#AEBECD",
}

# Küre üzerindeki altı ayrı organik bölge.
# Bunlar görsel temsildir, coğrafi veya tıbbi veri değildir.
_REGIONS = {
    "calm": (
        "M 7,25 C 13,9 29,7 39,17 "
        "C 47,25 42,39 32,44 "
        "C 23,51 10,44 7,25 Z"
    ),
    "happy": (
        "M 47,9 C 61,1 78,8 84,20 "
        "C 91,32 80,43 68,40 "
        "C 55,38 48,29 47,9 Z"
    ),
    "sad": (
        "M 4,53 C 13,43 27,47 34,55 "
        "C 42,65 34,82 21,85 "
        "C 8,87 1,69 4,53 Z"
    ),
    "stress": (
        "M 39,43 C 48,34 61,43 62,54 "
        "L 56,67 64,78 52,91 "
        "L 39,79 43,65 33,55 Z"
    ),
    "excited": (
        "M 72,44 C 84,37 97,47 96,59 "
        "C 95,72 83,78 74,69 "
        "C 67,62 65,51 72,44 Z"
    ),
    "neutral": (
        "M 57,13 C 65,10 73,14 76,22 "
        "C 80,31 73,37 65,35 "
        "C 57,32 54,21 57,13 Z"
    ),
}


def _get_value(obj, key, default=None):
    """Nesne veya sözlük üzerinden güvenli değer okur."""
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def _normalize_emotion(value):
    """Model etiketini uygulamanın duygu kategorisine dönüştürür."""
    if not value:
        return None

    value = str(value).strip()

    upper = value.upper()

    if upper in EMOTIONS:
        return upper

    normalized = value.casefold()

    if normalized in _SUPPORTED:
        return _SUPPORTED[normalized]

    aliases = {
        "happy": "MUTLU",
        "sad": "ÜZGÜN",
        "neutral": "NÖTR",
        "mutlu": "MUTLU",
        "üzgün": "ÜZGÜN",
        "nötr": "NÖTR",
        "sakin": "SAKİN",
        "stresli": "STRESLİ",
        "heyecanlı": "HEYECANLI",
    }

    return aliases.get(normalized)


def _sphere_markup(active_slug=None):
    """Tek büyük, çok renkli ve animasyonlu duygu küresini üretir."""

    uid = "sn-" + uuid4().hex[:10]

    region_markup = []

    for slug, path in _REGIONS.items():
        color = _COLORS[slug]
        active_class = (
            "sn-region-active"
            if slug == active_slug
            else ""
        )

        region_markup.append(
            f'<path class="sn-region {active_class}" '
            f'data-region="{slug}" '
            f'd=" {path} " '
            f'fill="{color}" '
            f'fill-opacity=".88" '
            f'stroke="{color}" '
            f'stroke-width=".65"/>'
        )

    regions = "".join(region_markup)

    return f"""
    <div class="sn-globe-stage" aria-label="Altı kategorili duygu küresi">

        <div class="sn-orbit sn-orbit-one"></div>
        <div class="sn-orbit sn-orbit-two"></div>

        <div class="sn-globe-shadow"></div>

        <div class="sn-globe">

            <div class="sn-globe-surface">

                <svg class="sn-globe-svg"
                     viewBox="0 0 100 100"
                     xmlns="http://www.w3.org/2000/svg"
                     role="presentation">

                    <defs>

                        <clipPath id="{uid}-clip">
                            <circle cx="50" cy="50" r="48"/>
                        </clipPath>

                        <radialGradient id="{uid}-base"
                                        cx="30%" cy="22%" r="85%">
                            <stop offset="0%" stop-color="#304B5D"/>
                            <stop offset="40%" stop-color="#172D3D"/>
                            <stop offset="78%" stop-color="#0B1723"/>
                            <stop offset="100%" stop-color="#03070D"/>
                        </radialGradient>

                        <radialGradient id="{uid}-shine"
                                        cx="28%" cy="18%" r="70%">
                            <stop offset="0%" stop-color="#FFFFFF"
                                  stop-opacity=".38"/>
                            <stop offset="45%" stop-color="#B5E9FF"
                                  stop-opacity=".08"/>
                            <stop offset="100%" stop-color="#FFFFFF"
                                  stop-opacity="0"/>
                        </radialGradient>

                        <linearGradient id="{uid}-shade"
                                        x1="0%" y1="0%" x2="100%" y2="0%">
                            <stop offset="0%" stop-color="#000000"
                                  stop-opacity=".08"/>
                            <stop offset="65%" stop-color="#000000"
                                  stop-opacity=".02"/>
                            <stop offset="100%" stop-color="#000000"
                                  stop-opacity=".72"/>
                        </linearGradient>

                        <filter id="{uid}-glow">
                            <feGaussianBlur stdDeviation="1.5"
                                            result="blur"/>
                            <feMerge>
                                <feMergeNode in="blur"/>
                                <feMergeNode in="SourceGraphic"/>
                            </feMerge>
                        </filter>

                    </defs>

                    <g clip-path="url(#{uid}-clip)">

                        <circle cx="50" cy="50" r="48"
                                fill="url(#{uid}-base)"/>

                        <g class="sn-map-moving">
                            {regions}
                            <g transform="translate(100 0)">
                                {regions}
                            </g>
                        </g>

                        <!-- Enlem çizgileri -->
                        <g class="sn-grid-lines">
                            <ellipse cx="50" cy="50" rx="47" ry="14"/>
                            <ellipse cx="50" cy="50" rx="47" ry="28"/>
                            <ellipse cx="50" cy="50" rx="47" ry="39"/>

                            <!-- Boylam çizgileri -->
                            <ellipse cx="50" cy="50" rx="14" ry="48"/>
                            <ellipse cx="50" cy="50" rx="29" ry="48"/>
                            <ellipse cx="50" cy="50" rx="40" ry="48"/>

                            <path d="M2 50 H98"/>
                            <path d="M50 2 V98"/>
                        </g>

                        <!-- Yüzey yansımaları -->
                        <circle cx="50" cy="50" r="48"
                                fill="url(#{uid}-shine)"/>

                        <circle cx="50" cy="50" r="48"
                                fill="url(#{uid}-shade)"/>

                        <!-- Mikro yüzey dokusu -->
                        <g class="sn-surface-detail">
                            <path d="M8 35 Q28 25 48 35 T94 32"/>
                            <path d="M4 63 Q25 53 50 64 T98 60"/>
                            <path d="M12 78 Q36 67 59 79 T94 75"/>
                        </g>

                    </g>

                    <circle cx="50" cy="50" r="48"
                            fill="none"
                            stroke="#D9F4FF"
                            stroke-opacity=".65"
                            stroke-width=".65"/>

                </svg>

                <div class="sn-globe-highlight"></div>
                <div class="sn-globe-atmosphere"></div>

            </div>
        </div>

        <div class="sn-globe-caption">
            <span class="sn-caption-dot"></span>
            SPECTRAL BIOMETRIC GLOBE
        </div>

    </div>
    """


def render_emotion_visual(recommendation, emotion_result=None) -> str:
    """
    Duygu görselleştirmesini HTML olarak üretir.

    recommendation:
        Mevcut duygu önerisi nesnesi.

    emotion_result:
        Modelin duygu sınıfı, yöntemi ve güven değeri.
    """

    emotion_result = (
        emotion_result
        if isinstance(emotion_result, dict)
        else {}
    )

    # Öneri ve model sonuçlarını ayrı ayrı oku.
    recommendation_key = _get_value(
        recommendation, "key", ""
    )

    active = _SUPPORTED.get(
        str(recommendation_key).casefold()
    )

    predicted_value = emotion_result.get("label")
    predicted = _normalize_emotion(predicted_value)

    current_emotion = predicted or active

    no_data = (
        recommendation is None
        and not predicted
    )

    method = (
        emotion_result.get("method")
        or _get_value(recommendation, "basis")
        or "Veri yok"
    )

    confidence_value = emotion_result.get("confidence")

    confidence = (
        str(confidence_value)
        if confidence_value is not None
        else "N/A"
    )

    current_label = (
        predicted_value
        or _get_value(recommendation, "label")
        or "N/A"
    )

    method_text = escape(str(method))
    confidence_text = escape(confidence)
    current_text = escape(str(current_label))

    model_method = str(method).casefold() == "egitilmis_model"

    # Aktif duygu bölgesinin rengi.
    active_slug = (
        _EMOTION_SLUGS.get(current_emotion)
        if current_emotion
        else None
    )

    # Duygu açıklamaları.
    descriptions = {
        "SAKİN": "Düşük uyarılma ve sakinlik eğilimi",
        "MUTLU": "Pozitif duygu kategorisi",
        "ÜZGÜN": "Üzüntü kategorisi",
        "STRESLİ": "Yüksek uyarılma ve stres eğilimi",
        "HEYECANLI": "Yüksek enerji ve heyecan eğilimi",
        "NÖTR": "Belirgin kategori dışı durum",
    }

    legend_items = []

    for name in EMOTIONS:

        slug = _EMOTION_SLUGS[name]
        color = _COLORS[slug]

        is_active = name == current_emotion

        if no_data:
            state = "VERİ BEKLENİYOR"

        elif is_active and predicted and model_method:
            state = "MODEL SINIFI"

        elif is_active and predicted:
            state = "FİZYOLOJİK EĞİLİM"

        elif is_active:
            state = "AKTİF EĞİLİM"

        else:
            state = "PASİF"

        active_class = (
            "sn-legend-active"
            if is_active
            else ""
        )

        legend_items.append(
            f"""
            <div class="sn-legend-item {active_class}"
                 data-emotion="{slug}">

                <span class="sn-legend-color"
                      style="--emotion-color:{color}">
                </span>

                <span class="sn-legend-content">
                    <b>{escape(name)}</b>
                    <small>{escape(state)}</small>
                </span>

            </div>
            """
        )

    legend_html = "".join(legend_items)

    description = (
        descriptions.get(current_emotion, "Henüz sınıflandırma yok")
    )

    return f"""
    <style>

    .sn-emotion-panel {{
        --sn-bg: #080D13;
        --sn-panel: #101821;
        --sn-border: rgba(184, 207, 225, .15);
        --sn-text: #E3EDF5;
        --sn-muted: #8293A3;

        width: 100%;
        color: var(--sn-text);
        font-family: inherit;
        padding: 18px 0;
    }}

    .sn-emotion-panel * {{
        box-sizing: border-box;
    }}

    .sn-emotion-head {{
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 18px;
        margin-bottom: 12px;
    }}

    .sn-micro-label {{
        color: #7E9BAC;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 3px;
        margin-bottom: 8px;
    }}

    .sn-emotion-head h3 {{
        color: #E5EDF5;
        font-size: 21px;
        font-weight: 600;
        margin: 0;
    }}

    .sn-emotion-current {{
        min-width: 190px;
        padding: 13px 17px;
        border: 1px solid var(--sn-border);
        border-radius: 12px;
        background: linear-gradient(
            145deg,
            rgba(27, 41, 54, .86),
            rgba(9, 15, 23, .96)
        );
    }}

    .sn-emotion-current span {{
        display: block;
        color: #8195A6;
        font-size: 9px;
        letter-spacing: 2px;
        margin-bottom: 6px;
    }}

    .sn-emotion-current b {{
        display: block;
        font-size: 18px;
        color: #EAF5FC;
        letter-spacing: 1px;
    }}

    .sn-emotion-current small {{
        display: block;
        margin-top: 6px;
        font-size: 10px;
        color: #8EA2B2;
        overflow-wrap: anywhere;
    }}

    .sn-globe-stage {{
        height: 410px;
        width: 100%;
        position: relative;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        isolation: isolate;
        background:
            radial-gradient(
                ellipse at 50% 48%,
                rgba(39, 77, 99, .20),
                rgba(8, 13, 19, 0) 65%
            );
    }}

    .sn-globe {{
        position: relative;
        width: min(300px, 65vw);
        aspect-ratio: 1;
        z-index: 2;
        border-radius: 50%;
        filter: drop-shadow(0 18px 30px rgba(0, 0, 0, .55));
    }}

    .sn-globe-surface {{
        width: 100%;
        height: 100%;
        position: relative;
        overflow: hidden;
        border-radius: 50%;
        background: #0B1723;
        box-shadow:
            inset -25px -10px 45px rgba(0, 0, 0, .78),
            inset 10px 8px 24px rgba(255, 255, 255, .08),
            0 0 28px rgba(68, 167, 211, .16),
            0 0 75px rgba(37, 120, 166, .10);
    }}

    .sn-globe-svg {{
        position: absolute;
        width: 100%;
        height: 100%;
        inset: 0;
        overflow: hidden;
    }}

    .sn-map-moving {{
        animation: sn-map-rotation 32s linear infinite;
        transform-origin: 50px 50px;
    }}

    .sn-region {{
        stroke-linejoin: round;
        transition: opacity .5s ease, filter .5s ease;
    }}

    .sn-region-active {{
        filter: drop-shadow(0 0 2px #FFFFFF);
        stroke: #FFFFFF;
        stroke-width: 1.3;
        fill-opacity: 1;
    }}

    .sn-grid-lines {{
        fill: none;
        stroke: #D7F1FF;
        stroke-width: .38;
        stroke-opacity: .25;
    }}

    .sn-surface-detail {{
        fill: none;
        stroke: #FFFFFF;
        stroke-width: .45;
        stroke-opacity: .17;
    }}

    .sn-globe-highlight {{
        position: absolute;
        inset: 0;
        border-radius: 50%;
        background: linear-gradient(
            135deg,
            rgba(255, 255, 255, .18),
            transparent 32%,
            transparent 70%,
            rgba(0, 0, 0, .32)
        );
        pointer-events: none;
    }}

    .sn-globe-atmosphere {{
        position: absolute;
        inset: -5%;
        border-radius: 50%;
        border: 1px solid rgba(113, 210, 244, .42);
        box-shadow:
            0 0 12px rgba(67, 190, 230, .18),
            inset 0 0 15px rgba(94, 185, 224, .12);
        pointer-events: none;
    }}

    .sn-globe-shadow {{
        position: absolute;
        width: 240px;
        height: 30px;
        left: 50%;
        bottom: 36px;
        transform: translateX(-50%);
        border-radius: 50%;
        background: rgba(0, 0, 0, .46);
        filter: blur(16px);
    }}

    .sn-orbit {{
        position: absolute;
        width: 360px;
        height: 115px;
        border: 1px solid rgba(108, 177, 207, .20);
        border-radius: 50%;
        z-index: 1;
        pointer-events: none;
    }}

    .sn-orbit-one {{
        transform: rotate(-24deg);
    }}

    .sn-orbit-two {{
        transform: rotate(30deg) scale(.91);
        border-color: rgba(174, 196, 213, .12);
    }}

    .sn-globe-caption {{
        position: absolute;
        bottom: 13px;
        left: 50%;
        transform: translateX(-50%);
        color: #8CA8BA;
        font-size: 9px;
        letter-spacing: 3px;
        white-space: nowrap;
        display: flex;
        align-items: center;
        gap: 8px;
    }}

    .sn-caption-dot {{
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #39C7D5;
        box-shadow: 0 0 10px #39C7D5;
    }}

    .sn-legend {{
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 9px;
        margin-top: 8px;
    }}

    .sn-legend-item {{
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
        padding: 12px 10px;
        background: linear-gradient(
            145deg,
            rgba(22, 33, 45, .80),
            rgba(10, 17, 25, .88)
        );
        border: 1px solid var(--sn-border);
        border-radius: 9px;
        transition: border-color .3s ease, background .3s ease;
    }}

    .sn-legend-active {{
        border-color: rgba(122, 207, 226, .62);
        background: rgba(34, 70, 85, .28);
        box-shadow: inset 0 0 14px rgba(67, 176, 203, .07);
    }}

    .sn-legend-color {{
        flex: 0 0 9px;
        width: 9px;
        height: 9px;
        border-radius: 50%;
        background: var(--emotion-color);
        box-shadow: 0 0 10px var(--emotion-color);
    }}

    .sn-legend-content {{
        min-width: 0;
    }}

    .sn-legend-content b {{
        display: block;
        font-size: 10px;
        color: #DCE8F0;
        letter-spacing: 1px;
    }}

    .sn-legend-content small {{
        display: block;
        font-size: 9px;
        margin-top: 4px;
        color: #8296A6;
        overflow-wrap: anywhere;
    }}

    .sn-emotion-note {{
        color: #8293A1;
        font-size: 10px;
        line-height: 1.7;
        margin-top: 16px;
        padding: 12px 14px;
        border-left: 2px solid rgba(80, 163, 191, .55);
        background: rgba(17, 29, 40, .48);
        border-radius: 0 7px 7px 0;
    }}

    @keyframes sn-map-rotation {{
        from {{ transform: translateX(0); }}
        to {{ transform: translateX(-100px); }}
    }}

    @media (max-width: 600px) {{

        .sn-emotion-head h3 {{
            font-size: 18px;
        }}

        .sn-globe-stage {{
            height: 350px;
        }}

        .sn-globe {{
            width: min(250px, 68vw);
        }}

        .sn-legend {{
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }}

        .sn-emotion-current {{
            width: 100%;
        }}
    }}

    @media (prefers-reduced-motion: reduce) {{
        .sn-map-moving {{
            animation: none;
        }}
    }}

    </style>

    <section class="sn-emotion-panel">

        <div class="sn-emotion-head">

            <div>
                <div class="sn-micro-label">
                    BIOMETRIC STATE VISUALIZATION
                </div>

                <h3>Duygu Durumu Küresi</h3>
            </div>

            <div class="sn-emotion-current">

                <span>MEVCUT KATEGORİ</span>

                <b>{current_text}</b>

                <small>
                    Güven: {confidence_text}
                    · Kaynak: {method_text}
                </small>

            </div>

        </div>

        {_sphere_markup(active_slug)}

        <div class="sn-legend">
            {legend_html}
        </div>

        <p class="sn-emotion-note">
            Bu görselleştirme fizyolojik sinyallerden elde edilen
            sınıflandırma sonuçlarını temsil eder; tek başına duygu
            tanısı değildir. Duygu kategorileri bilimsel olarak
            doğrulanmış kişisel duygu ölçümleriyle eşdeğer değildir.
            Küre üzerindeki renkli bölgeler görsel temsildir.
        </p>

    </section>
    """
