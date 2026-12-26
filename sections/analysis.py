
"""Analiz sayfası: ESP32/Firebase canlı EKG, Zeta değerlendirmesi ve ölçüm kaydı."""
from __future__ import annotations

import hashlib
import json
import time
import unicodedata
from datetime import datetime
from html import escape

import numpy as np
import plotly.graph_objects as go
import streamlit as st

import test_signal
import ui_state
import zeta_assistant as zeta

from config import BUFFER_SECONDS, PLOT_SECONDS, STALE_DATA_SECONDS
from database import fetch_group_packets, save_subject_record, save_subject_records
from ecg_processing import analyze_ecg_signal, moving_average, parse_samples
from recommendations import recommend
from emotion_classifier import classify_emotion
from zeta_context import build_analysis_context
from record_manager import complete_measurement, next_default_name
from physiological_change import detect_physiological_change
from music_personalization import render_personalization_panel


# ---------------------------------------------------------------------
# GENEL YARDIMCI FONKSİYONLAR
# ---------------------------------------------------------------------

def _to_float_array(value) -> np.ndarray:
    """Firebase verisini güvenli NumPy dizisine çevirir."""
    if value is None:
        return np.asarray([], dtype=float)

    if isinstance(value, dict):
        for field in ("samples", "values", "data", "ecg"):
            if field in value:
                value = value[field]
                break
        else:
            try:
                keys = sorted(value.keys(), key=lambda item: float(item))
                value = [value[key] for key in keys]
            except (TypeError, ValueError):
                return np.asarray([], dtype=float)

    if isinstance(value, str):
        text_value = value.strip()

        if not text_value:
            return np.asarray([], dtype=float)

        try:
            value = json.loads(text_value)
        except (json.JSONDecodeError, TypeError):
            separators = text_value.replace(";", ",").replace("\n", ",")
            value = [
                part.strip()
                for part in separators.split(",")
                if part.strip()
            ]

    try:
        arr = np.asarray(value, dtype=float).reshape(-1)
    except (TypeError, ValueError):
        return np.asarray([], dtype=float)

    if not arr.size:
        return np.asarray([], dtype=float)

    return arr[np.isfinite(arr)]


def _parse_packet_samples(payload) -> np.ndarray:
    """ECG parser ile veriyi okumayı dener; gerekirse doğrudan okur."""
    try:
        parsed = _to_float_array(parse_samples(payload))
        if parsed.size:
            return parsed
    except Exception:
        pass

    return _to_float_array(payload)


def _fallback_metrics(
    sample_count: int,
    fs: float,
    message: str
) -> dict:
    """Analiz yapılamadığında güvenli metrik yapısı döndürür."""
    duration = sample_count / fs if fs > 0 else 0.0

    return {
        "is_valid": False,
        "hrv_valid": False,
        "bpm": None,
        "sdnn_ms": None,
        "rmssd_ms": None,
        "duration_s": duration,
        "quality": message,
        "measurement_note": (
            "Canlı EKG grafiği örnek gelir gelmez gösterilir. "
            "BPM ve HRV değerleri için yeterli ve kaliteli veri "
            "toplanması gerekir."
        ),
    }


def _safe_analysis_samples(
    raw_samples: np.ndarray,
    fs: float,
    smooth: bool
) -> np.ndarray:
    """Analiz filtresi hata verirse ham sinyali kullanır."""
    if not raw_samples.size:
        return raw_samples

    try:
        processed = _to_float_array(
            moving_average(raw_samples, fs, smooth)
        )

        if processed.size:
            return processed

    except Exception:
        pass

    return raw_samples.copy()


def _safe_analyze(samples: np.ndarray, fs: float) -> dict:
    """Kısa sinyal veya analiz hatası canlı grafiği durdurmaz."""
    if not samples.size:
        return _fallback_metrics(
            0,
            fs,
            "Henüz EKG örneği alınmadı."
        )

    try:
        metrics = analyze_ecg_signal(samples, fs)

        if not isinstance(metrics, dict):
            raise TypeError(
                "EKG analiz fonksiyonu sözlük döndürmedi."
            )

        defaults = _fallback_metrics(
            len(samples),
            fs,
            "Analiz için yeterli ve kaliteli veri bekleniyor."
        )

        for key, value in defaults.items():
            metrics.setdefault(key, value)

        return metrics

    except Exception:
        return _fallback_metrics(
            len(samples),
            fs,
            "Canlı sinyal alınıyor; analiz için yeterli veri bekleniyor."
        )


def _plot_samples(
    raw_samples: np.ndarray,
    smooth: bool
) -> np.ndarray:
    """Grafik yumuşatması örnek sayısını azaltmadan uygulanır."""
    if not smooth or len(raw_samples) < 3:
        return raw_samples

    window = min(5, len(raw_samples))

    if window % 2 == 0:
        window -= 1

    if window < 3:
        return raw_samples

    kernel = np.ones(window, dtype=float) / window

    return np.convolve(
        raw_samples,
        kernel,
        mode="same"
    )


def _safe_number(value, digits: int = 1, suffix: str = "") -> str:
    """Hatalı metrik değerlerini güvenli biçimde gösterir."""
    try:
        number = float(value)

        if not np.isfinite(number):
            return "Raporlanmadı"

        return f"{number:.{digits}f}{suffix}"

    except (TypeError, ValueError):
        return "Raporlanmadı"


# ---------------------------------------------------------------------
# DUYGU BİLDİRİMİ
# ---------------------------------------------------------------------

def _normalize_emotion_text(value: str) -> str:
    """Türkçe metni anahtar kelime eşleştirmesi için normalize eder."""
    text_value = str(value or "").strip().casefold()

    replacements = {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
    }

    for old, new in replacements.items():
        text_value = text_value.replace(old, new)

    text_value = unicodedata.normalize("NFKD", text_value)
    text_value = "".join(
        char for char in text_value
        if not unicodedata.combining(char)
    )

    return " ".join(text_value.split())


def _self_report_frequency(emotion_text: str):
    """
    Frekans eşleştirmesini yalnızca kullanıcının duygu bildiriminden yapar.

    Bu eşleştirme deneysel niteliktedir.
    Frekansların duyguları tedavi ettiği iddiasını taşımaz.
    """
    text_value = _normalize_emotion_text(emotion_text)

    if not text_value:
        return {
            "status": "empty",
            "message": "Lütfen önce nasıl hissettiğinizi yazın."
        }

    categories = {
        "gergin / öfkeli": {
            "hz": 174,
            "keywords": (
                "gergin", "stres", "sinirli", "sinirlendim",
                "ofkeli", "ofke", "kizgin", "kizdim",
                "tahammulsuz", "gerildim"
            ),
        },
        "kaygılı / endişeli": {
            "hz": 396,
            "keywords": (
                "kayg", "endise", "endisel", "kork",
                "tedirgin", "huzursuz", "panik", "evham"
            ),
        },
        "odaklanmış": {
            "hz": 741,
            "keywords": (
                "odak", "konsantre", "dikkatimi topladim",
                "dikkatliyim", "calisiyorum", "calismaya"
            ),
        },
        "mutlu / enerjik": {
            "hz": 639,
            "keywords": (
                "mutlu", "neseli", "keyifli", "sevincli",
                "heyecanli", "enerjik", "coskulu", "harika"
            ),
        },
        "üzgün / yorgun": {
            "hz": 528,
            "keywords": (
                "uzgun", "mutsuz", "moralim bozuk", "yorgun",
                "bitkin", "isteksiz", "uzul", "keyifsiz"
            ),
        },
        "sakin / rahat": {
            "hz": 432,
            "keywords": (
                "sakin", "rahat", "huzurlu", "dingin",
                "normal", "notr", "iyi hissediyorum",
                "iyim", "rahatlamis"
            ),
        },
    }

    matches = []

    for label, data in categories.items():
        if any(
            keyword in text_value
            for keyword in data["keywords"]
        ):
            matches.append({
                "label": label,
                "hz": data["hz"]
            })

    if not matches:
        return {
            "status": "not_found",
            "message": (
                "Yazdığınız ifadeyle eşleşen bir kategori bulunamadı. "
                "Duygunuzu biraz daha açık ifade edin. "
                "Örneğin: gerginim, kaygılıyım, mutluyum veya sakinim."
            )
        }

    if len(matches) > 1:
        labels = ", ".join(item["label"] for item in matches)

        return {
            "status": "ambiguous",
            "message": (
                f"Birden fazla duygu kategorisi algılandı ({labels}). "
                "Lütfen şu anda baskın olan duygunuzu tek başına yazın."
            )
        }

    selected = matches[0]

    return {
        "status": "ok",
        "label": selected["label"],
        "hz": selected["hz"],
        "message": (
            "Değerlendirme kendi duygu bildiriminize dayanmaktadır. "
            "Frekans eşleştirmesi deneysel amaçlıdır."
        )
    }


# ---------------------------------------------------------------------
# DUYGUYA GÖRE ÖNERİLER
# ---------------------------------------------------------------------

def _emotion_recommendations(label: str) -> dict:
    """Duygu bildirimine göre genel iyi oluş önerileri döndürür."""

    recommendations = {
        "gergin / öfkeli": {
            "immediate": [
                "Bulunduğunuz ortamda kısa bir mola verin.",
                "Omuzlarınızı gevşeterek yavaş ve rahat nefes alın.",
                "Mümkünse sizi geren durumdan birkaç dakika uzaklaşın."
            ],
            "daily": [
                "Gün içinde kısa yürüyüşler için zaman ayırın.",
                "Dinlenme ve çalışma süreleri arasında denge kurun.",
                "Gerginliğe neden olan durumları not ederek değerlendirin.",
                "Uyku düzeninizi korumaya çalışın."
            ]
        },

        "kaygılı / endişeli": {
            "immediate": [
                "Dikkatinizi bulunduğunuz ana yönlendirin.",
                "Rahat bir pozisyonda oturup nefesinizi zorlamadan yavaşlatın.",
                "Yapmanız gerekenleri küçük ve yönetilebilir adımlara ayırın."
            ],
            "daily": [
                "Günlük planınızı gerçekçi ve küçük hedeflerle oluşturun.",
                "Düzenli yürüyüş veya hafif fiziksel aktivite yapın.",
                "Dinlenmeye ve uykuya yeterli zaman ayırın.",
                "Endişelerinizi güvendiğiniz biriyle paylaşmayı değerlendirin."
            ]
        },

        "odaklanmış": {
            "immediate": [
                "Mevcut çalışma düzeninizi sürdürün.",
                "Dikkatinizi dağıtan bildirimleri geçici olarak kapatın.",
                "Çalışmanızı belirli aralıklarla kısa molalarla destekleyin."
            ],
            "daily": [
                "Çalışma ve dinlenme zamanlarınızı planlayın.",
                "Günlük görevlerinizi öncelik sırasına koyun.",
                "Yeterli su tüketimine ve düzenli öğünlere dikkat edin.",
                "Uzun süre aynı pozisyonda kalmamaya çalışın."
            ]
        },

        "mutlu / enerjik": {
            "immediate": [
                "Bu olumlu hissi destekleyen etkinliğinize devam edin.",
                "Enerjinizi keyif aldığınız bir etkinliğe yönlendirin.",
                "İsterseniz bu anı ve size iyi gelen koşulları not edin."
            ],
            "daily": [
                "Sosyal ilişkilerinize ve sevdiğiniz etkinliklere zaman ayırın.",
                "Düzenli hareket etmeyi günlük rutininize ekleyin.",
                "Uyku ve dinlenme düzeninizi koruyun.",
                "Size iyi gelen alışkanlıkları sürdürün."
            ]
        },

        "üzgün / yorgun": {
            "immediate": [
                "Kendinize dinlenmek için izin verin.",
                "Kısa bir mola verip rahat bir ortamda oturun.",
                "İhtiyaç duyuyorsanız güvendiğiniz biriyle konuşun."
            ],
            "daily": [
                "Uyku ve dinlenme düzeninize dikkat edin.",
                "Günlük sorumluluklarınızı küçük adımlara bölün.",
                "Açık havada hafif bir yürüyüş yapmayı değerlendirin.",
                "Uzun süren veya günlük yaşamınızı etkileyen üzüntü için destek alın."
            ]
        },

        "sakin / rahat": {
            "immediate": [
                "Sizi rahat hissettiren ortamı koruyun.",
                "Rahat nefes alıp vermeyi sürdürün.",
                "İsterseniz bu sakinliği sağlayan koşulları not edin."
            ],
            "daily": [
                "Düzenli uyku saatleri oluşturmaya çalışın.",
                "Sevdiğiniz etkinliklere zaman ayırın.",
                "Gün içinde kısa dinlenme araları verin.",
                "Düzenli fiziksel aktiviteyi sürdürün."
            ]
        }
    }

    return recommendations.get(
        label,
        {
            "immediate": [
                "Kısa bir mola verin ve kendinize zaman ayırın.",
                "Rahat ettiğiniz bir ortamda birkaç dakika dinlenin.",
                "İhtiyaçlarınızı fark edip önceliklerinizi değerlendirin."
            ],
            "daily": [
                "Uyku ve dinlenme düzeninizi koruyun.",
                "Gün içinde hareket etmeye zaman ayırın.",
                "Dengeli beslenmeye ve su tüketimine dikkat edin.",
                "Güvendiğiniz kişilerle iletişimde kalın."
            ]
        }
    )


# ---------------------------------------------------------------------
# ÖLÇÜM KAYDI
# ---------------------------------------------------------------------

def finish_measurement(
    cfg: dict,
    uid: str,
    metrics: dict,
    raw_samples: np.ndarray | None = None,
    fs: float | None = None,
    physiological_change: dict | None = None,
) -> tuple[bool, str]:
    """Ölçüm özetini, EKG dalga örneklerini ve deney etiketlerini kaydeder."""

    if not metrics.get("is_valid"):
        return (
            False,
            "Ölçüm geçerli olmadığı için kaydedilmedi: "
            f"{metrics.get('quality', 'Analiz tamamlanmadı')}."
        )

    name = str(cfg.get("record_name") or "Ölçüm").strip() or "Ölçüm"
    self_report = {
        "text": st.session_state.get("zeta_self_report_text", ""),
        "result": st.session_state.get("zeta_self_report_result", {}),
    }
    frequency_experiment = st.session_state.get("frequency_lab_experiment", {})

    try:
        complete_measurement(
            name,
            metrics,
            cfg.get("stimulus", ""),
            raw_samples=raw_samples,
            fs=fs,
            self_report=self_report,
            frequency_experiment=frequency_experiment,
            physiological_change=physiological_change,
        )
    except Exception as exc:
        return False, f"Ölçüm kaydı oluşturulamadı: {exc}"

    records = st.session_state.get("subject_records", [])
    try:
        if st.session_state.get("records_sync_pending"):
            # Önceki başarısız kayıtlar varsa onları da aynı anda yeniden eşitle.
            save_subject_records(uid, records, st.session_state.get("auth_token"))
        else:
            # Normal durumda yalnızca yeni ölçümü yazar; diğer sekmelerdeki
            # kayıtların üzerine yazmaz ve ağ yükünü azaltır.
            new_record = records[-1] if records else None
            if not isinstance(new_record, dict):
                raise RuntimeError("Yeni ölçüm kaydı oturum arşivinde bulunamadı.")
            save_subject_record(uid, new_record, st.session_state.get("auth_token"))
        st.session_state["records_sync_pending"] = False
        st.session_state["subject_records_owner_uid"] = uid
        cloud_saved = True
        msg = f"{name}, EKG dalga formu ve ölçüm değerleri Firebase hesabınıza kaydedildi."
    except Exception as exc:
        st.session_state["records_sync_pending"] = True
        cloud_saved = False
        msg = (
            f"{name} bu oturumda korundu ancak Firebase'e yazılamadı: {exc}. "
            "Kayıt silinmedi; bağlantı düzeldiğinde Akıllı EKG Geçmişi bölümünden yeniden eşitleyin."
        )

    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
    st.session_state.last_packet_fingerprint = None
    st.session_state.test_key = None
    st.session_state.pop("last_fetch_epoch", None)
    st.session_state.pop("zeta_self_report_result", None)
    st.session_state.pop("zeta_self_report_text", None)
    st.session_state["phys_change_alert_latched"] = False

    # record_seq complete_measurement içinde yalnızca bir kez artırılır.
    try:
        cfg["record_name"] = next_default_name(
            name,
            int(st.session_state.get("record_seq", 1))
        )
    except Exception:
        cfg["record_name"] = f"{name} - Sonraki"

    return cloud_saved, msg


# ---------------------------------------------------------------------
# TEK METALİK GÜMÜŞ KUTU
# ---------------------------------------------------------------------

def _render_zeta_emotion_box(reco, change_info: dict | None = None) -> None:
    """
    Fizyolojik değerlendirme, duygu girişi ve bütün önerileri
    tek bir Streamlit metalik kutusu içinde gösterir.
    """

    st.markdown(
        """
        <style>
        /* Tek metalik kutunun dış görünümü */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background:
                linear-gradient(
                    145deg,
                    rgba(57,62,69,.97) 0%,
                    rgba(27,30,35,.99) 36%,
                    rgba(43,48,55,.98) 70%,
                    rgba(22,25,29,.99) 100%
                ) !important;

            border: 1px solid rgba(202,211,222,.43) !important;
            border-radius: 17px !important;

            box-shadow:
                inset 0 1px 0 rgba(255,255,255,.15),
                inset 0 -1px 0 rgba(0,0,0,.30),
                0 12px 32px rgba(0,0,0,.22) !important;
        }

        /* Kutunun içindeki yazı alanı */
        div[data-testid="stTextArea"] textarea {
            background:
                linear-gradient(
                    145deg,
                    #e5e8ec 0%,
                    #bdc4cc 38%,
                    #f0f2f4 62%,
                    #aeb7c1 100%
                ) !important;

            color: #171b20 !important;
            -webkit-text-fill-color: #171b20 !important;

            border: 1px solid #8d98a5 !important;
            border-radius: 10px !important;

            font-family: Manrope, Arial, sans-serif !important;
            font-size: 14px !important;
            font-weight: 500 !important;

            box-shadow:
                inset 0 1px 2px rgba(255,255,255,.85),
                inset 0 -2px 5px rgba(50,60,72,.12),
                0 4px 12px rgba(0,0,0,.13) !important;
        }

        div[data-testid="stTextArea"] textarea::placeholder {
            color: #505b67 !important;
            -webkit-text-fill-color: #505b67 !important;
            opacity: .9 !important;
        }

        div[data-testid="stTextArea"] textarea:focus {
            border-color: #e0e7ef !important;
            box-shadow:
                0 0 0 2px rgba(215,225,237,.20),
                inset 0 1px 2px rgba(255,255,255,.85),
                0 4px 14px rgba(0,0,0,.16) !important;
        }

        /* Kutudaki metin renkleri */
        div[data-testid="stVerticalBlockBorderWrapper"] h3,
        div[data-testid="stVerticalBlockBorderWrapper"] h4 {
            color: #edf0f4 !important;
            font-family: Manrope, Arial, sans-serif !important;
        }

        div[data-testid="stVerticalBlockBorderWrapper"] p,
        div[data-testid="stVerticalBlockBorderWrapper"] li {
            color: #d0d6de;
            font-family: Manrope, Arial, sans-serif !important;
        }

        /* Kutunun içindeki butonlar */
        div[data-testid="stVerticalBlockBorderWrapper"] button {
            border-radius: 9px !important;
            font-family: Manrope, Arial, sans-serif !important;
            font-weight: 600 !important;
        }

        /* Sonuçların arasındaki varsayılan çizgileri gizle */
        div[data-testid="stVerticalBlockBorderWrapper"] hr {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # Bütün Zeta ve duygu içeriği aynı container içinde.
    with st.container(border=True):

        st.markdown("### ZETA · DUYGU VE FİZYOLOJİK DEĞERLENDİRME")

        st.caption(
            "Spektral Nabız · Katılımcı bildirimi ve biyometrik değerlendirme"
        )

        # ---------------------------------------------------------
        # FİZYOLOJİK DEĞERLENDİRME
        # ---------------------------------------------------------

        if reco:

            def get_value(name, default="—"):
                if isinstance(reco, dict):
                    value = reco.get(name, default)
                else:
                    value = getattr(reco, name, default)

                if value is None or str(value).strip() == "":
                    return default

                return str(value)

            st.markdown("#### Fizyolojik değerlendirme")

            st.markdown(
                f"**{get_value('label', 'Fizyolojik değerlendirme')}**"
            )

            st.caption(
                f"Güven düzeyi: {get_value('confidence', 'Belirtilmedi')}"
            )

            basis = get_value("basis", "")
            summary = get_value("summary", "")
            breathing = get_value(
                "breathing",
                "Şu an özel bir nefes önerisi bulunmuyor."
            )

            if basis and basis != "—":
                st.markdown(f"**Değerlendirme dayanağı:** {basis}")

            if summary and summary != "—":
                st.write(summary)

            if breathing and breathing != "—":
                st.markdown("**Nefes önerisi**")
                st.write(breathing)

            st.caption(
                "EKG tek başına kişinin duygusunu belirleyemez. "
                "Bu bölüm fizyolojik ölçüm verilerini değerlendirir."
            )

        else:

            st.markdown("#### Fizyolojik değerlendirme")

            st.caption(
                "Fizyolojik değerlendirme için yeterli ve kaliteli "
                "EKG verisi bekleniyor."
            )

        # ---------------------------------------------------------
        # OTOMATİK DEĞİŞİM BİLDİRİMİ VE KATILIMCI SORUSU
        # ---------------------------------------------------------

        change_info = change_info if isinstance(change_info, dict) else {}
        if change_info.get("detected"):
            st.markdown(
                """
                <div style="border:1px solid rgba(163,230,53,.72);border-left:4px solid #a3e635;border-radius:11px;padding:13px 15px;margin:12px 0 14px;background:linear-gradient(110deg,rgba(132,204,22,.14),rgba(20,25,20,.38));box-shadow:0 0 18px rgba(163,230,53,.09);">
                  <div style="color:#bef264;font-weight:750;letter-spacing:.05em;">FİZYOLOJİK DEĞİŞİM ALGILANDI</div>
                  <div style="color:#edf3e8;margin-top:6px;">Önceki başlangıç aralığınıza göre kalp atımları arasındaki sürelerde sürdürülen bir değişim gözlemlendi.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            before_bpm = _safe_number(change_info.get("baseline_bpm"), 1)
            now_bpm = _safe_number(change_info.get("current_bpm"), 1)
            percent = _safe_number(abs(change_info.get("change_percent", 0.0)), 1)
            st.caption(
                f"Değişim yönü: {change_info.get('direction', 'Belirtilmedi')} · "
                f"Önceki yaklaşık {before_bpm} BPM → Güncel yaklaşık {now_bpm} BPM · "
                f"RR aralığı farkı: {percent}%"
            )
            st.markdown("#### Şu anda kendinizi nasıl hissediyorsunuz?")
            st.write(
                "Zeta ölçümde bir değişim algıladı. Bu değişimin o anki durumunuzla "
                "ilişkisini anlayabilmek için nasıl hissettiğinizi kendi kelimelerinizle paylaşın."
            )
        else:
            st.markdown("#### Nasıl hissediyorsunuz?")
            st.write(
                "Şu anda nasıl hissettiğinizi kendi kelimelerinizle yazın. "
                "Zeta, değerlendirmesini bu bildirime göre oluşturacaktır."
            )

        st.text_area(
            "Duygu bildiriminiz",
            key="zeta_self_report_text",
            height=105,
            placeholder=(
                "Örneğin: Şu anda biraz gerginim ve endişeli hissediyorum..."
            ),
            label_visibility="collapsed"
        )

        if st.button(
            "Duygu durumumu değerlendir",
            key="evaluate_self_report",
            type="primary",
            width="stretch"
        ):
            result = _self_report_frequency(
                st.session_state.get("zeta_self_report_text", "")
            )

            st.session_state["zeta_self_report_result"] = result

        emotion_result = st.session_state.get(
            "zeta_self_report_result"
        )

        # ---------------------------------------------------------
        # ZEТA'NIN DUYGU DEĞERLENDİRMESİ VE ÖNERİLERİ
        # ---------------------------------------------------------

        if emotion_result:

            if emotion_result.get("status") == "ok":

                selected_label = emotion_result["label"]
                selected_hz = int(emotion_result["hz"])

                st.markdown("#### Zeta'nın duygu değerlendirmesi")

                st.markdown(
                    f"**Bildiriminiz:** {selected_label}"
                )

                st.write(
                    "Yazdığınız ifadede bu duygu kategorisi öne çıkıyor. "
                    "Bu sonuç, kendi beyanınıza dayalı deneysel bir "
                    "değerlendirmedir; EKG üzerinden duygu tespiti değildir."
                )

                emotion_data = _emotion_recommendations(
                    selected_label
                )

                # Duyguya özel öneriler
                st.markdown("#### Size yönelik öneriler")

                for item in emotion_data["immediate"]:
                    st.markdown(f"- {item}")

                # Frekans önerisi
                st.markdown("#### Deneysel frekans dinletisi")

                st.markdown(
                    f"**Önerilen deneysel frekans: {selected_hz} Hz**"
                )

                st.caption(
                    "Bu frekans eşleştirmesi deneysel amaçlıdır. "
                    "Belirli bir frekansın belirli bir duyguyu "
                    "değiştirdiği veya tedavi ettiği kanıtlanmış değildir."
                )

                if st.button(
                    "Frekans bilgisini Zeta'ya seslendir",
                    key="play_self_report_frequency",
                    type="primary",
                    width="stretch"
                ):
                    try:
                        zeta.say(
                            (
                                "Kendi duygu bildiriminize göre seçilen "
                                f"deneysel ses frekansı {selected_hz} hertz."
                            )
                        )

                        st.success(
                            "Ses isteği Zeta'ya gönderildi."
                        )

                    except Exception as exc:
                        st.warning(
                            f"Ses isteği gönderilemedi: {exc}"
                        )

                st.caption("Saf deneysel tonu dinlemek ve öncesi/sonrası ölçümlerini etiketlemek için Frekans Laboratuvarı bölümünü kullanın.")

                # Günlük yaşam önerileri
                st.markdown("#### Günlük yaşam önerileri")

                for item in emotion_data["daily"]:
                    st.markdown(f"- {item}")

            else:

                st.warning(
                    emotion_result.get(
                        "message",
                        "Duygu bildirimi değerlendirilemedi."
                    )
                )

        else:

            st.caption(
                "Duygu bildiriminizi yazıp değerlendirme düğmesine "
                "bastığınızda Zeta'nın duyguya özel ve günlük yaşam "
                "önerileri bu kutunun içinde görüntülenecektir."
            )

        st.caption(
            "Bilimsel not: Duygu bildirimi katılımcının öznel beyanıdır. "
            "Ses frekansı eşleştirmeleri deneysel niteliktedir; "
            "tıbbi tanı veya tedavi önerisi değildir."
        )


# ---------------------------------------------------------------------
# ESP32 / FIREBASE VERİ ALMA
# ---------------------------------------------------------------------

def _acquire(
    cfg: dict,
    uid: str,
    fs: float,
    manual: bool,
    allow_legacy_shared: bool = False
) -> None:
    """Test sinyali veya Firebase verisini alır."""

    window = max(1, int(float(BUFFER_SECONDS) * fs))

    # TEST SİNYALİ
    if cfg.get("test_mode", False):
        key = (
            cfg.get("test_scenario"),
            fs
        )

        if (
            st.session_state.get("test_key") != key
            or not st.session_state.get("stream_buffer")
        ):
            generated = test_signal.generate(
                cfg.get("test_scenario"),
                fs,
                75.0
            )

            st.session_state.stream_buffer = (
                _to_float_array(generated).tolist()
            )

            st.session_state.test_key = key

        st.session_state.last_payload = {
            "fs": fs,
            "source": "test_mode"
        }

        st.session_state.connection_status = (
            "Dahili test sinyali (sentetik)"
        )

        return

    # FIREBASE CANLI VERİ
    try:
        packets, status, live = fetch_group_packets(
            cfg.get("group_id", ""),
            uid,
            st.session_state.get("auth_token"),
            after_seq=st.session_state.get("last_seq_seen"),
            timeout=5.0,
            allow_legacy_shared=allow_legacy_shared,
        )

    except Exception as exc:
        st.session_state.connection_status = (
            f"Firebase bağlantı hatası: {exc}"
        )
        return

    st.session_state.connection_status = status

    if not live or not packets:
        return

    if isinstance(packets, dict):
        packets = list(packets.values())

    elif not isinstance(packets, (list, tuple)):
        packets = [packets]

    received_new_samples = False

    for packet in packets:

        if not isinstance(packet, dict):
            continue

        st.session_state.last_payload = packet

        payload = packet.get(
            "samples",
            packet.get(
                "values",
                packet.get("ecg")
            )
        )

        arr = _parse_packet_samples(payload)

        if not arr.size:
            continue

        seq = packet.get(
            "seq",
            packet.get("timestamp")
        )

        if seq is not None:

            previous_seq = st.session_state.get(
                "last_seq_seen"
            )

            try:
                current_seq_num = int(float(seq))

                if previous_seq is not None:
                    try:
                        previous_seq_num = int(float(previous_seq))

                        if current_seq_num <= previous_seq_num:
                            continue

                    except (TypeError, ValueError):
                        if str(seq) == str(previous_seq):
                            continue

                st.session_state.last_seq_seen = current_seq_num

            except (TypeError, ValueError):

                if str(seq) == str(previous_seq):
                    continue

                st.session_state.last_seq_seen = seq

        else:
            fingerprint = hashlib.md5(
                arr.tobytes()
            ).hexdigest()

            if (
                fingerprint
                == st.session_state.get("last_packet_fingerprint")
            ):
                continue

            st.session_state.last_packet_fingerprint = fingerprint

        current_buffer = _to_float_array(
            st.session_state.get("stream_buffer", [])
        ).tolist()

        st.session_state.stream_buffer = (
            current_buffer + arr.tolist()
        )[-window:]

        received_new_samples = True

        try:
            pkt_fs = float(packet.get("fs") or 0)

            if pkt_fs > 0 and abs(pkt_fs - fs) > 0.5:
                st.warning(
                    f"Firebase paketindeki örnekleme frekansı "
                    f"{pkt_fs:g} Hz. Ayarlardaki değer {fs:g} Hz. "
                    "Doğru ölçüm için bu değerleri eşitleyin."
                )

        except (TypeError, ValueError):
            pass

    if received_new_samples:
        st.session_state.last_fetch_epoch = time.time()


# ---------------------------------------------------------------------
# SOL PANEL: AYARLAR
# ---------------------------------------------------------------------

def _settings_column(cfg: dict) -> bool:
    st.subheader("Bağlantı ve ölçüm ayarları")

    st.text_input(
        "Grup / kişi adı",
        key="w_record_name",
        on_change=ui_state.writeback("record_name"),
        help=(
            "Raporlarda bu ad görünür. Gerçek ad yerine "
            "kod veya takma ad kullanılması önerilir."
        )
    )

    st.caption(
        "KVKK: Sağlık verisi özel nitelikli kişisel veridir. "
        "Gerçek ad yerine Grup 1 veya K-07 gibi kodlar kullanın."
    )

    with st.expander("Veri hattı (ESP32 / Firebase yolu)"):

        st.text_input(
            "Firebase grup yolu",
            key="w_group_id",
            on_change=ui_state.writeback("group_id"),
            help=(
                "Normal hesapta /users/{uid}/groups/{yol} "
                "altında aranır. Admin oturumu ayrıca eski "
                "/gruplar/{yol} yolunu kontrol eder."
            )
        )

        cfg["group_id"] = ui_state.clean_group_id(
            cfg.get("group_id", "")
        )

    # Geçmiş kayıtlarla uyumluluk için sabit dinlenme etiketi kullanılır.
    cfg["stimulus"] = "Dinlenme (Baseline)"

    st.number_input(
        "Örnekleme frekansı (Hz)",
        min_value=20.0,
        max_value=2000.0,
        step=1.0,
        key="w_fs",
        on_change=ui_state.writeback("fs")
    )

    st.toggle(
        "Hafif yumuşatma",
        key="w_smooth",
        on_change=ui_state.writeback("smooth")
    )

    st.toggle(
        "Mevcut test sinyali modu",
        key="w_test_mode",
        on_change=ui_state.writeback("test_mode"),
        help="Sentetik test sinyalidir; gerçek sensör verisi değildir."
    )

    if cfg.get("test_mode"):

        scenario = cfg.get("test_scenario")

        if scenario not in test_signal.SCENARIOS:
            scenario = next(iter(test_signal.SCENARIOS))

        st.selectbox(
            "Test senaryosu (yalnızca gösterim)",
            list(test_signal.SCENARIOS),
            key="w_test_scenario",
            on_change=ui_state.writeback("test_scenario"),
            help=test_signal.SCENARIOS[scenario][2]
        )

    voice_fetch = st.session_state.pop(
        "do_fetch",
        False
    )

    manual_fetch = st.button(
        "Veriyi şimdi çek",
        type="primary",
        width="stretch",
        key="fetch_btn"
    )

    return bool(manual_fetch or voice_fetch)


# ---------------------------------------------------------------------
# ANA ANALİZ SAYFASI
# ---------------------------------------------------------------------

def render(cfg: dict, user: dict) -> None:
    """Analiz sayfasının ana giriş noktası."""

    defaults = {
        "stream_buffer": [],
        "last_seq_seen": None,
        "last_packet_fingerprint": None,
        "connection_status": "Bekleniyor",
        "last_fetch_epoch": None,
        "test_key": None,
        "zeta_self_report_text": "",
        "phys_change_alert_latched": False,
    }

    for key, value in defaults.items():
        st.session_state.setdefault(key, value)

    if not isinstance(cfg, dict):
        st.error("Analiz ayarları okunamadı.")
        return

    if not isinstance(user, dict) or not user.get("uid"):
        st.error("Kullanıcı oturumu bulunamadı. Lütfen tekrar giriş yapın.")
        return

    uid = user["uid"]

    try:
        fs = float(cfg.get("fs", 100.0))

        if not np.isfinite(fs) or fs <= 0:
            raise ValueError

    except (TypeError, ValueError):
        st.error("Örnekleme frekansı geçersiz.")
        return

    # ANA KOLONLAR
    left, right = st.columns([1, 2])

    with left:

        manual = _settings_column(cfg)

        _acquire(
            cfg,
            uid,
            fs,
            manual,
            allow_legacy_shared=bool(user.get("is_admin"))
        )

        st.caption(
            "Bağlantı: "
            + str(
                st.session_state.get(
                    "connection_status",
                    "Bekleniyor"
                )
            )
        )

        last = st.session_state.get("last_fetch_epoch")

        if (
            last
            and not cfg.get("test_mode", False)
        ):
            try:
                elapsed = time.time() - float(last)

                if elapsed > STALE_DATA_SECONDS:
                    st.warning(
                        f"Son canlı örnek {int(elapsed)} saniye önce alındı."
                    )

            except (TypeError, ValueError):
                pass

    # -------------------------------------------------------------
    # SİNYAL HAZIRLAMA
    # -------------------------------------------------------------

    raw_samples = _to_float_array(
        st.session_state.get("stream_buffer", [])
    )

    plot_data = _plot_samples(
        raw_samples,
        bool(cfg.get("smooth", False))
    )

    analysis_samples = _safe_analysis_samples(
        raw_samples,
        fs,
        bool(cfg.get("smooth", False))
    )

    metrics = _safe_analyze(
        analysis_samples,
        fs
    )

    # Oturum başlangıcındaki kişisel RR referansına göre değişimi izle.
    # Algoritma yalnızca kaliteli sinyal ve birden fazla tutarlı atımda uyarır.
    try:
        change_info = detect_physiological_change(raw_samples, fs)
    except Exception:
        change_info = {
            "detected": False,
            "reason": "Fizyolojik değişim değerlendirmesi tamamlanamadı.",
        }
    change_detected = bool(change_info.get("detected"))
    was_latched = bool(st.session_state.get("phys_change_alert_latched", False))
    if change_detected and not was_latched:
        st.session_state["phys_change_alert_latched"] = True
        if not cfg.get("test_mode", False):
            try:
                zeta.say(
                    "Kalp atımlarınız arasındaki sürelerde önceki başlangıç "
                    "ölçümüne göre bir değişim algılandı. Şu anda kendinizi "
                    "nasıl hissediyorsunuz? Lütfen duygu bildiriminizi paylaşın."
                )
            except Exception:
                pass
    elif not change_detected:
        st.session_state["phys_change_alert_latched"] = False

    try:
        reco = (
            recommend(metrics)
            if metrics.get("is_valid")
            else None
        )

    except Exception:
        reco = None

    # -------------------------------------------------------------
    # CANLI DURUM
    # -------------------------------------------------------------

    last_fetch = st.session_state.get("last_fetch_epoch")

    try:
        data_is_recent = (
            last_fetch is not None
            and time.time() - float(last_fetch) <= STALE_DATA_SECONDS
        )
    except (TypeError, ValueError):
        data_is_recent = False

    is_live = bool(
        not cfg.get("test_mode", False)
        and data_is_recent
        and st.session_state.get("connection_status")
        == "Firebase bağlantısı aktif"
    )

    # -------------------------------------------------------------
    # ZETA ANALİZ BAĞLAMI
    # -------------------------------------------------------------

    analysis_context = {
        "source": (
            "Sentetik test sinyali"
            if cfg.get("test_mode", False)
            else (
                "ESP32 / Firebase canlı akış"
                if is_live
                else "Canlı tampon / son ölçüm"
            )
        ),

        "signal_status": st.session_state.get(
            "connection_status",
            "Bekleniyor"
        ),

        "timestamp": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),

        "is_valid": bool(metrics.get("is_valid")),
        "hrv_valid": bool(metrics.get("hrv_valid")),

        "bpm": metrics.get("bpm"),
        "sdnn_ms": metrics.get("sdnn_ms"),
        "rmssd_ms": metrics.get("rmssd_ms"),

        "duration_s": metrics.get("duration_s"),
        "quality": metrics.get("quality"),
        "measurement_note": metrics.get("measurement_note"),

        "physiological_recommendation_key": (
            getattr(reco, "key", None)
            if reco else None
        ),

        "physiological_recommendation": (
            getattr(reco, "label", None)
            if reco else None
        ),

        "synthetic": bool(cfg.get("test_mode", False)),
        "physiological_change_detected": change_detected,
        "physiological_change": change_info,
    }

    try:
        analysis_context["emotion"] = classify_emotion(
            analysis_context
        )
    except Exception:
        analysis_context["emotion"] = None

    st.session_state["zeta_active_analysis"] = analysis_context

    try:
        st.session_state["zeta_analysis_context"] = (
            build_analysis_context(analysis_context)
        )
    except Exception:
        st.session_state["zeta_analysis_context"] = analysis_context

    # Zeta üzerinden ertelenmiş ölçüm bitirme işlemi.
    def _zeta_finish():
        result = finish_measurement(
            cfg,
            uid,
            metrics,
            raw_samples=raw_samples,
            fs=fs,
            physiological_change=change_info,
        )

        st.session_state.rerun_after_zeta = result[0]

        return result

    try:
        zeta.resolve_deferred(
            metrics,
            _zeta_finish
        )
    except Exception:
        pass

    if st.session_state.pop("rerun_after_zeta", False):
        st.rerun()

    # -------------------------------------------------------------
    # SAĞ PANEL: EKG VE TEK METALİK ZETA KUTUSU
    # -------------------------------------------------------------

    with right:

        st.subheader(
            f"Canlı EKG — {cfg.get('record_name', 'Ölçüm')}"
        )

        # 100 örnek şartı olmadan ilk veriyle grafik.
        if plot_data.size:

            try:
                plot_window = max(1, int(float(PLOT_SECONDS) * fs))
            except (TypeError, ValueError):
                plot_window = len(plot_data)

            # Değişim başlangıcı son görünüm penceresinden daha gerideyse,
            # olayın başlangıcını da gösterecek kadar grafiği genişlet.
            window_start = max(0, len(plot_data) - plot_window)
            if change_detected:
                try:
                    detected_start = int(change_info.get("start_index", -1))
                    if 0 <= detected_start < len(plot_data):
                        context_samples = max(1, int(2.0 * fs))
                        window_start = min(
                            window_start,
                            max(0, detected_start - context_samples),
                        )
                except (TypeError, ValueError, OverflowError):
                    pass

            seg = plot_data[window_start:]
            x_values = np.arange(
                window_start,
                window_start + len(seg),
                dtype=float,
            ) / fs

            fig = go.Figure()

            fig.add_trace(
                go.Scatter(
                    x=x_values,
                    y=seg,
                    mode=(
                        "lines"
                        if len(seg) > 1
                        else "markers"
                    ),
                    line={
                        "color": "#9bc9ed",
                        "width": 1.8
                    },
                    marker={
                        "color": "#dce8f4",
                        "size": 5
                    },
                    name="EKG"
                )
            )

            # Değişim aralığını gerçek sinyal çizgisinin üzerinde fosforlu
            # yeşil olarak göster. Başlangıç/bitiş indeksleri tampon indeksidir.
            if change_detected:
                try:
                    mark_start = int(change_info.get("start_index", -1)) - window_start
                    mark_end = int(change_info.get("end_index", -1)) - window_start
                    mark_start = max(0, mark_start)
                    mark_end = min(len(seg) - 1, mark_end)
                    if mark_end > mark_start:
                        highlighted = [
                            float(value) if mark_start <= idx <= mark_end else None
                            for idx, value in enumerate(seg)
                        ]
                        fig.add_trace(go.Scatter(
                            x=x_values,
                            y=highlighted,
                            mode="lines",
                            name="Fizyolojik değişim",
                            line={"color": "#dce8f4", "width": 2.6},
                            connectgaps=False,
                            hovertemplate="Değişim bölgesi<br>%{x:.2f} sn · %{y:.1f} ADC<extra></extra>",
                        ))
                        # Vurgulama aralığı yerel seg indeksidir; x ekseni ise
                        # tamponun mutlak zamanını kullanır. Bu nedenle vrect
                        # sınırlarını x_values üzerinden alarak kaymayı önle.
                        fig.add_vrect(
                            x0=float(x_values[mark_start]),
                            x1=float(x_values[mark_end]),
                            fillcolor="rgba(80,145,195,.12)",
                            line_width=0,
                            layer="below",
                        )
                except (TypeError, ValueError, IndexError):
                    pass

            fig.update_layout(
                height=320,
                margin={
                    "l": 10,
                    "r": 10,
                    "t": 20,
                    "b": 10
                },

                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#091321",

                font={
                    "color": "#e5e7eb",
                    "family": "Manrope, Arial, sans-serif"
                },

                xaxis_title="Zaman (s) — ölçüm başlangıcından",

                yaxis_title="ADC / genlik",

                showlegend=change_detected,

                xaxis={
                    "gridcolor": "rgba(110,155,195,.16)",
                    "zerolinecolor": "rgba(160,190,220,.28)"
                },

                yaxis={
                    "gridcolor": "#292e35",
                    "zerolinecolor": "#3b414a"
                },

                hovermode="x unified"
            )

            st.plotly_chart(
                fig,
                width="stretch",
                config={
                    "displayModeBar": False,
                    "responsive": True
                }
            )

            st.caption(
                f"Canlı tampon: {len(raw_samples)} örnek · "
                f"Gösterilen: {len(seg)} örnek · "
                f"Süre: {len(raw_samples) / fs:.2f} sn"
            )
            if change_detected:
                st.caption(
                    f"Fosforlu yeşil: {change_info.get('direction', 'Fizyolojik değişim')} bölgesi · "
                    f"önceki {change_info.get('baseline_bpm', '—')} BPM → "
                    f"güncel {change_info.get('current_bpm', '—')} BPM. "
                    "Bu işaret tıbbi ritim bozukluğu tanısı değildir."
                )

        else:

            st.info(
                "Henüz EKG örneği alınmadı. ESP32'nin Firebase'e "
                "veri gönderdiğini ve Firebase grup yolunun "
                "doğru olduğunu kontrol edin."
            )

        # ---------------------------------------------------------
        # BPM / HRV METRİKLERİ
        # ---------------------------------------------------------

        if metrics.get("is_valid"):

            a, b, c = st.columns(3)

            a.metric(
                "BPM",
                _safe_number(metrics.get("bpm"), 1)
            )

            b.metric(
                "SDNN",
                _safe_number(
                    metrics.get("sdnn_ms"),
                    1,
                    " ms"
                )
            )

            c.metric(
                "RMSSD",
                _safe_number(
                    metrics.get("rmssd_ms"),
                    1,
                    " ms"
                )
            )

            quality = metrics.get(
                "quality",
                "Analiz tamamlandı."
            )

            if metrics.get("hrv_valid"):
                st.success(str(quality))
            else:
                st.info(str(quality))

        elif raw_samples.size:

            st.info(
                "EKG sinyali canlı olarak gösteriliyor. "
                f"Analiz durumu: {metrics.get('quality', 'Veri birikiyor.')}"
            )

        else:

            st.caption(
                metrics.get(
                    "quality",
                    "Analiz için EKG verisi bekleniyor."
                )
            )

        note = metrics.get("measurement_note")

        if note:
            st.caption(str(note))

        # ---------------------------------------------------------
        # BÜTÜN ZETA / DUYGU İÇERİĞİ TEK KUTUDA
        # ---------------------------------------------------------

        _render_zeta_emotion_box(reco, change_info)

        # ---------------------------------------------------------
        # ÖLÇÜMÜ BİTİR
        # ---------------------------------------------------------

        label = "Ölçümü kaydet ve sonraki ölçüme geç"

        if st.button(
            label,
            disabled=not bool(metrics.get("is_valid")),
            type="primary",
            key="finish_btn"
        ):

            ok, msg = finish_measurement(
                cfg,
                uid,
                metrics,
                raw_samples=raw_samples,
                fs=fs,
                physiological_change=change_info,
            )

            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.warning(msg)

    # -------------------------------------------------------------
    # KİŞİSEL KALP PROFİLİ VE SPOTIFY TERCİHLERİ
    # Bu alan mevcut Analiz sayfasında kalır; Firebase/cihaz hattına dokunmaz.
    # -------------------------------------------------------------

    try:
        render_personalization_panel(metrics, reco)
    except Exception as exc:
        st.error(f"Kişiselleştirme alanı yüklenemedi: {type(exc).__name__}: {exc}")

    # -------------------------------------------------------------
    # CANLI VERİ YENİLEME
    # -------------------------------------------------------------

    if not cfg.get("test_mode", False):

        try:
            poll_interval = max(
                1,
                int(cfg.get("poll_interval", 2) or 2)
            )
        except (TypeError, ValueError):
            poll_interval = 2

        time.sleep(poll_interval)
        st.rerun()
