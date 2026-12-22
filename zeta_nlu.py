"""Zeta komut anlama motoru (Streamlit'ten bağımsız, test edilebilir).

Amaç: kullanıcı "aç", "başlat", "aktifleştir", "etkinleştir", "çalıştır" gibi farklı fiillerle
aynı şeyi kastettiğinde Zeta'nın niyeti (intent) doğru çıkarması.

Yöntem: Türkçe normalizasyon -> kök/önek tabanlı bulanık (typo toleranslı) eşleştirme ->
NESNE (neyi?) + EYLEM (ne yapılacak?) çözümlemesi. Tek tek cümle kalıpları yerine
fiil ailesi x nesne ailesi mantığı kullanıldığı için yeni söyleyişler de çalışır.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

_FOLD = str.maketrans({"ı": "i", "İ": "i", "I": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                       "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})


def fold(text: str) -> str:
    """1:1 karakter eşlemesi (uzunluk korunur): küçük harf + Türkçe karakterleri ASCII'ye indir."""
    return text.translate(_FOLD).lower()


def normalize(text: str) -> str:
    t = fold(text)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return " ".join(t.split())


PAGES = {
    "Analiz": ("analiz sayfasi", "canli ekg", "ana sayfa", "ana ekran", "canli"),
    "Akıllı EKG Geçmişi": ("gecmis", "rapor", "kayitlar", "kayit listesi", "ekg arsivi"),
    "Ölçüm Karşılaştırma": ("olcum karsilastirma", "olcumleri karsilastir", "iki olcum", "karsilastirma laboratuvari"),
    "Duygu–EKG İlişki Haritası": ("duygu ekg", "duygu haritasi", "iliski haritasi", "duygu iliskisi"),
    "Frekans Laboratuvarı": ("frekans laboratuvari", "frekans lab", "ton laboratuvari", "deneysel frekans"),
    "Dosyadan EKG Analizi": ("dosya", "dosyadan analiz", "dosyadan ekg", "dosya analiz", "yukle"),
    "Donanım & Ön İşleme": ("donanim", "on isleme", "esp32", "devre", "sensor sayfasi"),
    "Frekans Rehberi": ("frekans rehber", "frekanslar sayfasi", "rehber"),
    "Proje & Bilimsel Notlar": ("bilimsel not", "proje sayfasi", "proje notlari", "notlar", "kaynakca"),
    "Görsel Uyaran Deneyi": ("gorsel uyaran", "deney akisi", "katilimci deneyi", "deney sayfasi", "30 denek"),
    "Zeta Sohbet": ("zeta sohbet", "asistan sohbet", "yapay zeka sohbet"),
}

STIMULI = {
    "Dinlenme (Baseline)": ("baseline", "dinlenme", "beyzlayn", "bazal"),
    "Aşama — Sakin Doğa": ("sakin doga", "doga"),
    "Aşama — Odak / Görev": ("odak", "gorev"),
    "Aşama — Yüksek Tempo": ("yuksek tempo", "tempo", "hizli"),
}

# fiil aileleri (kök/önek)
ON_STEMS = ("ac", "baslat", "basla", "calistir", "calis", "aktif", "etkin", "devreye", "yak", "ver", "uret",
            "gonder", "oynat", "acik", "ac")
OFF_STEMS = ("kapat", "kapa", "durdur", "dur", "kes", "sonlandir", "bitir", "devre disi", "pasif", "iptal",
             "sondur", "birak", "sustur", "cikar", "gizle")
INFO_STEMS = ("anlat", "acikla", "tanit", "bilgi", "nedir", "nasil", "hakkinda", "kimsin", "amaci", "ozetle",
              "sun", "ogret", "neden", "ne ise yarar", "ne demek", "tanitir", "anlatir")


@dataclass
class Intent:
    name: str
    params: dict = field(default_factory=dict)
    confidence: float = 1.0
    heard: str = ""


def _tok_match(tok: str, stem: str) -> bool:
    if tok == stem:
        return True
    if len(stem) >= 4 and tok.startswith(stem):
        return True
    if stem == "ac":                       # "ac" kısa kök: yalnızca "ac", "acin", "acsana", "acar", "acalim"...
        return bool(re.fullmatch(r"ac(in|sana|ar|abilir|alim|ayim|iver|sin|mak|ik)?", tok))
    if len(stem) >= 5 and len(tok) >= 5:
        return SequenceMatcher(None, tok, stem).ratio() >= 0.84   # yazım/duyum hataları
    return False


def has_any(text: str, stems) -> bool:
    toks = text.split()
    for s in stems:
        if " " in s:
            if s in text:
                return True
            continue
        if any(_tok_match(t, s) for t in toks):
            return True
    return False


def _phrase(text: str, phrases) -> bool:
    return any(p in text for p in phrases)


def _num(text: str):
    m = re.search(r"\b(\d+(?:[.,]\d+)?)\b", text)
    if m:
        return float(m.group(1).replace(",", "."))
    words = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}
    for w, v in words.items():
        if re.search(rf"\b{w}\b", text):
            return float(v)
    return None


def _title(s: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in s.split())


def _extract_name(original: str):
    """'grubun adını Ali yap', 'Ali olarak adlandır', 'ismi Ayşe Yılmaz olsun' -> 'Ali'."""
    low = original.translate(_FOLD).lower()
    low = re.sub(r"[^a-z0-9\s]", " ", low)           # uzunluk korunur (1:1)
    pats = [
        r"(?:grup|kisi|hasta|gonullu|katilimci|olcum|isim|ad)\w*\s+(?:ad|isim)\w*\s+(.+?)\s+(?:yap|olarak|olsun|diye|ver|koy|degistir|olarak)\b",
        r"(?:ad|isim)\w*\s+(.+?)\s+(?:yap|olsun|olarak|diye|koy|degistir|ver)\b",
        r"(.+?)\s+(?:olarak\s+adlandir|adini\s+ver|ismini\s+ver|diye\s+adlandir|olarak\s+kaydet)\b",
        r"(?:grubu|kisiyi|hastayi|olcumu)\s+(.+?)\s+(?:yap|olsun|olarak|diye|koy)\b",
    ]
    for p in pats:
        m = re.search(p, low)
        if m:
            raw = original[m.start(1):m.end(1)].strip(" .,!?'\"")
            raw = re.sub(r"\b(?:isimli|adli|adinda|grubu|grup)\b", "", raw, flags=re.I).strip()
            if 0 < len(raw) <= 40 and not has_any(normalize(raw), ("test", "sinyal", "mod")):
                return _title(raw)
    return None


def _strip_wake(text: str) -> str:
    t = text
    for w in ("zeta", "zeda", "seta", "zita", "zetta", "zeita", "sita", "ceta", "zete"):
        t = re.sub(rf"\b{w}\b", " ", t)
    t = re.sub(r"\b(lutfen|hadi|bir|bi|sunu|surada|acaba|tamam|peki|rica|ederim|misin|musun|mısın|misiniz|musunuz)\b", " ", t)
    return " ".join(t.split())


def parse(original: str, awaiting_confirm: bool = False) -> Intent:
    """Konuşmayı Intent'e çevirir. Bilinmeyen komut için Intent('unknown') döner."""
    heard = original.strip()
    t = _strip_wake(normalize(original))
    if not t:
        return Intent("unknown", heard=heard, confidence=0.0)

    # --- onay / ret (bekleyen tehlikeli işlem varsa) ---
    if awaiting_confirm:
        if has_any(t, ("evet", "onayla", "onayliyorum", "tamam", "eminim", "kabul", "devam", "olur")):
            return Intent("confirm_yes", heard=heard)
        if has_any(t, ("hayir", "vazgec", "iptal", "yok", "bosver", "istemiyorum")):
            return Intent("confirm_no", heard=heard)

    # ---------- özel tetikleyici: Tony Stark replik sesi (Zeta konuşmaz, kayıt çalar) ----------
    if has_any(t, ("tony", "toni", "tonsel", "stark", "stak", "tonystark")) and has_any(t, ("magara", "yapabil", "hurda", "kutu")):
        return Intent("play_anthem", heard=heard)

    # ---------- proje ekibi / görevlendirme ----------
    team_words = (has_any(t, ("katilimci", "yapanlar", "yapanlari", "yapan", "ekip", "ekibi", "takim", "danisman", "hazirlayan",
                              "gelistirici", "gelistiren", "sahipleri", "ogretmen"))
                  or _phrase(t, ("kim yapti", "kimler yapti", "gorevlendirme", "gorev dagilimi", "kimin gorevi", "kim gelistirdi", "kimler var"))
                  or has_any(t, ("berat", "cagdas", "ecrin", "adem", "hatice", "ozkan")))
    if team_words and not has_any(t, ("kendin", "kimsin")):
        return Intent("explain_team", {"text": t}, heard=heard)

    # ---------- ölçüm değerleri (ayrı ayrı) ve öneri bölümleri (ayrı ayrı) ----------
    playing = has_any(t, ("cal", "dinlet", "oynat", "dinle", "calsana"))
    general_q = _phrase(t, ("hangi frekans hangi", "frekans hangi duygu", "etki ed", "hakkinda", "ne ise yarar", "nedir"))
    m_sdnn = has_any(t, ("sdnn", "sdn", "esdinen", "sidinen")) or _phrase(t, ("sd nn", "sd n n", "s d n n"))
    m_rmssd = has_any(t, ("rmssd", "rms", "rmsd", "rmsdi")) or _phrase(t, ("rm ss", "r m s s d", "armesed"))
    m_bpm = has_any(t, ("bpm", "nabiz", "nabzim")) or _phrase(t, ("kalp hiz", "kalp atis", "b p m"))
    if (m_sdnn or m_rmssd or m_bpm) and not general_q and not playing:
        if m_sdnn and not m_rmssd:
            return Intent("metric", {"which": "sdnn"}, heard=heard)
        if m_rmssd:
            return Intent("metric", {"which": "rmssd"}, heard=heard)
        return Intent("metric", {"which": "bpm"}, heard=heard)
    reco_ctx = has_any(t, ("oner", "oneri", "tavsiye", "degerlendirme", "sonuc", "sonucum", "durumum", "halim", "hissediyorum", "gerekce", "nefes"))
    part = None
    if _phrase(t, ("gunluk yasam", "gunluk oneri", "gunluk tavsiye", "yasam onerisi", "yasam tavsiye", "gundelik")):
        part = "daily"
    elif has_any(t, ("nefes",)):
        part = "breath"
    elif has_any(t, ("gerekce", "gerekcesi")) or _phrase(t, ("neden bu frekans", "neden o frekans", "frekansi neden", "frekans neden")):
        part = "reason"
    elif _phrase(t, ("duygu durumum", "ruh halim", "ruh hali", "ne hissediyorum", "nasil hissediyorum", "durumum nasil", "durum etiketi", "duygum")):
        part = "mood"
    elif has_any(t, ("frekans", "hertz", "hz")) and has_any(t, ("oner", "onerisi", "onerir", "hangisi", "hangi")) and not general_q and not playing:
        part = "freq"
    elif has_any(t, ("tumunu", "hepsini", "tamamini", "butun", "komple")) and (reco_ctx or len(t.split()) <= 3):
        part = "all"
    if part and not playing:
        return Intent("recommend", {"part": part}, heard=heard)

    # ---------- bilgi / sunum (jüri) ----------
    self_ref = has_any(t, ("kendin", "kimsin", "zeta nedir", "sen kimsin", "kendini")) or "sen kimsin" in t
    site_ref = has_any(t, ("site", "proje", "sistem", "uygulama", "platform", "spektral", "nabiz"))
    info = has_any(t, INFO_STEMS) or t.endswith("mi") or t.endswith("mu")
    freq_ref = has_any(t, ("frekans", "hertz", "hz", "solfej", "solfeggio", "ses dalga", "ses uyaran"))
    pipeline_ref = (_phrase(t, ("veri tabani", "veritabani", "firebase", "aktarilan", "veri akisi", "veri hatti",
                                "veri nasil", "donanim", "esp32", "sensor", "oled", "nasil calisiyor", "calisma mantigi"))
                    or has_any(t, ("aktar", "veritabani")))
    purpose_ref = _phrase(t, ("amaci", "amac", "ne ise yarar", "ne icin", "neden yapildi", "hedef", "hipotez"))
    run_ref = _phrase(t, ("nasil yurut", "nasil isli", "nasil calis", "nasil isler", "yurutuluyor", "isleyis"))

    personal = has_any(t, ("bana", "benim", "benimki", "durumum", "ruh halim", "nasilim", "simdi", "su an", "suan", "mevcut durumum"))
    wants_reco = has_any(t, ("oner", "oneri", "tavsiye", "ne yapmaliyim", "ne yapayim", "ne icsem", "ne yapsam")) or \
        _phrase(t, ("nasil hissediyorum", "duygu durumum", "ruh halim", "ne durumdayim", "durumum nasil", "nasilim", "sonucum", "sonuc"))

    if wants_reco and (personal or not freq_ref or "oner" in t) and not _phrase(t, ("hangi frekans hangi", "frekans hangi duygu")):
        if has_any(t, ("cal", "dinlet", "oynat", "dinle")) and freq_ref:
            return Intent("play_tone", heard=heard)
        return Intent("recommend", {"part": "brief"}, heard=heard)
    if freq_ref and has_any(t, ("cal", "dinlet", "oynat", "dinle", "yayinla", "calsana")) and not info:
        hz = _num(t)
        return Intent("play_tone", {"hz": hz} if hz and 20 <= hz <= 2000 else {}, heard=heard)
    if freq_ref and (info or _phrase(t, ("duygu", "etki", "hangi", "ne yapar", "ne ise"))):
        hz = _num(t)
        return Intent("explain_frequencies", {"hz": int(hz)} if hz and 100 <= hz <= 1000 else {}, heard=heard)

    explicit_present = _phrase(t, ("juri", "sunum", "tanitim")) and (self_ref or site_ref)
    if info or explicit_present or self_ref:
        if (self_ref and site_ref) or explicit_present or _phrase(t, ("kendini ve siteyi", "siteyi ve kendini")):
            return Intent("explain_both", heard=heard)
        if self_ref and not site_ref:
            return Intent("explain_self", heard=heard)
        if pipeline_ref and not _phrase(t, ("sitenin amaci",)):
            return Intent("explain_pipeline", heard=heard)
        if run_ref:
            return Intent("explain_run", heard=heard)
        if purpose_ref and site_ref:
            return Intent("explain_purpose", heard=heard)
        if site_ref:
            return Intent("explain_site", heard=heard)

    # ---------- yardım / tekrar / selam ----------
    if _phrase(t, ("ne yapabilirsin", "neler yapabilirsin", "yapabildiklerin", "komutlar", "yardim", "neler yapar", "ne yaparsin")):
        return Intent("help", heard=heard)
    if _phrase(t, ("tekrar et", "ne dedin", "tekrarla", "bir daha soyle", "tekrar soyle")):
        return Intent("repeat", heard=heard)
    if _phrase(t, ("sus", "sessiz ol", "konusmayi kes", "yeter")) and len(t.split()) <= 3:
        return Intent("stop_speaking", heard=heard)
    if t in ("merhaba", "selam", "naber", "gunaydin", "iyi aksamlar", "merhaba zeta", "selam zeta"):
        return Intent("greet", heard=heard)

    # ---------- nesneler ----------
    test_obj = has_any(t, ("test", "demo", "simulasyon", "sentetik", "deneme")) or _phrase(t, ("ornek sinyal", "sahte sinyal", "yapay sinyal"))
    sync_obj = (_phrase(t, ("otomatik", "oto ", "canli akis", "canli veri", "surekli yenile", "otomatik yenile", "akisi yenile", "senkron"))
                or (has_any(t, ("canli",)) and has_any(t, ("akis", "yenile", "veri"))))
    smooth_obj = has_any(t, ("yumusat", "filtre", "puruzsuz"))
    fetch_obj = (_phrase(t, ("veriyi cek", "veri cek", "verileri cek", "veriyi getir", "veri getir", "veri al", "veriyi al",
                             "sensorden", "esp32 den", "esp den", "veri guncelle", "verileri guncelle", "simdi cek", "yenile"))
                 and not sync_obj)
    finish_obj = (has_any(t, ("sonraki", "ilerle", "kaydet", "tamamla", "bitir", "sonlandir"))
                  and has_any(t, ("olcum", "kayit", "kayd", "veri", "grup", "kisi", "sonraki", "kaydet", "deney", "denek", "hasta", "gonullu")))
    reset_obj = has_any(t, ("sil", "sifirla", "temizle", "yok et", "kaldir", "bosalt")) and \
        has_any(t, ("kayit", "kayd", "rapor", "gecmis", "tum", "hepsi", "veriler"))
    logout_obj = _phrase(t, ("oturumu kapat", "cikis yap", "cikis", "oturumdan cik", "hesaptan cik", "log out", "logout"))
    analyze_obj = has_any(t, ("analiz", "degerlendir", "incele", "hesapla")) and not has_any(t, ("dosya",))
    nav_page, best_len = None, 0
    for page, keys in PAGES.items():              # en uzun (en özgül) eşleşme kazanır
        for k in keys:
            if k in t and len(k) > best_len:
                nav_page, best_len = page, len(k)
    nav_verb = has_any(t, ("git", "gec", "ac", "goster", "dön", "don", "ilerle", "ulas", "getir", "acsana", "sayfa", "bolum"))

    # ---------- değer atamaları ----------
    m = re.search(r"\b(?:ornekleme|frekans|fs)\b.*?\b(\d{2,4})\b", t)
    if m and _phrase(t, ("ornekleme", "fs ")) and 20 <= float(m.group(1)) <= 2000:
        return Intent("set_fs", {"value": float(m.group(1))}, heard=heard)
    if _phrase(t, ("yenileme arali", "aralik", "periyot", "saniyede bir", "saniye arali")) and _num(t):
        return Intent("set_poll", {"value": int(max(1, min(10, _num(t))))}, heard=heard)
    for sname, keys in STIMULI.items():
        if any(k in t for k in keys) and has_any(t, ("asama", "uyaran", "secimi", "sec", "yap", "gec", "deney", "ayarla", "degistir")) and not test_obj:
            return Intent("set_stimulus", {"value": sname}, heard=heard)
    m = re.search(r"(?:veri yolu|esp32 yolu|veri grubu|firebase grubu|baglanti grubu|grup kimligi)\w*\s+([a-z]+\s?\d+|[a-z0-9_\-]{2,30})", t)
    if m:
        return Intent("set_path", {"value": m.group(1).replace(" ", "")}, heard=heard)
    if _phrase(t, ("adini", "ismini", "adi ", "isim", "adlandir", "olarak kaydet")) or has_any(t, ("grubu", "kisiyi", "hastayi")):
        name = _extract_name(original)
        if name and not finish_obj:
            return Intent("set_name", {"value": name}, heard=heard)

    on = has_any(t, ON_STEMS)
    off = has_any(t, OFF_STEMS)
    # kapat/durdur bitir ile birlikte ise ve bir nesne tanımlıysa KAPAT; "ac" ve "kapat" birlikte ise kapat baskın
    if on and off:
        on = False if re.search(r"\b(kapat|kapa|durdur|dur|kes)", t) else on
    toggle_word = _phrase(t, ("ac kapat", "ac/kapat", "degistir", "ters cevir"))

    # ---------- test sinyali ----------
    if test_obj:
        if off and not on:
            return Intent("test_off", heard=heard)
        if on or toggle_word:
            return Intent("test_on", heard=heard)
        if has_any(t, ("mod", "sinyal")):
            return Intent("test_toggle", heard=heard, confidence=0.6)
    # ---------- canlı akış / yumuşatma ----------
    if sync_obj:
        if off and not on:
            return Intent("sync_off", heard=heard)
        if on or not off:
            return Intent("sync_on", heard=heard)
    if smooth_obj:
        if off and not on:
            return Intent("smooth_off", heard=heard)
        return Intent("smooth_on", heard=heard)
    if logout_obj:
        return Intent("logout", heard=heard)
    if reset_obj:
        return Intent("reset_records", heard=heard)
    if fetch_obj and not nav_page:
        return Intent("fetch_now", heard=heard)
    if finish_obj:
        return Intent("finish", heard=heard)
    if analyze_obj and not nav_page:
        return Intent("analyze", heard=heard)
    if nav_page and (nav_verb or len(t.split()) <= 3):
        return Intent("navigate", {"page": nav_page}, heard=heard)
    if has_any(t, ("indir",)) and has_any(t, ("csv", "rapor", "tablo")):
        return Intent("download_hint", heard=heard)
    if analyze_obj:
        return Intent("analyze", heard=heard)
    if nav_page:
        return Intent("navigate", {"page": nav_page}, heard=heard, confidence=0.6)
    return Intent("unknown", heard=heard, confidence=0.0)


def best_of(alternatives: list[str], awaiting_confirm: bool = False) -> Intent:
    """Konuşma tanıma birden fazla alternatif sunarsa, bilinen bir niyete çıkan ilkini seç."""
    first = None
    for alt in alternatives:
        it = parse(alt, awaiting_confirm)
        first = first or it
        if it.name != "unknown":
            return it
    return first or Intent("unknown")
