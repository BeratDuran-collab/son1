"""Türkçe duygu sınıflandırma: doğrulanmış model varsa onu, yoksa şeffaf fizyolojik kural yedeğini kullanır.

Önemli bilimsel sınır: EKG/HRV tek başına mutluluk ve üzüntüyü güvenilir biçimde ayırt edemez.
Kural tabanı bu iki sınıfı tahmin etmez. Altı sınıflı model yalnızca gerçek, öznel duygu
etiketleriyle toplanmış eğitim verisiyle eğitilmelidir.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

LABELS = ("Heyecanlı", "Sakin", "Mutlu", "Üzgün", "Stresli", "Nötr")
FEATURES = ("bpm", "sdnn_ms", "rmssd_ms", "duration_s", "recommended_hz")
MODEL_PATH = Path(__file__).resolve().parent / "models" / "emotion_classifier.joblib"


def _features(analysis: Mapping[str, Any]) -> list[float]:
    """Modelin sabit özellik sırasını oluşturur; eksik HRV değerleri NaN olarak kalır."""
    import math
    values = []
    for key in FEATURES:
        value = analysis.get(key)
        try:
            number = float(value)
            values.append(number if math.isfinite(number) else float("nan"))
        except (TypeError, ValueError):
            values.append(float("nan"))
    return values


def _rule_fallback(analysis: Mapping[str, Any]) -> dict[str, Any]:
    """Mevcut recommendations.py kategorisini duygu iddiası olmadan fizyolojik etikete eşler."""
    if not analysis.get("is_valid"):
        return {"label": None, "method": "veri_yok", "confidence": None,
                "note": "Geçerli EKG ölçümü bulunmadığından sınıflandırma yapılmadı."}
    key = str(analysis.get("recommendation_key") or "")
    mapping = {
        "excited": ("Heyecanlı", "Yüksek nabız ve korunmuş HRV ile uyumlu fizyolojik örüntü."),
        "calm": ("Sakin", "Düşük-normal nabız ve yeterli HRV ile uyumlu fizyolojik örüntü."),
        "stress": ("Stresli", "Yüksek nabız ve düşük HRV ile uyumlu olabilen örüntü; efor ve başka etkenler de neden olabilir."),
        "high_arousal": ("Stresli", "Yüksek uyarılma örüntüsü; öznel duygu olarak doğrulanmış değildir."),
        "balanced": ("Nötr", "Dengeli fizyolojik örüntü; nötr duygu anlamına geldiği kanıtlanmış değildir."),
        "low_energy": ("Nötr", "Düşük enerji örüntüsü; duygu sınıfı belirlemek için yeterli değildir."),
    }
    item = mapping.get(key)
    if not item:
        return {"label": None, "method": "fizyolojik_kural_yedegi", "confidence": None,
                "note": "Mevcut fizyolojik kuralla güvenilir sınıf üretilemedi."}
    return {"label": item[0], "method": "fizyolojik_kural_yedegi", "confidence": None,
            "note": item[1] + " Mutlu/Üzgün sınıfları öznel etiketli veri olmadan tahmin edilmez."}


def classify_emotion(analysis: Mapping[str, Any], model_path: str | Path | None = None) -> dict[str, Any]:
    """Önce gerçek eğitilmiş modeli dener; model yoksa açıklanabilir kural yedeği döndürür."""
    path = Path(model_path) if model_path else MODEL_PATH
    if analysis.get("is_valid") and path.is_file():
        try:
            import joblib
            model_bundle = joblib.load(path)
            model = model_bundle.get("model") if isinstance(model_bundle, dict) else model_bundle
            feature_names = model_bundle.get("features", FEATURES) if isinstance(model_bundle, dict) else FEATURES
            row = _features(analysis)
            ordered = [row[FEATURES.index(name)] for name in feature_names]
            prediction = str(model.predict([ordered])[0])
            if prediction not in LABELS:
                raise ValueError("Model tanınmayan Türkçe sınıf döndürdü.")
            probabilities = None
            if hasattr(model, "predict_proba"):
                probabilities = model.predict_proba([ordered])[0]
            confidence = float(max(probabilities)) if probabilities is not None else None
            return {"label": prediction, "method": "egitilmis_model", "confidence": confidence,
                    "confidence_kind": "kalibre edilmemiş model sınıf olasılığı" if confidence is not None else None,
                    "note": "Sınıf, öznel etiketli eğitim verisiyle eğitilmiş modelden üretildi; olasılık kalibre edilmemiştir."}
        except Exception as exc:
            fallback = _rule_fallback(analysis)
            fallback["note"] += f" Model yüklenemedi/kullanılamadı ({type(exc).__name__}); yedek kullanıldı."
            return fallback
    return _rule_fallback(analysis)
