
"""
EKG ölçümüne göre fizyolojik uyarılma durumu ve deneysel öneriler.

ÖNEMLİ:
- EKG tek başına kişinin öznel duygusunu belirleyemez.
- Etiketler BPM ve geçerli olduğunda RMSSD verilerine dayalı
  fizyolojik uyarılma eğilimleridir.
- Frekans eşleştirmeleri araştırma prototipinin deneysel hipotezidir.
- Bu frekanslar kanıtlanmış tedavi veya tıbbi müdahale değildir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Recommendation:
    """EKG ölçümünden üretilen fizyolojik değerlendirme ve öneri."""

    key: str
    label: str
    summary: str
    hz: int
    hz_reason: str
    tips: list[str] = field(default_factory=list)
    breathing: str = ""
    confidence: str = "orta"
    basis: str = ""

    def speech(self) -> str:
        tips_text = ". ".join(self.tips[:3])

        return (
            f"Ölçümünüze göre fizyolojik durumunuz: {self.label}. "
            f"{self.summary} "
            f"Deneysel frekans önerisi {self.hz} hertz. "
            f"{self.hz_reason} "
            f"Günlük yaşam için önerilerim: {tips_text}. "
            f"{self.breathing} "
            "Bu sonuç tıbbi tanı değildir; araştırma prototipinin çıktısıdır."
        )

    def speech_part(self, part: str) -> str:
        """
        Tek bir bölümü seslendirir.

        Desteklenen bölümler:
        mood, freq, reason, daily, breath, all, brief
        """
        daily = ". ".join(self.tips)

        if part == "mood":
            return (
                f"Fizyolojik durumunuz: {self.label}. "
                f"{self.summary} "
                "Bu bir tıbbi tanı değil, fizyolojik uyarılma eğilimidir."
            )

        if part == "freq":
            return (
                f"Deneysel frekans önerisi {self.hz} hertz. "
                "Bu değer araştırma amaçlı bir uyaran seçimidir."
            )

        if part == "reason":
            return (
                f"{self.hz} hertz için deneysel gerekçe: "
                f"{self.hz_reason}"
            )

        if part == "daily":
            return f"Günlük yaşam önerilerim: {daily}."

        if part == "breath":
            return f"Nefes önerim: {self.breathing}"

        if part == "all":
            return self.speech()

        return (
            f"Fizyolojik durumunuz: {self.label}. "
            f"Deneysel frekans önerisi {self.hz} hertz. "
            "İsterseniz günlük yaşam önerilerini, nefes önerisini, "
            "frekans gerekçesini veya tüm değerlendirmeyi ayrı ayrı "
            "dinleyebilirsiniz."
        )


# ---------------------------------------------------------
# EKG ÖLÇÜMÜNDEN ELDE EDİLEN FİZYOLOJİK DURUM KATEGORİLERİ
# ---------------------------------------------------------

_STATES = {
    "high_arousal": {
        "label": "Yüksek fizyolojik uyarılma",
        "summary": (
            "Kalp hızı yüksek ve RMSSD düşük görünüyor. "
            "Bu örüntü artmış fizyolojik uyarılmayla uyumlu olabilir. "
            "Fiziksel efor, hareket veya ölçüm koşulları da benzer "
            "bir sonuç oluşturabilir; tek başına öfke ya da stres "
            "anlamına gelmez."
        ),
        "hz": 174,
        "hz_reason": (
            "Düşük perdeli bir ses uyaranı, araştırma kapsamında "
            "denenebilecek deneysel bir seçenektir."
        ),
        "tips": [
            "Ortamı sessizleştirip birkaç dakika ara verin.",
            "Bir bardak su için ve rahat bir oturma pozisyonu alın.",
            "Kendinizi zorlamadan kısa bir dinlenme arası verin.",
            "Ölçüm öncesinde fiziksel aktivite yapıp yapmadığınızı not edin.",
        ],
        "breathing": (
            "İsterseniz rahat ettiğiniz tempoda yavaş nefes alıp verebilirsiniz. "
            "Nefesinizi zorlamayın."
        ),
    },

    "stress": {
        "label": "Artmış fizyolojik uyarılma eğilimi",
        "summary": (
            "Kalp hızı yükselmiş ve RMSSD düşük görünüyor. "
            "Bu durum artmış fizyolojik uyarılmayla uyumlu olabilir. "
            "Bunun psikolojik stres olduğunu tek başına göstermez."
        ),
        "hz": 396,
        "hz_reason": (
            "Bu frekans, araştırmada alternatif deneysel ses uyaranı "
            "olarak test edilebilir."
        ),
        "tips": [
            "Ekrandan uzaklaşıp kısa bir mola verin.",
            "Omuz ve boyun bölgenizi rahatça gevşetin.",
            "Bir bardak su için.",
            "Ölçüm koşullarını ve fiziksel aktivite durumunu not edin.",
        ],
        "breathing": (
            "Dilerseniz dört saniye nefes alıp altı saniye nefes vererek "
            "birkaç dakika rahat bir tempo deneyebilirsiniz."
        ),
    },

    "calm": {
        "label": "Dinlenik fizyolojik örüntü",
        "summary": (
            "Kalp hızı düşük-normal aralıkta ve RMSSD görece yüksek "
            "görünüyor. Bu örüntü dinlenik bir fizyolojik durumla "
            "uyumlu olabilir. Kişinin öznel olarak sakin hissettiğini "
            "tek başına kanıtlamaz."
        ),
        "hz": 432,
        "hz_reason": (
            "Sakin koşulda karşılaştırma amacıyla kullanılabilecek "
            "deneysel bir referans uyaranıdır."
        ),
        "tips": [
            "Dinlenme düzeninizi koruyun.",
            "Düzenli su ve kısa esneme molaları verin.",
            "Günlük hareket ve uyku düzeninizi takip edin.",
        ],
        "breathing": (
            "Nefesinizi değiştirmeden doğal ritminizi takip edebilirsiniz."
        ),
    },

    "balanced": {
        "label": "Orta düzey fizyolojik uyarılma",
        "summary": (
            "Kalp hızı ve mevcut değişkenlik değerleri orta aralıkta "
            "görünüyor. Bu örüntü dengeli bir fizyolojik durumla "
            "uyumlu olabilir; kişinin dikkat düzeyini veya duygusunu "
            "doğrudan belirlemez."
        ),
        "hz": 741,
        "hz_reason": (
            "Odak koşulunda karşılaştırma amacıyla denenebilecek "
            "deneysel bir ses uyaranıdır."
        ),
        "tips": [
            "Çalışma sırasında bildirimleri azaltın.",
            "Düzenli aralıklarla kısa molalar verin.",
            "Su içmeyi ve uygun oturma pozisyonunu korumayı unutmayın.",
            "Uzun süre ekrana bakıyorsanız ara sıra uzağa odaklanın.",
        ],
        "breathing": (
            "İsterseniz çalışma öncesinde kısa bir dinlenme arası verin."
        ),
    },

    "excited": {
        "label": "Yüksek kalp hızı ve korunmuş değişkenlik",
        "summary": (
            "Kalp hızı yüksek, RMSSD ise görece korunmuş görünüyor. "
            "Bu örüntü olumlu heyecanla veya fiziksel aktiviteyle "
            "uyumlu olabilir. EKG verisi bu iki durumu birbirinden "
            "kesin olarak ayıramaz."
        ),
        "hz": 639,
        "hz_reason": (
            "Orta perdeli bir ses uyaranı, araştırma kapsamında "
            "karşılaştırmalı olarak test edilebilir."
        ),
        "tips": [
            "Fiziksel aktivite yaptıysanız dinlenme süresini not edin.",
            "Su içip birkaç dakika rahatlayın.",
            "Ölçüm sırasında hareket etmemeye çalışın.",
        ],
        "breathing": (
            "Rahat ettiğiniz doğal nefes ritmini koruyun."
        ),
    },

    "low_energy": {
        "label": "Düşük kalp hızı ve düşük değişkenlik örüntüsü",
        "summary": (
            "Kalp hızı düşük ve RMSSD de düşük görünüyor. "
            "Bu durum bazı koşullarda yorgunlukla birlikte görülebilir; "
            "ancak tek başına yorgunluk veya düşük enerji tanısı değildir. "
            "Kondisyonlu kişilerde düşük kalp hızı normal olabilir."
        ),
        "hz": 528,
        "hz_reason": (
            "Bu frekans, araştırmada alternatif bir ses uyaranı "
            "olarak test edilebilir."
        ),
        "tips": [
            "Uyku ve dinlenme düzeninizi gözden geçirin.",
            "Bir bardak su için.",
            "Kendinizi iyi hissediyorsanız hafif hareket edebilirsiniz.",
            "Sürekli veya rahatsız edici belirtilerde sağlık uzmanına danışın.",
        ],
        "breathing": (
            "Rahat bir pozisyonda doğal nefes ritminizi takip edin."
        ),
    },
}


# ---------------------------------------------------------
# SESLENDİRME METİNLERİ
# ---------------------------------------------------------

def _safe_float(value) -> Optional[float]:
    """Değeri güvenli biçimde sonlu bir float sayısına dönüştürür."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(result):
        return None

    return result


def _valid_hrv(metrics: dict) -> bool:
    """HRV değerlerinin kullanılabilir olduğunu kontrol eder."""
    return bool(
        metrics
        and metrics.get("hrv_valid")
        and _safe_float(metrics.get("rmssd_ms")) is not None
    )


def metric_speech(metrics: dict, which: str) -> str:
    """BPM, SDNN veya RMSSD değerini güvenli biçimde seslendirme metnine çevirir."""
    if not metrics or not metrics.get("is_valid"):
        quality = metrics.get("quality") if metrics else "veri yok"
        return f"Geçerli bir ölçüm yok. Sinyal durumu: {quality}."

    if which not in ("bpm", "sdnn", "rmssd"):
        return "İstenen ölçüm türü tanınmadı."

    bpm = _safe_float(metrics.get("bpm"))

    if which == "bpm":
        if bpm is None:
            return "Kalp atış hızı değeri hesaplanamadı."

        return (
            f"Kalp atış hızınız, yani B P M değeriniz "
            f"dakikada {bpm:.0f} atım. "
            "İsterseniz S D N N ve R M S S D değerlerini "
            "de ayrı ayrı söyleyebilirim."
        )

    if not _valid_hrv(metrics):
        return (
            f"{which.upper()} için kayıt süresi veya veri kalitesi "
            "yetersiz; bu değer raporlanmadı."
        )

    if which == "sdnn":
        value = _safe_float(metrics.get("sdnn_ms"))

        if value is None:
            return "S D N N değeri hesaplanamadı."

        return f"S D N N değeriniz {value:.0f} milisaniye."

    value = _safe_float(metrics.get("rmssd_ms"))

    if value is None:
        return "R M S S D değeri hesaplanamadı."

    return f"R M S S D değeriniz {value:.0f} milisaniye."


# ---------------------------------------------------------
# EKG ÖLÇÜMÜNE GÖRE ÖNERİ ÜRETİMİ
# ---------------------------------------------------------

def recommend(metrics: dict) -> Optional[Recommendation]:
    """
    Geçerli EKG ölçümünden fizyolojik uyarılma değerlendirmesi üretir.

    Öznel duygu sınıflandırması yapmaz.
    Geçersiz veya yetersiz ölçümde None döndürür.
    """
    if not metrics or not metrics.get("is_valid"):
        return None

    bpm = _safe_float(metrics.get("bpm"))

    if bpm is None or bpm <= 0:
        return None

    rmssd = None

    if _valid_hrv(metrics):
        rmssd = _safe_float(metrics.get("rmssd_ms"))

    # HRV mevcutsa BPM + RMSSD birlikte değerlendirilir.
    if rmssd is not None:
        if bpm >= 100 and rmssd < 25:
            key = "high_arousal"

        elif bpm >= 85 and rmssd < 25:
            key = "stress"

        elif bpm >= 90 and rmssd >= 40:
            key = "excited"

        elif bpm < 62 and rmssd < 25:
            key = "low_energy"

        elif bpm < 80 and rmssd >= 35:
            key = "calm"

        else:
            key = "balanced"

        basis = f"BPM {bpm:.0f} · RMSSD {rmssd:.0f} ms"
        confidence = "orta"

    # HRV geçerli değilse yalnızca BPM kullanılır.
    # Bu durumda güven düzeyi düşük olarak belirtilir.
    else:
        if bpm >= 105:
            key = "high_arousal"

        elif bpm >= 90:
            key = "stress"

        elif bpm < 60:
            key = "low_energy"

        elif bpm < 75:
            key = "calm"

        else:
            key = "balanced"

        basis = f"BPM {bpm:.0f} · HRV için kayıt yetersiz"
        confidence = "düşük"

    state = _STATES[key]

    return Recommendation(
        key=key,
        label=state["label"],
        summary=state["summary"],
        hz=int(state["hz"]),
        hz_reason=state["hz_reason"],
        tips=list(state["tips"]),
        breathing=state["breathing"],
        confidence=confidence,
        basis=basis,
    )
