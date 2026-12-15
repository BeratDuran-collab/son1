"""Görsel uyaran deneyi: kodlanmış katılımcı, canlı EKG ve aşama bazlı oturum kaydı."""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import ui_state
from config import DEFAULT_GROUP_ID
from database import (fetch_group_packets, load_experiment_sessions, save_experiment_session,
                      save_subject_records)
from ecg_processing import analyze_ecg_signal, parse_samples
from emotion_classifier import classify_emotion
from recommendations import recommend
from zeta_context import build_analysis_context
from test_signal import SCENARIOS as TEST_SCENARIOS, generate as generate_test_signal

ROOT = Path(__file__).resolve().parents[1]
PARTICIPANTS = [f"P{i:02d}" for i in range(1, 31)]
STAGES = {
    "Dinlenme / Baseline": {
        "image": "baseline.svg",
        "label": "Kontrol koşulu: nötr ekran. Katılımcı rahat ve hareketsiz oturur.",
        "stimulus": "Nötr kontrol",
    },
    "Sakin doğa": {
        "image": "calm_nature.svg",
        "label": "Sakin doğa temalı görsel uyaran.",
        "stimulus": "Sakin doğa",
    },
    "Odak / görev": {
        "image": "focus_task.svg",
        "label": "Dikkat ve odak gerektiren görsel uyaran.",
        "stimulus": "Odak görevi",
    },
    "Yüksek tempo": {
        "image": "high_tempo.svg",
        "label": "Hareketli ve yoğun görsel uyaran.",
        "stimulus": "Yüksek tempo",
    },
}


def _empty_run() -> dict:
    return {"running": False, "samples": [], "last_seq": None, "started_at": None,
            "ends_at": None, "participant": None, "stage": None, "fs": 250.0,
            "group_id": DEFAULT_GROUP_ID, "connection": "Bekleniyor", "synthetic": False}


def _capture(run: dict, uid: str, token: str) -> None:
    if run.get("synthetic"):
        elapsed = max(0.0, min(float(run.get("duration_s", 60)), time.time() - float(run.get("started_at") or time.time())))
        target_count = min(len(run.get("_synthetic_trace", [])), int(elapsed * float(run.get("fs", 250.0))))
        existing_count = len(run.get("samples", []))
        if target_count > existing_count:
            run["samples"].extend(run["_synthetic_trace"][existing_count:target_count])
        run["connection"] = "DEMO / sentetik EKG simülasyonu"
        return

    packets, status, live = fetch_group_packets(
        run["group_id"], uid, token, after_seq=run.get("last_seq"), timeout=5.0,
        max_packets=200,
    )
    run["connection"] = status
    if not live:
        return
    for packet in packets:
        if not isinstance(packet, dict):
            continue
        try:
            packet_time = float(packet.get("timestamp") or 0)
            if packet_time and packet_time < float(run.get("started_at") or 0):
                try:
                    run["last_seq"] = int(float(packet.get("seq", packet_time)))
                except (TypeError, ValueError):
                    pass
                continue
        except (TypeError, ValueError):
            pass
        values = parse_samples(packet.get("samples"))
        if values.size == 0:
            continue
        try:
            packet_fs = float(packet.get("fs") or 0)
            if 20 <= packet_fs <= 2000 and abs(packet_fs - float(run["fs"])) > 0.5:
                run["fs"] = packet_fs
                run["sampling_note"] = f"Cihaz paketindeki gerçek örnekleme hızı {packet_fs:g} Hz olarak kullanılıyor."
        except (TypeError, ValueError):
            pass
        sequence = packet.get("seq", packet.get("timestamp"))
        if sequence is None:
            sequence = (str(packet.get("timestamp", "")), int(values.size), float(values[-1]))
        if str(sequence) == str(run.get("last_seq")):
            continue
        # Keep the entire requested experiment (up to 180 s); the regular analysis
        # screen has its own rolling buffer, but an experiment is a permanent raw record.
        max_samples = int(max(60, min(180, float(run.get("duration_s", 60)))) * float(run["fs"]))
        run["samples"] = (run.get("samples", []) + values.tolist())[-max_samples:]
        try:
            run["last_seq"] = int(float(sequence))
        except (TypeError, ValueError):
            run["last_seq"] = sequence
        run["connection"] = "ESP32 / Firebase canlı akış"


def _publish_zeta_context(run: dict, uid: str) -> None:
    """Publish only derived live metrics to Zeta; never pass raw ECG samples to the chat model."""
    fs = float(run.get("fs", 250.0))
    window = np.asarray(run.get("samples", [])[-int(90 * fs):], dtype=float)
    metrics = analyze_ecg_signal(window, fs)
    reco = recommend(metrics) if metrics.get("is_valid") else None
    active = {
        "source": "Sentetik DEMO sinyali" if run.get("synthetic") else "ESP32 / Firebase canlı deney akışı",
        "signal_status": run.get("connection", "Bekleniyor"),
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "user_uid": uid,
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
        "synthetic": bool(run.get("synthetic", False)),
    }
    active["emotion"] = classify_emotion(active)
    st.session_state["zeta_active_analysis"] = active
    st.session_state["zeta_analysis_context"] = build_analysis_context(active)


def _stage_image(stage: str) -> None:
    spec = STAGES[stage]
    image_path = ROOT / "assets" / "stimuli" / spec["image"]
    if image_path.is_file():
        st.image(str(image_path), use_container_width=True)
    else:
        st.info(spec["label"])


def _complete_run(run: dict) -> dict:
    samples = np.asarray(run.get("samples", []), dtype=float)
    fs = float(run.get("fs", 250.0))
    metrics = analyze_ecg_signal(samples, fs)
    reco = recommend(metrics) if metrics.get("is_valid") else None
    session_id = uuid.uuid4().hex
    return {
        "session_id": session_id,
        "participant_code": run.get("participant", "P01"),
        "stage": run.get("stage", "Dinlenme / Baseline"),
        "stimulus": STAGES.get(run.get("stage"), STAGES["Dinlenme / Baseline"])["stimulus"],
        "started_at": datetime.fromtimestamp(float(run.get("started_at") or time.time()), timezone.utc).isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "sampling_rate_hz": fs,
        "duration_seconds": round(len(samples) / fs, 2) if fs else 0,
        "sample_count": int(len(samples)),
        "samples": [round(float(x), 4) for x in samples],
        "metrics": {
            "is_valid": bool(metrics.get("is_valid")),
            "hrv_valid": bool(metrics.get("hrv_valid")),
            "bpm": metrics.get("bpm"),
            "sdnn_ms": metrics.get("sdnn_ms"),
            "rmssd_ms": metrics.get("rmssd_ms"),
            "quality": str(metrics.get("quality", "")),
            "measurement_note": str(metrics.get("measurement_note", "")),
            "rr_count": int(metrics.get("rr_count", 0)),
            "artifact_ratio": metrics.get("artifact_ratio"),
        },
        "recommendation": ({"label": reco.label, "hz": reco.hz, "basis": reco.basis} if reco else None),
        "self_report": {},
        "synthetic": bool(run.get("synthetic", False)),
    }


def _summary_record(completed: dict, self_report: dict, seq: int) -> dict:
    m = completed["metrics"]
    rec = completed.get("recommendation") or {}
    return {
        "Sıra": seq,
        "Grup Adı": completed["participant_code"],
        "Katılımcı Kodu": completed["participant_code"],
        "Uyaran": completed["stimulus"],
        "Deney Aşaması": completed["stage"],
        "Ölçüm Geçerliliği": "Geçerli" if m["is_valid"] else "Geçersiz",
        "BPM": m.get("bpm"),
        "SDNN (ms)": m.get("sdnn_ms"),
        "RMSSD (ms)": m.get("rmssd_ms"),
        "Öznel Duygu": self_report.get("emotion"),
        "Duygu Değeri (1-9)": self_report.get("valence"),
        "Uyarılma (1-9)": self_report.get("arousal"),
        "Durum Etiketi": rec.get("label"),
        "Önerilen Frekans (Hz)": rec.get("hz"),
        "Sinyal Kalitesi": m.get("quality"),
        "Örnek Sayısı": completed["sample_count"],
        "Kayıt Süresi (sn)": completed["duration_seconds"],
        "Kayıt Zamanı": completed["completed_at"],
        "Oturum ID": completed["session_id"],
        "Sentetik": bool(completed.get("synthetic", False)),
        "Bilimsel Not": m.get("measurement_note", ""),
    }


def render(cfg: dict, user: dict) -> None:
    st.markdown("## Görsel Uyaran Deneyi")
    st.caption("Katılımcı kodları P01–P30 ile oturumları ayrı ayrı kaydedin. Gerçek katılımcı verisi için kurum/veli onayı, bilgilendirilmiş gönüllü katılım ve veri koruma izinleri ayrıca alınmalıdır.")

    run = st.session_state.setdefault("experiment_run", _empty_run())
    completed = st.session_state.get("experiment_completed")

    if run.get("running"):
        _capture(run, user["uid"], st.session_state.auth_token)
        _publish_zeta_context(run, user["uid"])
        elapsed = max(0.0, time.time() - float(run.get("started_at") or time.time()))
        remaining = max(0, int(float(run.get("ends_at") or time.time()) - time.time()))
        st.markdown(f"### {run['participant']} · {run['stage']}")
        if run.get("synthetic"):
            st.warning("DEMO SİMÜLASYONU: Bu sinyal sentetiktir; katılımcı ölçümü veya gerçek ESP32 verisi değildir.")
        _stage_image(run["stage"])
        st.progress(min(1.0, elapsed / max(1, float(run["duration_s"]))))
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("Kalan süre", f"{remaining} sn")
        col_b.metric("Toplanan örnek", f"{len(run['samples']):,}")
        col_c.metric("Bağlantı", "CANLI" if run["connection"] == "ESP32 / Firebase canlı akış" else "BEKLENİYOR")
        st.caption(run["connection"])
        if run.get("sampling_note"):
            st.caption(run["sampling_note"])
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Ölçümü şimdi bitir", type="primary", use_container_width=True):
                run["running"] = False
                st.session_state.experiment_completed = _complete_run(run)
                st.rerun()
        with c2:
            if st.button("Oturumu iptal et", use_container_width=True):
                st.session_state.experiment_run = _empty_run()
                st.rerun()
        if time.time() >= float(run.get("ends_at") or time.time()):
            run["running"] = False
            st.session_state.experiment_completed = _complete_run(run)
            st.rerun()
        time.sleep(max(1, min(3, int(cfg.get("poll_interval", 2)))))
        st.rerun()
        return

    if completed:
        st.markdown(f"### Oturum tamamlandı · {completed['participant_code']} / {completed['stage']}")
        if completed.get("synthetic"):
            st.warning("Bu oturum sentetik DEMO verisidir. Bilimsel/katılımcı sonucu olarak kullanmayın.")
        metrics = completed["metrics"]
        a, b, c = st.columns(3)
        a.metric("BPM", f"{metrics['bpm']:.1f}" if metrics.get("bpm") is not None else "Hesaplanamadı")
        b.metric("RMSSD", f"{metrics['rmssd_ms']:.1f} ms" if metrics.get("rmssd_ms") is not None else "Yetersiz süre/veri")
        c.metric("Örnek sayısı", f"{completed['sample_count']:,}")
        if not metrics["is_valid"]:
            st.warning(f"Sinyal kalite kontrolü: {metrics['quality']}. Oturumu yine de geçersiz veri olarak kaydedebilir ve tekrar edebilirsiniz.")
        elif not metrics["hrv_valid"]:
            st.info("BPM tahmini üretildi; bu kayıt için HRV raporlaması yeterli süre/kaliteye ulaşmadı.")
        raw_frame = pd.DataFrame({"sample_index": np.arange(completed["sample_count"]),
                                  "time_seconds": np.arange(completed["sample_count"]) / completed["sampling_rate_hz"],
                                  "ecg_adc": completed["samples"]})
        st.download_button("Ham EKG örneklerini CSV indir", raw_frame.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"{completed['participant_code']}_{completed['session_id'][:8]}.csv",
                           mime="text/csv")
        with st.form("experiment_self_report"):
            emotion = st.selectbox("Katılımcının öznel duygu bildirimi", ["Belirtilmedi", "Sakin", "Mutlu", "Üzgün", "Kaygılı", "Heyecanlı", "Gergin", "Nötr", "Diğer"])
            valence = st.slider("Duygu değeri · olumsuz (1) – olumlu (9)", 1, 9, 5)
            arousal = st.slider("Uyarılma · düşük (1) – yüksek (9)", 1, 9, 5)
            submitted = st.form_submit_button("Oturumu ve verileri kaydet", type="primary", use_container_width=True)
        if submitted:
            self_report = {"emotion": emotion, "valence": int(valence), "arousal": int(arousal)}
            completed["self_report"] = self_report
            summary = completed.get("summary_record")
            if summary is None:
                seq = int(st.session_state.get("record_seq", 1))
                completed["summary_seq"] = seq
                st.session_state.record_seq = seq + 1
            else:
                seq = int(completed.get("summary_seq", st.session_state.get("record_seq", 1)))
            summary = _summary_record(completed, self_report, seq)
            completed["summary_record"] = summary
            records = st.session_state.setdefault("subject_records", [])
            existing_index = next((i for i, row in enumerate(records)
                                   if isinstance(row, dict) and row.get("Oturum ID") == completed["session_id"]), None)
            if existing_index is None:
                records.append(summary)
            else:
                records[existing_index] = summary
            try:
                save_subject_records(user["uid"], st.session_state.subject_records, st.session_state.auth_token)
                completed["summary_saved"] = True
            except Exception as exc:
                st.error(f"Özet raporu kaydedilemedi. Aynı oturumdan yeniden deneyin: {exc}")
            try:
                save_experiment_session(user["uid"], completed["session_id"], completed, st.session_state.auth_token)
                completed["raw_saved"] = True
            except Exception as exc:
                st.error(f"Ham EKG oturumu buluta kaydedilemedi. Aynı oturumdan yeniden deneyin: {exc}")
            if completed.get("summary_saved") and completed.get("raw_saved"):
                st.success("Oturum özeti ve ham EKG verisi hesabınıza kaydedildi.")
                st.session_state.experiment_completed = None
                st.session_state.experiment_run = _empty_run()
                st.rerun()
        return

    left, right = st.columns([1, 1.2])
    with left:
        participant = st.selectbox("Katılımcı kodu", PARTICIPANTS, key="experiment_participant")
        stage = st.selectbox("Deney koşulu", list(STAGES), key="experiment_stage")
        duration = st.slider("Ölçüm süresi (saniye)", 60, 180, 60, 15, key="experiment_duration")
        group_id = st.text_input("ESP32 cihaz / grup kodu", value=cfg.get("group_id", DEFAULT_GROUP_ID), key="experiment_group")
        group_id = ui_state.clean_group_id(group_id)
        simulation = st.checkbox("Simülasyon modu (yalnızca demo; sentetik EKG üretir)", key="experiment_simulation")
        scenario = st.selectbox("Demo senaryosu", list(TEST_SCENARIOS), disabled=not simulation, key="experiment_demo_scenario")
        acknowledged = st.checkbox("Gerekli kurum/veli izinleri ve katılımcı bilgilendirmesi tamamlandı; kodlanmış veri kullanılacak.", key="experiment_consent_ack", disabled=simulation)
        if simulation:
            st.info("Simülasyon gerçek sensör/katılımcı verisi değildir. Demo oturumları DEMO kodu ve Sentetik etiketiyle ayrılır.")
        else:
            st.caption("Bu uygulama yalnızca deney akışını ve veri kaydını destekler. Bu onay kutusu etik kurul, MEB, veli/vasi veya okul izninin yerine geçmez.")
        if st.button("Ölçümü başlat", type="primary", use_container_width=True, disabled=(not acknowledged and not simulation)):
            fs_value = float(cfg.get("fs", 250.0))
            run_data = {
                **_empty_run(), "running": True, "participant": ("DEMO" if simulation else participant), "stage": stage,
                "started_at": time.time(), "ends_at": time.time() + int(duration),
                "duration_s": int(duration), "fs": fs_value, "group_id": group_id,
                "synthetic": bool(simulation),
            }
            if simulation:
                run_data["_synthetic_trace"] = generate_test_signal(
                    scenario, fs_value, float(duration), seed=int(uuid.uuid4().hex[:8], 16),
                ).tolist()
            st.session_state.experiment_run = run_data
            st.session_state.experiment_completed = None
            st.rerun()
    with right:
        _stage_image(stage)
        st.markdown(f"**{stage}**  \n{STAGES[stage]['label']}")
        st.info("Deney sırasında katılımcı rahat oturmalı, elektrot teması sabit kalmalı ve her koşulda aynı ölçüm süresi uygulanmalıdır.")

    st.divider()
    st.markdown("### Kaydedilmiş deney oturumları")
    if st.button("Oturum geçmişini yenile", key="refresh_experiment_history") or "experiment_history" not in st.session_state:
        try:
            st.session_state.experiment_history = load_experiment_sessions(user["uid"], st.session_state.auth_token)
            st.session_state.experiment_history_error = ""
        except Exception as exc:
            st.session_state.experiment_history = []
            st.session_state.experiment_history_error = str(exc)
    if st.session_state.get("experiment_history_error"):
        st.caption("Oturum geçmişi alınamadı: " + st.session_state.experiment_history_error)
    history = st.session_state.get("experiment_history", [])
    if history:
        rows = [{"Katılımcı": row.get("participant_code"), "Koşul": row.get("stage"),
                 "Süre (sn)": row.get("duration_seconds"), "Örnek": row.get("sample_count"),
                 "BPM": (row.get("metrics") or {}).get("bpm"),
                 "RMSSD": (row.get("metrics") or {}).get("rmssd_ms"),
                 "Tarih": row.get("completed_at")} for row in history]
        st.dataframe(pd.DataFrame(rows).sort_values("Tarih", ascending=False), use_container_width=True, hide_index=True)
    else:
        st.caption("Henüz kaydedilmiş deney oturumu yok.")
