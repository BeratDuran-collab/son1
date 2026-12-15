from __future__ import annotations
import io, json
import pandas as pd
import streamlit as st
from ecg_processing import parse_samples, analyze_ecg_signal
from recommendations import recommend
from emotion_classifier import classify_emotion
from zeta_context import build_analysis_context


def render_file_analysis():
    st.subheader("EKG dosyası yükle ve analiz et")
    upload = st.file_uploader("CSV, TXT veya JSON dosyası", type=["csv", "txt", "json"])
    if not upload:
        st.caption("Dosya yalnızca bu oturumda işlenir; otomatik olarak herkese açık paylaşılmaz.")
        return
    fs = st.number_input("Örnekleme frekansı (Hz)", min_value=20.0, max_value=2000.0, value=100.0, step=10.0)
    try:
        raw = upload.getvalue()
        name = upload.name.lower()
        if name.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw), sep=None, engine="python")
            numeric = [c for c in df.columns if pd.to_numeric(df[c], errors="coerce").notna().any()]
            if not numeric:
                st.error("CSV içinde sayısal sinyal sütunu bulunamadı.")
                return
            col = st.selectbox("EKG sinyal sütunu", numeric)
            samples = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
        elif name.endswith(".json"):
            obj = json.loads(raw.decode("utf-8-sig"))
            samples = parse_samples(obj.get("samples", obj.get("ecg", [])) if isinstance(obj, dict) else obj)
            if isinstance(obj, dict) and obj.get("fs"):
                st.caption(f"Dosyada örnekleme frekansı {obj['fs']} Hz olarak belirtilmiş; yukarıdaki değeri buna göre ayarlayın.")
        else:
            text = raw.decode("utf-8-sig", errors="ignore")
            samples = parse_samples(text.replace("\r", "\n"))
        if samples.size == 0:
            st.error("Dosyadan okunabilir EKG örneği çıkarılamadı.")
            return
        result = analyze_ecg_signal(samples, float(fs))
        reco = recommend(result)
        analysis_context = {
            "source": "Dosyadan EKG analizi",
            "signal_status": "Dosya içe aktarıldı",
            "timestamp": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
            "is_valid": bool(result.get("is_valid")),
            "hrv_valid": bool(result.get("hrv_valid")),
            "bpm": result.get("bpm"),
            "sdnn_ms": result.get("sdnn_ms"),
            "rmssd_ms": result.get("rmssd_ms"),
            "duration_s": result.get("duration_s"),
            "quality": result.get("quality"),
            "measurement_note": result.get("measurement_note"),
            "recommendation_key": reco.key if reco else None,
            "recommendation": reco.label if reco else None,
            "recommended_hz": reco.hz if reco else None,
            "synthetic": False,
        }
        analysis_context["emotion"] = classify_emotion(analysis_context)
        st.session_state["zeta_active_analysis"] = analysis_context
        st.session_state["zeta_analysis_context"] = build_analysis_context(analysis_context)
        st.write(f"Örnek sayısı: {len(samples)} · Süre: {len(samples)/fs:.1f} saniye")
        if result["is_valid"]:
            a, b, c = st.columns(3)
            a.metric("BPM", f'{result["bpm"]:.1f}')
            b.metric("SDNN", f'{result["sdnn_ms"]:.1f} ms' if result["sdnn_ms"] is not None else "Raporlanmadı")
            c.metric("RMSSD", f'{result["rmssd_ms"]:.1f} ms' if result["rmssd_ms"] is not None else "Raporlanmadı")
            (st.success if result.get("hrv_valid") else st.info)(result["quality"])
        else:
            st.warning(f'Geçersiz / yetersiz ölçüm: {result["quality"]}')
        st.caption(result["measurement_note"])
        emotion = analysis_context["emotion"]
        if emotion.get("label"):
            st.info(f"Duygu/fizyolojik sınıflandırma: **{emotion['label']}** · yöntem: {emotion['method']} · "
                    f"güven: {emotion['confidence'] if emotion['confidence'] is not None else 'raporlanmıyor'}")
        else:
            st.info(f"Duygu sınıflandırması: {emotion['note']}")
        st.line_chart(pd.Series(samples[: int(fs * 15)], name="EKG (ilk 15 sn)"))
    except Exception as exc:
        st.error(f"Dosya okunamadı veya biçimi desteklenmiyor: {type(exc).__name__}: {exc}")
