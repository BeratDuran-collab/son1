"""Proje ekibi, görev tanımları ve alıntı (site altbilgisi ile Zeta sunumu tek kaynaktan beslenir)."""
from __future__ import annotations

TEAM = [
    {"name": "Berat Duran", "role": "Yazılım ve Web Geliştirme", "keys": ("berat", "duran"),
     "detail": "Web sitesinin arayüzünü ve uygulama yazılımlarını geliştirdi; veri bağlantısı ve Zeta entegrasyonunda çalıştı."},
    {"name": "Çağdaş Özkan", "role": "Elektronik ve Donanım", "keys": ("cagdas", "ozkan"),
     "detail": "ESP32, EKG sensörü ve OLED ekranın devre bağlantılarını, lehimleme ve donanım montajını yaptı; "
               "ölçüm cihazının çalışır hâle gelmesini sağladı."},
    {"name": "Ecrin Hatice Şahin", "role": "Veri ve Bilimsel Literatür Araştırması", "keys": ("ecrin", "hatice", "sahin"),
     "detail": "Konuyla ilgili veri ve literatür araştırmasını yürüttü, makaleleri özetleyerek projenin bilimsel dayanağını hazırladı, anket sürecini yönetti."},
]
ADVISOR = {"name": "Adem Er", "role": "Danışman Öğretmen", "keys": ("adem", "danisman")}
QUOTE = "Ey yükselen yeni nesil! İstikbal sizsiniz. Cumhuriyeti biz kurduk; onu yükseltecek ve yaşatacak sizsiniz."
QUOTE_AUTHOR = "Mustafa Kemal Atatürk"


def team_speech() -> str:
    parts = [f"{m['name']}: {m['role']}. {m['detail']}" for m in TEAM]
    return ("Projeyi üç öğrenci hazırladı. " + " ".join(parts) +
            f" Projenin danışman öğretmeni {ADVISOR['name']}.")


def person_speech(folded_text: str) -> str | None:
    """Metinde adı geçen kişinin görevini döndürür (yoksa None)."""
    for m in TEAM:
        if any(k in folded_text.split() for k in m["keys"]):
            return f"{m['name']}, projede {m['role']} görevini üstlendi. {m['detail']}"
    if any(k in folded_text.split() for k in ADVISOR["keys"]):
        return f"{ADVISOR['name']}, projemizin danışman öğretmenidir."
    return None
