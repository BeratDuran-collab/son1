
"""Analiz sayfası: veri alma (ESP32/Firebase veya test sinyali), EKG analizi, öneri kartı, kayıt."""
from __future__ import annotations

import hashlib
import time
from html import escape

import numpy as np
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

import test_signal
import ui_state
import zeta_assistant as zeta

from config import BUFFER_SECONDS, PLOT_SECONDS, STALE_DATA_SECONDS
from database import fetch_group_packets, save_subject_records
from ecg_processing import analyze_ecg_signal, moving_average, parse_samples
from recommendations import recommend
from emotion_visuals import render_emotion_visual
from emotion_classifier import classify_emotion
from zeta_context import build_analysis_context
from record_manager import complete_measurement, next_default_name, tr_accusative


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
    st.session_state.test_key = None

    cfg["record_name"] = next_default_name(
        name,
        st.session_state.record_seq
    )

    return True, msg


def _recommendation_card(reco) -> None:
    """Zeta değerlendirme kartını gösterir."""

    val = lambda item: escape(str(item), quote=True)

    tips = "".join(
        f"<li>{val(t)}</li>"
        for t in reco.tips
    )

    st.markdown(
        f"""
<div class="sn-card">
    <div>
        <span class="sn-hz">{val(reco.hz)} Hz</span>
        <span class="sn-chip">deneysel öneri</span>
    </div>

    <p>
        <b>{val(reco.label)}</b> ·
        güven: {val(reco.confidence)} ·
        <span style="color:#9aa3ae">{val(reco.basis)}</span>
    </p>

    <p>{val(reco.summary)}</p>

    <p><b>Frekans gerekçesi:</b> {val(reco.hz_reason)}</p>

    <p><b>Günlük yaşam önerileri</b></p>

    <ul style="margin:.2rem 0 .4rem 1.1rem;color:#cfd4da;font-size:.9rem">
        {tips}
    </ul>

    <p><b>Nefes:</b> {val(reco.breathing)}</p>

    <p style="font-size:.78rem;color:#8d95a0">
        EKG tek başına duyguyu belirleyemez; bu çıktı fizyolojik
        uyarılma düzeyine dayalı deneysel bir eğilim tahminidir
        ve tıbbi tanı değildir.
    </p>
</div>
        """,
        unsafe_allow_html=True
    )


def _acquire(
    cfg: dict,
    uid: str,
    fs: float,
    manual: bool,
    allow_legacy_shared: bool = False
) -> None:
    """Test sinyalini üretir veya Firebase'den yeni paketi tampona ekler."""

    window = int(BUFFER_SECONDS * fs)

    if cfg["test_mode"]:
        key = (cfg["test_scenario"], fs)

        if (
            st.session_state.get("test_key") != key
            or not st.session_state.stream_buffer
        ):
            st.session_state.stream_buffer = test_signal.generate(
                cfg["test_scenario"],
                fs,
                75.0
            ).tolist()

            st.session_state.test_key = key

        st.session_state.last_payload = {
            "fs": fs,
            "source": "test_mode"
        }

        st.session_state.connection_status = "Dahili test sinyali (sentetik)"
        return

    if not (manual or cfg["auto_sync"]):
        return

    packets, status, live = fetch_group_packets(
        cfg["group_id"],
        uid,
        st.session_state.auth_token,
        after_seq=st.session_state.get("last_seq_seen"),
        timeout=5.0,
        allow_legacy_shared=allow_legacy_shared,
    )

    st.session_state.connection_status = status

    if not (live and packets):
        return

    for packet in packets:
        st.session_state.last_payload = packet

        arr = parse_samples(packet.get("samples"))

        if not arr.size:
            continue

        seq = packet.get("seq", packet.get("timestamp"))

        if seq is None:
            seq = hashlib.md5(arr.tobytes()).hexdigest()

        if str(seq) == str(st.session_state.get("last_seq_seen")):
            continue

        st.session_state.stream_buffer = (
            st.session_state.stream_buffer + arr.tolist()
        )[-window:]

        try:
            st.session_state.last_seq_seen = int(float(seq))
        except (TypeError, ValueError):
            st.session_state.last_seq_seen = seq

        try:
            pkt_fs = float(packet.get("fs") or 0)

            if pkt_fs and abs(pkt_fs - fs) > 0.5:
                st.warning(
                    f"Pakette örnekleme frekansı {pkt_fs:g} Hz; "
                    f"yukarıdaki değer {fs:g} Hz. "
                    "Doğru ölçüm için eşitleyin."
                )

        except (TypeError, ValueError):
            pass

    st.session_state.last_fetch_epoch = time.time()


def _settings_column(cfg: dict) -> bool:
    """Bağlantı ve ölçüm ayarlarını gösterir."""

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
    """Analiz sayfasını oluşturur."""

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
            and time.time() - last > STALE_DATA_SECONDS
        ):
            st.warning(
                f"Son canlı veri {int(time.time() - last)} saniye önce alındı."
            )

    samples = moving_average(
        np.asarray(st.session_state.stream_buffer, dtype=float),
        fs,
        cfg["smooth"]
    )

    metrics = analyze_ecg_signal(samples, fs)
    reco = recommend(metrics)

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

        if samples.size:

            seg = samples[-int(PLOT_SECONDS * fs):]

            fig = go.Figure(
                go.Scatter(
                    x=np.arange(len(seg)) / fs,
                    y=seg,
                    mode="lines",
                    line={"color": "#d5dae1", "width": 1.6}
                )
            )

            fig.update_layout(
                height=320,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="#0b0c0e",
                plot_bgcolor="#121417",
                font_color="#e5e7eb",
                xaxis_title=f"Zaman (s) — son {PLOT_SECONDS} sn",
                yaxis_title="ADC / genlik"
            )

            st.plotly_chart(fig, use_container_width=True)

            st.caption(
                f"Analiz penceresi: {len(samples) / fs:.0f} sn "
                "(HRV için ≥ 60 sn gerekir)"
            )

        else:

            st.info(
                "Henüz EKG örneği yok. ESP32 verisi gönderin veya "
                "mevcut test sinyali modunu açın."
            )

        if metrics["is_valid"]:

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

        else:

            st.warning(f'Geçersiz ölçüm: {metrics["quality"]}')

        st.caption(metrics["measurement_note"])

        # ZETA DEĞERLENDİRMESİ
        # Bu bölümün mevcut işleyişi korunmuştur.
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

        # DUYGU DURUMU KÜRESİ
        # HTML kodunu Markdown metni olarak basmak yerine
        # Streamlit HTML bileşeninde görüntüler.
        emotion_html = render_emotion_visual(
            reco,
            analysis_context.get("emotion")
        )

        components.html(
            emotion_html,
            height=760,
            scrolling=False
        )

        # ÖLÇÜMÜ BİTİRME VE KAYDETME
        label = (
            f"{tr_accusative(cfg['record_name'])} "
            "bitir ve sonraki veriye geç"
        )

        if st.button(
            label,
            disabled=samples.size == 0,
            type="primary",
            key="finish_btn"
        ):

            ok, msg = finish_measurement(cfg, uid, metrics)

            (st.success if ok else st.warning)(msg)

            if ok:
                st.rerun()

    if cfg["auto_sync"] and not cfg["test_mode"]:

        time.sleep(int(cfg["poll_interval"]))
        st.rerun()
