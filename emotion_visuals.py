"""Duygu görselleştirmeleri; sınıflandırma kaynağı ve belirsizlik açıkça gösterilir."""
from __future__ import annotations

from html import escape

EMOTIONS = ["HEYECANLI", "SAKİN", "MUTLU", "ÜZGÜN", "STRESLİ", "NÖTR"]
_SUPPORTED = {
    "excited": "HEYECANLI", "calm": "SAKİN", "stress": "STRESLİ",
    "high_arousal": "STRESLİ", "balanced": "NÖTR", "low_energy": "NÖTR",
}
_EMOTION_SLUGS = {
    "SAKİN": "calm", "MUTLU": "happy", "ÜZGÜN": "sad",
    "STRESLİ": "stress", "HEYECANLI": "excited", "NÖTR": "neutral",
}
# Simplified continent-like landmasses. They are visual textures, not geographic data.
_LAND = {
    "calm": "M14 24 C22 13 35 15 37 25 L33 34 24 37 19 47 11 42 9 33 Z M55 19 C65 13 79 20 79 29 L72 35 68 46 59 43 54 32 Z M39 52 C50 46 60 53 58 64 L51 73 46 88 37 78 35 64 Z M72 61 L83 58 89 66 84 76 74 73 Z",
    "happy": "M12 29 C19 16 34 16 40 25 L36 38 25 42 18 52 10 44 Z M54 15 L73 18 83 30 75 40 64 36 58 48 48 36 Z M34 55 C44 48 58 54 57 66 L49 77 45 91 36 79 30 67 Z M73 61 L86 60 90 71 80 80 71 73 Z",
    "sad": "M13 25 L28 16 41 24 38 36 27 43 18 51 9 41 Z M56 17 C69 12 83 22 80 34 L68 42 60 35 51 29 Z M35 52 L49 47 58 59 53 75 44 90 36 78 30 65 Z M72 58 L86 63 88 76 77 80 68 70 Z",
    "stress": "M12 22 L25 16 38 24 35 35 22 42 15 52 8 40 Z M57 14 L73 20 82 31 76 42 65 39 55 30 Z M33 53 L44 48 57 56 54 69 45 89 37 81 29 67 Z M72 60 L86 58 92 68 82 80 71 74 Z",
    "excited": "M11 27 C20 14 32 16 39 26 L34 38 24 41 17 50 8 41 Z M54 17 L69 12 84 25 78 39 65 42 57 33 Z M33 53 C43 46 57 52 59 65 L49 77 43 91 35 79 29 66 Z M72 60 L87 62 90 74 79 81 69 72 Z",
    "neutral": "M13 25 L27 17 41 23 38 36 27 42 17 50 9 40 Z M56 18 L70 15 83 28 77 40 65 39 55 30 Z M34 53 L49 48 58 59 53 74 44 89 36 80 29 66 Z M73 61 L86 59 90 70 81 80 70 73 Z",
}


def _sphere_markup(slug: str) -> str:
    land = _LAND.get(slug, _LAND["neutral"])
    seed = {"calm": 12, "happy": 26, "sad": 38, "stress": 44, "excited": 58, "neutral": 72}.get(slug, 72)
    return (
        '<div class="sn-emotion-sphere" aria-hidden="true">'
        f'<svg class="sn-sphere-map" viewBox="0 0 100 100" role="presentation">'
        f'<defs><clipPath id="clip-{slug}"><circle cx="50" cy="50" r="48"/></clipPath>'
        f'<radialGradient id="globe-{slug}" cx="30%" cy="22%" r="78%"><stop offset="0" stop-color="var(--land)" stop-opacity=".95"/>'
        f'<stop offset=".38" stop-color="var(--planet)"/><stop offset="1" stop-color="#05080d"/></radialGradient>'
        f'<filter id="noise-{slug}"><feTurbulence type="fractalNoise" baseFrequency=".72" numOctaves="3" seed="{seed}"/><feColorMatrix values=".25 0 0 0 .3 0 .25 0 0 .35 0 0 .3 0 .45 0 0 0 .20 0"/></filter></defs>'
        f'<g clip-path="url(#clip-{slug})"><circle cx="50" cy="50" r="48" fill="url(#globe-{slug})"/>'
        f'<path d="{land}" fill="var(--land)" fill-opacity=".78" stroke="var(--land)" stroke-opacity=".45" stroke-width="1.2"/>'
        f'<rect width="100" height="100" filter="url(#noise-{slug})" opacity=".42" mix-blend-mode="screen"/>'
        '<path d="M-2 40 Q24 28 50 43 T102 35 M-2 69 Q24 57 50 72 T102 64" fill="none" stroke="#ffffff" stroke-opacity=".18" stroke-width="1"/>'
        '<path d="M8 50 Q50 8 92 50 M8 50 Q50 92 92 50 M50 2 Q25 50 50 98 M50 2 Q75 50 50 98" fill="none" stroke="#ffffff" stroke-opacity=".16" stroke-width=".65"/>'
        '</g><circle cx="50" cy="50" r="48" fill="none" stroke="#ffffff" stroke-opacity=".32" stroke-width="1.1"/>'
        '</svg><span class="sn-sphere-meridians"></span><span class="sn-sphere-atmosphere"></span><span class="sn-sphere-particles"></span></div>'
    )


def render_emotion_visual(recommendation, emotion_result=None) -> str:
    active = _SUPPORTED.get(getattr(recommendation, "key", ""))
    predicted = (emotion_result or {}).get("label") if isinstance(emotion_result, dict) else None
    no_data = recommendation is None and not predicted
    cards = []
    for name in EMOTIONS:
        is_active = name == active
        is_predicted = bool(predicted and name.casefold() == predicted.casefold())
        state = (
            "VERİ BEKLENİYOR" if no_data
            else "MODEL SINIFI" if (is_predicted and emotion_result.get("method") == "egitilmis_model")
            else "FİZYOLOJİK EĞİLİM" if is_predicted
            else "AKTİF EĞİLİM" if is_active
            else ("MODEL ÇIKTISI YOK" if name in ("MUTLU", "ÜZGÜN") else "PASİF")
        )
        slug = _EMOTION_SLUGS.get(name, "neutral")
        cards.append(
            f'<div class="sn-emotion-item {"is-active" if (is_active or is_predicted) else ""}" data-emotion="{slug}">'
            f'{_sphere_markup(slug)}'
            f'<div class="sn-emotion-name">{escape(name)}</div>'
            f'<div class="sn-emotion-state">{state}</div></div>'
        )
    current = escape(predicted or getattr(recommendation, "label", None) or "N/A")
    confidence = escape(str((emotion_result or {}).get("confidence") if (emotion_result or {}).get("confidence") is not None else "N/A"))
    basis = escape(str((emotion_result or {}).get("method") or getattr(recommendation, "basis", None) or "Veri yok"))
    return (
        '<section class="sn-emotion-panel">'
        '<div class="sn-emotion-head"><div><div class="sn-micro-label">BIOMETRIC STATE VISUALIZATION</div>'
        '<h3>Fizyolojik durum küreleri</h3></div>'
        f'<div class="sn-emotion-current"><span>MEVCUT KATEGORİ</span><b>{current}</b><small>Güven etiketi: {confidence} · {basis}</small></div></div>'
        f'<div class="sn-emotion-grid">{"".join(cards)}</div>'
        '<p class="sn-emotion-note">Bu çıktı duygu tanısı değildir. Küre dokuları yalnızca görselleştirme katmanıdır; fizyolojik eğilim, katılımcının öznel duygu bildiriminin yerine geçmez. Mutlu/Üzgün için etiketli eğitim verisi gerekir.</p>'
        '</section>'
    )
