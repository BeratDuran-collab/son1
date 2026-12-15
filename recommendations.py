"""EKG ölçümüne göre fizyolojik uyarılma durumu, frekans ve günlük yaşam önerisi.

ÖNEMLİ: EKG tek başına öznel duyguyu belirleyemez. Buradaki etiketler BPM ve (varsa) RMSSD'ye dayalı
fizyolojik uyarılma eğilimidir. Frekans eşleşmeleri projenin deneysel hipotezidir, kanıtlanmış tedavi değildir.
"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Recommendation:
    key: str
    label: str            # kısa durum etiketi
    summary: str          # kullanıcıya açıklama
    hz: int
    hz_reason: str
    tips: list = field(default_factory=list)
    breathing: str = ""
    confidence: str = "orta"   # düşük / orta
    basis: str = ""

    def speech(self) -> str:
        tips = ". ".join(self.tips[:3])
        return (f"Ölçümünüze göre durumunuz: {self.label}. {self.summary} "
                f"Deneysel frekans önerim {self.hz} hertz; {self.hz_reason} "
                f"Günlük yaşam için önerim: {tips}. {self.breathing} "
                f"Bu bir tıbbi tanı değil, araştırma prototipinin çıktısıdır.")


    def speech_part(self, part: str) -> str:
        """Tek bir bölümü söyler (tümünü değil). part: mood | freq | reason | daily | breath | all | brief"""
        daily = ". ".join(self.tips)
        if part == "mood":
            return f"Durumunuz: {self.label}. {self.summary} Bu bir tıbbi tanı değil, fizyolojik uyarılma eğilimidir."
        if part == "freq":
            return f"Deneysel frekans önerim {self.hz} hertz."
        if part == "reason":
            return f"{self.hz} hertz için gerekçem: {self.hz_reason}"
        if part == "daily":
            return f"Günlük yaşam önerilerim: {daily}."
        if part == "breath":
            return f"Nefes önerim: {self.breathing}"
        if part == "all":
            return self.speech()
        return (f"Durumunuz: {self.label}. Deneysel frekans önerim {self.hz} hertz. "
                "İsterseniz günlük yaşam önerilerini, nefes önerisini, frekans gerekçesini veya tümünü ayrı ayrı söyleyebilirim.")


_STATES = {
    "high_arousal": dict(
        label="Yüksek uyarılma (öfke / gerginlik eğilimi)",
        summary="Kalp hızınız yüksek ve vagal etkiyi yansıtan değişkenlik düşük görünüyor; bu örüntü öfke, gerginlik veya yoğun stresle uyumlu olabilir, fiziksel efor da aynı sonucu verebilir.",
        hz=174, hz_reason="düşük perdeli, yavaş bir uyaranı rahatlatıcı hipotez olarak deneyin.",
        tips=["Ortamı sessizleştirip birkaç dakika ara verin", "Ilık su ya da kafeinsiz bir bitki çayı için; kafeini şimdilik azaltın",
              "Kısa ve tempolu olmayan bir yürüyüşle gerginliği boşaltın", "Karar vermeyi ve tartışmayı sakinleşene kadar erteleyin"],
        breathing="Dakikada yaklaşık altı nefes: dört saniye al, altı saniye ver; beş dakika sürdürün."),
    "stress": dict(
        label="Gerginlik / stres eğilimi",
        summary="Kalp hızınız normalin üst sınırına yakın ve değişkenlik düşük; bu, artmış stres yüküyle uyumlu olabilir.",
        hz=396, hz_reason="gerginlik durumunda alternatif deneysel uyaran olarak test edilir.",
        tips=["Ekrandan uzaklaşıp pencere kenarında kısa bir mola verin", "Bir bardak su için ve omuz-boyun gevşetme hareketi yapın",
              "Yapılacaklar listenizi tek bir sonraki adıma indirin", "Akşam kafein ve ağır yemekten kaçının"],
        breathing="Dört saniye al, altı saniye ver; üç ila beş dakika."),
    "calm": dict(
        label="Sakin / dinlenik",
        summary="Kalp hızınız düşük-normal aralıkta ve değişkenlik yeterli görünüyor; bu, dinlenik ve dengeli bir otonom durumla uyumludur.",
        hz=432, hz_reason="sakin durumu sürdürmeye yönelik referans uyaran olarak kullanılır.",
        tips=["Bu dinginliği yaratıcı veya yavaş tempolu bir işte kullanın", "Düzenli su ve kısa esneme molaları verin",
              "Doğal ışıkta kısa bir yürüyüş yapın", "Uyku düzeninizi koruyun"],
        breathing="İsterseniz doğal nefesinizi izleyin; ek egzersiz gerekmiyor."),
    "balanced": dict(
        label="Dengeli / odaklanmaya uygun",
        summary="Kalp hızı ve değişkenlik orta aralıkta; bu, dengeli ve dikkate uygun bir uyarılma düzeyiyle uyumludur.",
        hz=741, hz_reason="odak aşamasında hafif uyarıcı, yüksek perdeli uyaran hipotezi olarak denenir; ses seviyesini düşük tutun.",
        tips=["Zor işi şimdi yapın, bildirimleri kapatın", "Yirmi beş dakika odak, beş dakika mola düzenini deneyin",
              "Hafif bir atıştırmalık ve su alın", "Ekrandan her yarım saatte bir uzağa bakın"],
        breathing="Odak öncesi iki dakikalık yavaş nefes yeterlidir."),
    "excited": dict(
        label="Heyecanlı / enerjik",
        summary="Kalp hızınız yüksek ancak değişkenlik korunuyor; bu, olumlu heyecan veya hafif fiziksel aktiviteyle uyumlu olabilir.",
        hz=639, hz_reason="orta perdeli, uyumlu bir uyaran olarak test edilir.",
        tips=["Enerjinizi hareketli ya da sosyal bir etkinliğe yönlendirin", "Su içip birkaç dakika dinlenerek kalp hızınızın inmesine izin verin",
              "Önemli bir karardan önce birkaç dakika bekleyin"],
        breathing="Üç dakikalık yavaş nefes, heyecanı dengelemeye yardım eder."),
    "low_energy": dict(
        label="Düşük enerji / yorgunluk eğilimi",
        summary="Kalp hızı düşük ve değişkenlik de düşük görünüyor; bu, yorgunluk veya düşük enerjiyle uyumlu olabilir (kondisyonlu kişilerde düşük nabız normal olabilir).",
        hz=528, hz_reason="enerjiyi ve ruh halini destekleme hipotezi olarak test edilir.",
        tips=["Bir bardak su içip on dakikalık tempolu yürüyüş yapın", "Işığa çıkın; mümkünse doğal ışıkta bulunun",
              "Hafif, dengeli bir atıştırmalık alın", "Bu durum sürekliyse uyku düzeninizi gözden geçirin ve gerekirse bir hekime danışın"],
        breathing="Birkaç derin nefes ve omuz silkme hareketi uyanıklığı artırabilir."),
}


METRIC_SPEECH = {
    "bpm": lambda m: f"Kalp atış hızınız, yani B P M değeriniz dakikada {m['bpm']:.0f} atım.",
    "sdnn": lambda m: (f"S D N N değeriniz {m['sdnn_ms']:.0f} milisaniye." if m.get("hrv_valid") and m.get("sdnn_ms") is not None
                       else "S D N N için kayıt süresi veya veri kalitesi yetersiz; değer raporlanmadı."),
    "rmssd": lambda m: (f"R M S S D değeriniz {m['rmssd_ms']:.0f} milisaniye." if m.get("hrv_valid") and m.get("rmssd_ms") is not None
                        else "R M S S D için kayıt süresi veya veri kalitesi yetersiz; değer raporlanmadı."),
}


def metric_speech(metrics: dict, which: str) -> str:
    if not metrics or not metrics.get("is_valid"):
        return f"Geçerli bir ölçüm yok: {metrics.get('quality') if metrics else 'veri yok'}."
    text = METRIC_SPEECH[which](metrics)
    if which == "bpm":
        text += " İsterseniz S D N N ve R M S S D değerlerini de ayrı ayrı söyleyebilirim."
    return text


def recommend(metrics: dict) -> Recommendation | None:
    """Geçerli ölçüm için öneri döndürür; geçersizse None."""
    if not metrics or not metrics.get("is_valid") or metrics.get("bpm") is None:
        return None
    bpm = float(metrics["bpm"])
    rmssd = metrics.get("rmssd_ms") if metrics.get("hrv_valid") else None
    if rmssd is not None:
        rmssd = float(rmssd)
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
        basis, conf = f"BPM {bpm:.0f} · RMSSD {rmssd:.0f} ms", "orta"
    else:   # yalnızca BPM: daha düşük güven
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
        basis, conf = f"BPM {bpm:.0f} (HRV için kayıt yetersiz)", "düşük"
    s = _STATES[key]
    return Recommendation(key=key, label=s["label"], summary=s["summary"], hz=s["hz"], hz_reason=s["hz_reason"],
                          tips=list(s["tips"]), breathing=s["breathing"], confidence=conf, basis=basis)
