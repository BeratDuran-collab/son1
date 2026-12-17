
def render_emotion_visual(recommendation, emotion_result=None) -> str:
    """
    Duygu görselleştirmesini güvenli HTML olarak üretir.
    Çıktı analysis.py içerisinde components.html() ile gösterilmelidir.
    """

    # Sözlük veya nesne olarak gelen model sonucunu destekle.
    predicted_value = _get_value(emotion_result, "label")
    method = (
        _get_value(emotion_result, "method")
        or _get_value(recommendation, "basis")
        or "Veri yok"
    )

    confidence_value = _get_value(
        emotion_result, "confidence"
    )

    confidence = (
        str(confidence_value)
        if confidence_value is not None
        else "N/A"
    )

    # Öneri anahtarını oku ve duygu kategorisine dönüştür.
    recommendation_key = _get_value(
        recommendation, "key", ""
    )

    recommendation_key = (
        str(recommendation_key).strip().casefold()
        if recommendation_key
        else ""
    )

    active = _SUPPORTED.get(recommendation_key)

    # Modelin tahmin ettiği duygu, öneri kategorisinden önceliklidir.
    predicted = _normalize_emotion(predicted_value)
    current_emotion = predicted or active

    no_data = (
        recommendation is None
        and predicted is None
    )

    # Model ve kaynak bilgilerini güvenli metne dönüştür.
    method_text = escape(str(method))
    confidence_text = escape(confidence)

    current_label = (
        predicted_value
        or _get_value(recommendation, "label")
        or "N/A"
    )

    current_text = escape(str(current_label))

    method_normalized = (
        str(method).strip().casefold()
        .replace("ı", "i")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ş", "s")
        .replace("ö", "o")
        .replace("ç", "c")
    )

    model_method = method_normalized in {
        "egitilmis_model",
        "trained_model",
        "machine_learning",
        "ml_model",
    }

    # Aktif duygu bölgesinin rengini belirle.
    active_slug = (
        _EMOTION_SLUGS.get(current_emotion)
        if current_emotion
        else None
    )

    # Duygu kategorilerini oluştur.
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
        font-family: Arial, sans-serif;
        padding: 18px 0;
        background: transparent;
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
        background: radial-gradient(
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
        filter: drop-shadow(
            0 18px 30px rgba(0, 0, 0, .55)
        );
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
