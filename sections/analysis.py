"""Analiz sayfası: ESP32/Firebase canlı EKG, analiz, öneri ve ölçüm kaydı."""
from __future__ import annotations

import hashlib
import time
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


def _to_float_array(value) -> np.ndarray:
    """Firebase paketindeki örnekleri, mümkün olduğunca kısa paketleri de koruyarak alır."""
    if value is None:
        return np.asarray([], dtype=float)

    if isinstance(value, dict):
        # Firebase bazen dizileri {"0": ..., "1": ...} biçiminde döndürebilir.
        for field in ("samples", "values", "data", "ecg"):
            if field in value:
                value = value[field]
                break
        else:
            keys = list(value.keys())
            try:
                keys.sort(key=lambda item: float(item))
                value = [value[key] for key in keys]
            except (TypeError, ValueError):
                return np.asarray([], dtype=float)

    if isinstance(value, str):
        # Bazı ESP32 gönderimleri [1,2,3] JSON metni veya 1,2,3 CSV metni olabilir.
        import json
        text_value = value.strip()
        try:
            value = json.loads(text_value)
        except (json.JSONDecodeError, TypeError):
            separators = text_value.replace(";", ",").replace("\n", ",")
            value = [part.strip() for part in separators.split(",") if part.strip()]

    try:
        arr = np.asarray(value, dtype=float).reshape(-1)
    except (TypeError, ValueError):
        return np.asarray([], dtype=float)

    if not arr.size:
        return np.asarray([], dtype=float)

    return arr[np.isfinite(arr)]


def _parse_packet_samples(payload) -> np.ndarray:
    """
    Önce projenin mevcut parser'ını kullanır.
    Parser kısa paketleri boş döndürürse liste/dizi içeriğini doğrudan alır;
    böylece 100 örnek birikmesi grafik için ön koşul olmaz.
    """
    try:
        parsed = _to_float_array(parse_samples(payload))
        if parsed.size:
            return parsed
    except Exception:
        pass

    return _to_float_array(payload)


def _fallback_metrics(sample_count: int, fs: float, message: str) -> dict:
    """Analiz henüz yapılamadığında arayüzün beklediği güvenli metrik yapısı."""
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
            "BPM/HRV ve ölçüm kaydı için analiz modülünün yeterli ve kaliteli "
            "veri toplaması gerekir."
        ),
    }


def _safe_analysis_samples(raw_samples: np.ndarray, fs: float, smooth: bool) -> np.ndarray:
    """Analiz için mevcut filtreyi kullanır; filtre kısa sinyali yok ederse ham veriye döner."""
    if not raw_samples.size:
        return raw_samples

    try:
        processed = _to_float_array(moving_average(raw_samples, fs, smooth))
        if processed.size:
            return processed
    except Exception:
        pass

    return raw_samples.copy()


def _safe_analyze(samples: np.ndarray, fs: float) -> dict:
    """Kısa veri analiz motorunda hata oluştursa bile canlı grafik çalışmaya devam eder."""
    if not samples.size:
        return _fallback_metrics(0, fs, "Henüz EKG örneği alınmadı.")

    try:
        metrics = analyze_ecg_signal(samples, fs)
        if not isinstance(metrics, dict):
            raise TypeError("EKG analiz fonksiyonu sözlük döndürmedi.")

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
            "Canlı sinyal alınıyor; analiz için yeterli veri oluşması bekleniyor."
        )


def _plot_samples(raw_samples: np.ndarray, smooth: bool) -> np.ndarray:
    """Grafik filtresini kısa örneklerde de çalıştırır; örnek sayısını düşürmez."""
    if not smooth or len(raw_samples) < 3:
        return raw_samples

    window = min(5, len(raw_samples))
    if window % 2 == 0:
        window -= 1

    if window < 3:
        return raw_samples

    kernel = np.ones(window, dtype=float) / window
    return np.convolve(raw_samples, kernel, mode="same")


def finish_measurement(cfg: dict, uid: str, metrics: dict) -> tuple[bool, str]:
    """Ölçümü kaydeder, tamponu temizler, sonraki veriye geçer."""
    if not metrics.get("is_valid"):
        return False, f"Ölçüm geçerli olmadığı için kaydedilmedi: {metrics.get('quality')}."

    name = cfg["record_name"]
    complete_measurement(name, metrics, cfg["stimulus"])

    try:
        save_subject_records(
            uid,
            st.session_state.subject_records,
            st.session_state.auth_token
        )
        msg = f"{name} kaydedildi ve sonraki veriye geçildi."
    except Exception as exc:
        msg = f"{name} bu oturumda kaydedildi ancak buluta yazılamadı: {exc}"

    st.session_state.stream_buffer = []
    st.session_state.last_seq_seen = None
    st.session_state.last_packet_fingerprint = None
    st.session_state.test_key = None
    st.session_state.pop("last_fetch_epoch", None)

    cfg["record_name"] = next_default_name(
        name,
        st.session_state.record_seq
    )

    return True, msg


def _recommendation_card(reco) -> None:
    # HTML'e yazılan tüm dinamik alanlar escape edilir.
    val = lambda item: escape(str(item), quote=True)
    tips = "".join(f"<li>{val(t)}</li>" for t in reco.tips)

    st.markdown(f"""
<div class="sn-card"><div><span class="sn-hz">{val(reco.hz)} Hz</span><span class="sn-chip">deneysel öneri</span></div>
<p><b>{val(reco.label)}</b> · güven: {val(reco.confidence)} · <span style="color:#9aa3ae">{val(reco.basis)}</span></p>
<p>{val(reco.summary)}</p><p><b>Frekans gerekçesi:</b> {val(reco.hz_reason)}</p>
<p><b>Günlük yaşam önerileri</b></p><ul style="margin:.2rem 0 .4rem 1.1rem;color:#cfd4da;font-size:.9rem">{tips}</ul>
<p><b>Nefes:</b> {val(reco.breathing)}</p>
<p style="font-size:.78rem;color:#8d95a0">EKG tek başına duyguyu belirleyemez; bu çıktı fizyolojik uyarılma düzeyine dayalı deneysel bir eğilim tahminidir ve tıbbi tanı değildir.</p></div>""",
        unsafe_allow_html=True
    )


def _acquire(
    cfg: dict,
    uid: str,
    fs: float,
    manual: bool,
    allow_legacy_shared: bool = False
) -> None:
    """
    Test sinyalini üretir veya her sayfa çalışmasında Firebase'den yeni paket çeker.
    Canlı grafiğin başlaması için 100 örneğin birikmesini beklemez.
    """
    window = max(1, int(BUFFER_SECONDS * fs))

    if cfg["test_mode"]:
        key = (cfg["test_scenario"], fs)

        if (
            st.session_state.get("test_key") != key
            or not st.session_state.get("stream_buffer")
        ):
            generated = test_signal.generate(
                cfg["test_scenario"],
                fs,
                75.0
            )
            st.session_state.stream_buffer = _to_float_array(generated).tolist()
            st.session_state.test_key = key

        st.session_state.last_payload = {
            "fs": fs,
            "source": "test_mode"
        }
        st.session_state.connection_status = "Dahili test sinyali (sentetik)"
        return

    # Canlı EKG modunda auto_sync kapalı olsa bile veri çekilir.
    # Böylece sayfa ilk açıldığında ve her otomatik yenilemede Firebase kontrol edilir.
    try:
        packets, status, live = fetch_group_packets(
            cfg["group_id"],
            uid,
            st.session_state.auth_token,
            after_seq=st.session_state.get("last_seq_seen"),
            timeout=5.0,
            allow_legacy_shared=allow_legacy_shared,
        )
    except Exception as exc:
        st.session_state.connection_status = f"Firebase bağlantı hatası: {exc}"
        return

    st.session_state.connection_status = status

    if not live or not packets:
        return

    # Firebase veriyi bazen liste, bazen anahtar-değer sözlüğü olarak döndürebilir.
    if isinstance(packets, dict):
        packets = list(packets.values())
    elif not isinstance(packets, (list, tuple)):
        packets = [packets]

    received_new_samples = False

    for packet in packets:
        if not isinstance(packet, dict):
            continue

        st.session_state.last_payload = packet
        arr = _parse_packet_samples(packet.get("samples", packet.get("values", packet.get("ecg"))))

        # Boş/bozuk paket, mevcut canlı tamponu silmez.
        if not arr.size:
            continue

        seq = packet.get("seq", packet.get("timestamp"))
        if seq is not None:
            # Sayısal/sıralı paket numarası varsa fetch_group_packets'e aynen aktarılır.
            if str(seq) == str(st.session_state.get("last_seq_seen")):
                continue
            try:
                st.session_state.last_seq_seen = int(float(seq))
            except (TypeError, ValueError):
                st.session_state.last_seq_seen = seq
        else:
            # Hash yalnızca tekrar paketi ayırt etmek içindir; after_seq alanına yazılmaz.
            fingerprint = hashlib.md5(arr.tobytes()).hexdigest()
            if fingerprint == st.session_state.get("last_packet_fingerprint"):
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
            if pkt_fs and abs(pkt_fs - fs) > 0.5:
                st.warning(
                    f"Pakette örnekleme frekansı {pkt_fs:g} Hz; "
                    f"yukarıdaki değer {fs:g} Hz. Doğru ölçüm için eşitleyin."
                )
        except (TypeError, ValueError):
            pass

    if received_new_samples:
        st.session_state.last_fetch_epoch = time.time()


def _settings_column(cfg: dict) -> bool:
    st.subheader("Bağlantı ve ölçüm ayarları")

    st.text_input(
        "Grup / kişi adı",
        key="w_record_name",
        on_change=ui_state.writeback("record_name"),
        help="Raporlarda bu ad görünür. Yazıp Enter'a basın; sağdaki düğme bu ada göre güncellenir."
    )

    st.caption(
        "KVKK: sağlık verisi özel nitelikli kişisel veridir; "
        "gerçek ad yerine kod/takma ad (ör. “Grup 1”, “K-07”) önerilir."
    )

    with st.expander("Veri hattı (ESP32 / Firebase yolu)"):
        st.text_input(
            "Firebase grup yolu",
            key="w_group_id",
            on_change=ui_state.writeback("group_id"),
            help="Normal hesapta /users/{uid}/groups/{yol} altında aranır. "
                 "Admin oturumu ayrıca eski /gruplar/{yol} yolunu kontrol eder."
        )

        cfg["group_id"] = ui_state.clean_group_id(cfg["group_id"])

    st.selectbox(
        "Deney aşaması",
        ui_state.STIMULI,
        key="w_stimulus",
        on_change=ui_state.writeback("stimulus")
    )

    st.number_input(
        "Örnekleme frekansı (Hz)",
        20.0,
        2000.0,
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
        help="Dahili sentetik EKG sinyali; gerçek sensör verisi değildir."
    )

    if cfg["test_mode"]:
        st.selectbox(
            "Test senaryosu (yalnızca gösterim)",
            list(test_signal.SCENARIOS),
            key="w_test_scenario",
            on_change=ui_state.writeback("test_scenario"),
            help=test_signal.SCENARIOS[cfg["test_scenario"]][2]
        )

    voice_fetch = st.session_state.pop("do_fetch", False)

    return (
        st.button(
            "Veriyi şimdi çek",
            type="primary",
            use_container_width=True,
            key="fetch_btn"
        )
        or voice_fetch
    )


def render(cfg: dict, user: dict) -> None:
    # Beklenmeyen ilk-oturum anahtar eksiklerinde sayfanın çökmesini önle.
    st.session_state.setdefault("stream_buffer", [])
    st.session_state.setdefault("last_seq_seen", None)
    st.session_state.setdefault("last_packet_fingerprint", None)
    st.session_state.setdefault("connection_status", "Bekleniyor")

    uid = user["uid"]
    fs = float(cfg["fs"])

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
            f"Bağlantı: {st.session_state.get('connection_status', 'Bekleniyor')}"
        )

        last = st.session_state.get("last_fetch_epoch")

        if (
            last
            and not cfg["test_mode"]
            and time.time() - float(last) > STALE_DATA_SECONDS
        ):
            st.warning(
                f"Son canlı örnek {int(time.time() - float(last))} saniye önce alındı."
            )

    # Grafik ham veriden hazırlanır. Analiz/filtreleme grafiğin görünmesini engellemez.
    raw_samples = _to_float_array(st.session_state.get("stream_buffer", []))
    plot_data = _plot_samples(raw_samples, bool(cfg["smooth"]))

    analysis_samples = _safe_analysis_samples(
        raw_samples,
        fs,
        bool(cfg["smooth"])
    )
    metrics = _safe_analyze(analysis_samples, fs)

    try:
        reco = recommend(metrics) if metrics.get("is_valid") else None
    except Exception:
        reco = None

    last_fetch = st.session_state.get("last_fetch_epoch")

    is_live = bool(
        not cfg["test_mode"]
        and last_fetch
        and time.time() - float(last_fetch) <= STALE_DATA_SECONDS
        and st.session_state.get("connection_status") == "Firebase bağlantısı aktif"
    )

    analysis_context = {
        "source": (
            "Sentetik test sinyali"
            if cfg["test_mode"]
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
        "timestamp": __import__("datetime").datetime.now().astimezone().isoformat(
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
        "recommendation_key": reco.key if reco else None,
        "recommendation": reco.label if reco else None,
        "recommended_hz": reco.hz if reco else None,
        "synthetic": bool(cfg["test_mode"]),
    }

    # Duygu sınıflandırması Zeta'nın analiz bağlamında kullanılmaya devam eder.
    analysis_context["emotion"] = classify_emotion(analysis_context)

    st.session_state["zeta_active_analysis"] = analysis_context
    st.session_state["zeta_analysis_context"] = build_analysis_context(
        analysis_context
    )

    def _zeta_finish():
        result = finish_measurement(cfg, uid, metrics)
        st.session_state.rerun_after_zeta = result[0]
        return result

    zeta.resolve_deferred(metrics, _zeta_finish)

    if st.session_state.pop("rerun_after_zeta", False):
        st.rerun()

    with right:
        st.subheader(f"Canlı EKG — {cfg['record_name']}")

        if plot_data.size:
            plot_window = max(1, int(float(PLOT_SECONDS) * fs))
            seg = plot_data[-plot_window:]
            x_values = np.arange(len(seg), dtype=float) / fs

            fig = go.Figure(
                go.Scatter(
                    x=x_values,
                    y=seg,
                    mode="lines" if len(seg) > 1 else "markers",
                    line={"color": "#d5dae1", "width": 1.6},
                    marker={"color": "#d5dae1", "size": 6},
                    name="EKG"
                )
            )

            fig.update_layout(
                height=320,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="#0b0c0e",
                plot_bgcolor="#121417",
                font_color="#e5e7eb",
                xaxis_title=f"Zaman (s) — son {PLOT_SECONDS} sn",
                yaxis_title="ADC / genlik",
                showlegend=False
            )

            st.plotly_chart(fig, use_container_width=True)

            st.caption(
                f"Canlı tampon: {len(raw_samples)} örnek · "
                f"Gösterilen: {len(seg)} örnek · "
                f"Süre: {len(raw_samples) / fs:.2f} sn"
            )
        else:
            st.info(
                "Henüz EKG örneği alınmadı. ESP32'nin Firebase'e veri "
                "gönderdiğini ve yukarıdaki Firebase yolunun doğru olduğunu kontrol edin."
            )

        if metrics.get("is_valid"):
            a, b, c = st.columns(3)

            a.metric("BPM", f'{metrics["bpm"]:.1f}')

            b.metric(
                "SDNN",
                f'{metrics["sdnn_ms"]:.1f} ms'
                if metrics["sdnn_ms"] is not None
                else "Raporlanmadı"
            )

            c.metric(
                "RMSSD",
                f'{metrics["rmssd_ms"]:.1f} ms'
                if metrics["rmssd_ms"] is not None
                else "Raporlanmadı"
            )

            (st.success if metrics.get("hrv_valid") else st.info)(
                metrics["quality"]
            )
        elif raw_samples.size:
            st.info(
                "EKG sinyali canlı olarak gösteriliyor. "
                f"Analiz durumu: {metrics.get('quality', 'Veri birikiyor.')}"
            )
        else:
            st.caption(metrics.get("quality", "Analiz için EKG verisi bekleniyor."))

        note = metrics.get("measurement_note")
        if note:
            st.caption(note)

        if reco:
            st.subheader("Zeta değerlendirmesi")
            _recommendation_card(reco)

            if st.button(
                "Önerilen frekansı dinlet (düşük ses)",
                key="play_reco"
            ):
                zeta.say(
                    f"{reco.hz} hertz deneysel ton çalıyor. "
                    "Ses seviyesini düşük tutun.",
                    tone_hz=reco.hz
                )

            st.caption(
                "İpucu: “Zeta, günlük yaşam önerilerini söyle”, "
                "“nefes önerisini söyle”, “BPM'imi söyle” gibi "
                "parça parça sorabilirsiniz."
            )

        label = (
            f"{tr_accusative(cfg['record_name'])} bitir ve sonraki veriye geç"
        )

        if st.button(
            label,
            disabled=not bool(metrics.get("is_valid")),
            type="primary",
            key="finish_btn"
        ):
            ok, msg = finish_measurement(cfg, uid, metrics)
            (st.success if ok else st.warning)(msg)

            if ok:
                st.rerun()

    # Gerçek canlı akış için auto_sync ayarı kapalı olsa da periyodik yenile.
    # En az 1 saniye beklemek gereksiz sık Firebase isteğini önler.
    if not cfg["test_mode"]:
        try:
            poll_interval = max(1, int(cfg.get("poll_interval", 2) or 2))
        except (TypeError, ValueError):
            poll_interval = 2
        time.sleep(poll_interval)
        st.rerun()
