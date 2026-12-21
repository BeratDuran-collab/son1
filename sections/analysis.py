
"""Analiz sayfası: ESP32/Firebase canlı EKG, analiz, öneri ve ölçüm kaydı."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from html import escape

import numpy as np
import plotly.graph_objects as go
import streamlit as st

import test_signal
import ui_state
import zeta_assistant as zeta

from config import BUFFER_SECONDS, PLOT_SECONDS, STALE_DATA_SECONDS
from database import fetch_group_packets, save_subject_records
from ecg_processing import analyze_ecg_signal, moving_average, parse_samples
from recommendations import recommend
from emotion_classifier import classify_emotion
from zeta_context import build_analysis_context
from record_manager import complete_measurement, next_default_name, tr_accusative


# ---------------------------------------------------------------------
# GENEL YARDIMCI FONKSİYONLAR
# ---------------------------------------------------------------------

def _to_float_array(value) -> np.ndarray:
    """Firebase'den gelen farklı veri biçimlerini güvenli NumPy dizisine çevirir."""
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
    """
    Önce mevcut ECG parser'ını kullanır.
    Parser kısa paketleri boş döndürürse doğrudan veriyi okumayı dener.
    """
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
    """Analiz henüz yapılamadığında güvenli metrik yapısı döndürür."""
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
    """None, NaN veya hatalı metrik değerlerinin arayüzü çökertmesini önler."""
    try:
        number = float(value)

        if not np.isfinite(number):
            return "Raporlanmadı"

        return f"{number:.{digits}f}{suffix}"

    except (TypeError, ValueError):
        return "Raporlanmadı"


# ---------------------------------------------------------------------
# ÖLÇÜM KAYDI
# ---------------------------------------------------------------------

def finish_measurement(
    cfg: dict,
    uid: str,
    metrics: dict
) -> tuple[bool, str]:
    """Ölçümü kaydeder ve sonraki ölçüm için tamponu temizler."""

    if not metrics.get("is_valid"):
        return (
            False,
            "Ölçüm geçerli olmadığı için kaydedilmedi: "
            f"{metrics.get('quality', 'Analiz tamamlanmadı')}."
        )

    name = str(cfg.get("record_name") or "Ölçüm").strip()

    if not name:
        name = "Ölçüm"

    try:
        complete_measurement(
            name,
            metrics,
            cfg.get("stimulus", "")
        )
    except Exception as exc:
        return False, f"Ölçüm kaydı oluşturulamadı: {exc}"

    try:
        save_subject_records(
            uid,
            st.session_state.get("subject_records", []),
            st.session_state.get("auth_token")
        )

        msg = f"{name} kaydedildi ve sonraki veriye geçildi."

    except Exception as exc:
        msg = (
            f"{name} bu oturumda kaydedildi ancak buluta "
            f"yazılamadı: {exc}"
        )

    # Sonraki ölçüm için canlı tamponu temizle.
    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
    st.session_state.last_packet_fingerprint = None
    st.session_state.test_key = None
    st.session_state.pop("last_fetch_epoch", None)

    try:
        st.session_state.record_seq = (
            int(st.session_state.get("record_seq", 0)) + 1
        )

        cfg["record_name"] = next_default_name(
            name,
            st.session_state.record_seq
        )

    except Exception:
        cfg["record_name"] = f"{name} - Sonraki"

    return True, msg


# ---------------------------------------------------------------------
# ÖNERİ KARTI
# ---------------------------------------------------------------------

def _recommendation_card(reco) -> None:
    """Öneri kartını mevcut metalik site tasarımına uygun gösterir."""
    val = lambda item: escape(str(item), quote=True)

    tips_data = getattr(reco, "tips", []) or []

    tips = "".join(
        f"<li>{val(tip)}</li>"
        for tip in tips_data
    )

    st.markdown(
        f"""
        <div class="sn-card">
            <div>
                <span class="sn-hz">{val(getattr(reco, "hz", "—"))} Hz</span>
                <span class="sn-chip">deneysel öneri</span>
            </div>

            <p>
                <b>{val(getattr(reco, "label", "Öneri"))}</b>
                · Güven: {val(getattr(reco, "confidence", "—"))}
                · <span style="color:#9aa3ae">
                    {val(getattr(reco, "basis", "—"))}
                  </span>
            </p>

            <p>{val(getattr(reco, "summary", ""))}</p>

            <p>
                <b>Frekans gerekçesi:</b>
                {val(getattr(reco, "hz_reason", ""))}
            </p>

            <p><b>Günlük yaşam önerileri</b></p>

            <ul style="
                margin:.2rem 0 .4rem 1.1rem;
                color:#cfd4da;
                font-size:.9rem;
            ">
                {tips}
            </ul>

            <p>
                <b>Nefes:</b>
                {val(getattr(reco, "breathing", "—"))}
            </p>

            <p style="
                font-size:.78rem;
                color:#8d95a0;
            ">
                EKG tek başına duyguyu belirleyemez.
                Bu çıktı fizyolojik ölçümlere dayalı deneysel
                bir değerlendirmedir; tıbbi tanı değildir.
                Önerilen ses frekanslarının tedavi etkisi
                kanıtlanmış değildir.
            </p>
        </div>
        """,
        unsafe_allow_html=True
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
    """
    Test sinyali veya Firebase verisini alır.
    Grafik için 100 örnek birikmesini beklemez.
    """

    window = max(1, int(float(BUFFER_SECONDS) * fs))

    # ---------------- TEST SİNYALİ ----------------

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

    # ---------------- FIREBASE CANLI VERİ ----------------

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

        # Boş paket mevcut grafiği silmez.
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

        # Paket örnekleme frekansı kontrolü.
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

    st.selectbox(
        "Deney aşaması",
        ui_state.STIMULI,
        key="w_stimulus",
        on_change=ui_state.writeback("stimulus")
    )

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

        st.selectbox(
            "Test senaryosu (yalnızca gösterim)",
            list(test_signal.SCENARIOS),
            key="w_test_scenario",
            on_change=ui_state.writeback("test_scenario"),
            help=test_signal.SCENARIOS[
                cfg["test_scenario"]
            ][2]
        )

    voice_fetch = st.session_state.pop(
        "do_fetch",
        False
    )

    manual_fetch = st.button(
        "Veriyi şimdi çek",
        type="primary",
        use_container_width=True,
        key="fetch_btn"
    )

    return bool(manual_fetch or voice_fetch)


# ---------------------------------------------------------------------
# ANA ANALİZ SAYFASI
# ---------------------------------------------------------------------

def render(cfg: dict, user: dict) -> None:
    """Analiz sayfasının ana giriş noktası."""

    # İlk oturumda eksik anahtarların hata oluşturmasını engelle.
    defaults = {
        "stream_buffer": [],
        "last_seq_seen": None,
        "last_packet_fingerprint": None,
        "connection_status": "Bekleniyor",
        "last_fetch_epoch": None,
        "test_key": None,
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
        fs = float(cfg.get("fs", 250.0))

        if not np.isfinite(fs) or fs <= 0:
            raise ValueError

    except (TypeError, ValueError):
        st.error("Örnekleme frekansı geçersiz.")
        return

    # Ana kolonlar: mevcut sayfa düzeni korunur.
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

        "recommendation_key": (
            getattr(reco, "key", None)
            if reco else None
        ),

        "recommendation": (
            getattr(reco, "label", None)
            if reco else None
        ),

        "recommended_hz": (
            getattr(reco, "hz", None)
            if reco else None
        ),

        "synthetic": bool(cfg.get("test_mode", False)),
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
            metrics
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
    # SAĞ PANEL: EKG VE ANALİZ
    # -------------------------------------------------------------

    with right:

        st.subheader(
            f"Canlı EKG — {cfg.get('record_name', 'Ölçüm')}"
        )

        # EKG grafiği ilk örnek geldiği anda çizilir.
        # 100 örnek şartı yoktur.
        if plot_data.size:

            try:
                plot_window = max(
                    1,
                    int(float(PLOT_SECONDS) * fs)
                )
            except (TypeError, ValueError):
                plot_window = len(plot_data)

            seg = plot_data[-plot_window:]

            x_values = (
                np.arange(len(seg), dtype=float) / fs
            )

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
                        "color": "#d5dae1",
                        "width": 1.6
                    },
                    marker={
                        "color": "#d5dae1",
                        "size": 6
                    },
                    name="EKG"
                )
            )

            fig.update_layout(
                height=320,
                margin={
                    "l": 10,
                    "r": 10,
                    "t": 20,
                    "b": 10
                },

                paper_bgcolor="#0b0c0e",
                plot_bgcolor="#121417",

                font={
                    "color": "#e5e7eb",
                    "family": "Manrope, Arial, sans-serif"
                },

                xaxis_title=(
                    f"Zaman (s) — son {PLOT_SECONDS} sn"
                ),

                yaxis_title="ADC / genlik",

                showlegend=False,

                xaxis={
                    "gridcolor": "#292e35",
                    "zerolinecolor": "#3b414a"
                },

                yaxis={
                    "gridcolor": "#292e35",
                    "zerolinecolor": "#3b414a"
                },

                hovermode="x unified"
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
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
        # ZETA DEĞERLENDİRMESİ
        # ---------------------------------------------------------

        if reco:

            st.subheader("Zeta değerlendirmesi")

            _recommendation_card(reco)

            if st.button(
                "Önerilen frekansı dinlet (düşük ses)",
                key="play_reco"
            ):

                try:
                    zeta.say(
                        f"{reco.hz} hertz deneysel ton çalıyor. "
                        "Ses seviyesini düşük tutun.",
                        tone_hz=reco.hz
                    )

                except Exception as exc:
                    st.warning(
                        f"Ses oynatma başlatılamadı: {exc}"
                    )

            st.caption(
                "İpucu: “Zeta, günlük yaşam önerilerini söyle”, "
                "“nefes önerisini söyle”, “BPM'imi söyle” gibi "
                "sorular sorabilirsiniz."
            )

        # ---------------------------------------------------------
        # ÖLÇÜMÜ BİTİR
        # ---------------------------------------------------------

        label = (
            f"{tr_accusative(cfg.get('record_name', 'Ölçüm'))} "
            "bitir ve sonraki veriye geç"
        )

        if st.button(
            label,
            disabled=not bool(metrics.get("is_valid")),
            type="primary",
            key="finish_btn"
        ):

            ok, msg = finish_measurement(
                cfg,
                uid,
                metrics
            )

            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.warning(msg)

    # -------------------------------------------------------------
    # CANLI VERİ YENİLEME
    # -------------------------------------------------------------

    # Mevcut otomatik yenileme davranışı korunur.
    # Firebase isteği en az 1 saniye aralıkla yapılır.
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
