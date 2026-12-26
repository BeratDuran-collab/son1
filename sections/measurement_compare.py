"""İki kayıtlı ölçümü metrik ve EKG dalga formu açısından karşılaştırır."""
from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _label(index: int, record: dict) -> str:
    name = str(record.get("Grup Adı") or f"Ölçüm {index + 1}")
    timestamp = str(record.get("Kayıt Zamanı") or "Tarih belirtilmedi")
    bpm = _number(record.get("BPM"))
    bpm_text = f" · {bpm:.1f} BPM" if bpm is not None else ""
    return f"#{record.get('Sıra', index + 1)} {name} · {timestamp}{bpm_text}"


def _signal(record: dict) -> tuple[np.ndarray, float]:
    try:
        values = np.asarray(record.get("EKG Örnekleri", []), dtype=float).reshape(-1)
    except (TypeError, ValueError):
        return np.asarray([], dtype=float), 0.0
    values = values[np.isfinite(values)]
    fs = _number(record.get("EKG Örnekleme Hz")) or 0.0
    return values, fs


def _metric_delta(label: str, a: dict, b: dict, key: str, unit: str = "") -> None:
    value_a = _number(a.get(key))
    value_b = _number(b.get(key))
    if value_a is None or value_b is None:
        st.metric(label, "—", help="İki kaydın da geçerli metrik değeri bulunmalı.")
        return
    difference = value_b - value_a
    st.metric(label, f"{value_b:.1f}{unit}", delta=f"{difference:+.1f}{unit}", help="Delta = B ölçümü − A ölçümü")


def render() -> None:
    st.markdown("## Ölçüm Karşılaştırma Laboratuvarı")
    st.caption("Aynı katılımcının farklı zamanlardaki ölçümlerini karşılaştırın; değişimi metrik ve dalga formu üzerinden inceleyin.")

    all_records = st.session_state.get("subject_records", [])
    all_records = [r for r in all_records if isinstance(r, dict) and _number(r.get("BPM")) is not None]
    if len(all_records) < 2:
        st.info("Karşılaştırma için en az iki geçerli ölçüm gerekiyor. Yeni ölçümleri Analiz sayfasından kaydedebilirsiniz.")
        return

    group_names = sorted({str(r.get("Grup Adı") or "Adlandırılmamış") for r in all_records})
    selected_group = st.selectbox("Karşılaştırılacak katılımcı / grup", group_names, key="compare_group")
    records = [r for r in all_records if str(r.get("Grup Adı") or "Adlandırılmamış") == selected_group]
    if len(records) < 2:
        st.info(f"{selected_group} için en az iki geçerli ölçüm gerekiyor. Başka bir gruptan kayıt seçebilir veya yeni ölçüm alabilirsiniz.")
        return

    options = list(range(len(records)))
    default_a = st.session_state.get("compare_record_a", options[0])
    if default_a not in options:
        default_a = options[0]
    default_b = st.session_state.get("compare_record_b", options[-1])
    if default_b not in options or default_b == default_a:
        default_b = next((i for i in options if i != default_a), options[-1])

    left, right = st.columns(2)
    with left:
        index_a = st.selectbox("A ölçümü · Referans", options, index=options.index(default_a), format_func=lambda i: _label(i, records[i]), key="compare_record_a")
    with right:
        other_options = [i for i in options if i != index_a]
        if st.session_state.get("compare_record_b") not in other_options:
            st.session_state["compare_record_b"] = other_options[-1]
        index_b = st.selectbox("B ölçümü · Karşılaştırılan", other_options, format_func=lambda i: _label(i, records[i]), key="compare_record_b")

    record_a = records[index_a]
    record_b = records[index_b]

    st.markdown("### B ölçümündeki değişim")
    col1, col2, col3 = st.columns(3)
    with col1:
        _metric_delta("BPM", record_a, record_b, "BPM")
    with col2:
        _metric_delta("SDNN", record_a, record_b, "SDNN (ms)", " ms")
    with col3:
        _metric_delta("RMSSD", record_a, record_b, "RMSSD (ms)", " ms")

    quality_a = str(record_a.get("Sinyal Kalitesi") or "Belirtilmedi")
    quality_b = str(record_b.get("Sinyal Kalitesi") or "Belirtilmedi")
    qa, qb = st.columns(2)
    with qa:
        st.markdown("**A · Sinyal kalitesi**")
        st.caption(quality_a)
    with qb:
        st.markdown("**B · Sinyal kalitesi**")
        st.caption(quality_b)

    signal_a, fs_a = _signal(record_a)
    signal_b, fs_b = _signal(record_b)
    st.markdown("### EKG dalga formları")
    if signal_a.size and signal_b.size and fs_a > 0 and fs_b > 0:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=np.arange(signal_a.size, dtype=float) / fs_a,
            y=signal_a,
            mode="lines",
            name="A · Referans",
            line={"color": "#9ba7b6", "width": 1.45},
        ))
        fig.add_trace(go.Scatter(
            x=np.arange(signal_b.size, dtype=float) / fs_b,
            y=signal_b,
            mode="lines",
            name="B · Karşılaştırılan",
            line={"color": "#e4e9ef", "width": 1.65},
        ))
        fig.update_layout(
            height=410,
            margin={"l": 12, "r": 12, "t": 20, "b": 16},
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#0d1014",
            font={"color": "#dce2e9", "family": "Manrope, Arial, sans-serif"},
            xaxis_title="Kayıt içindeki zaman (s)",
            yaxis_title="EKG genliği / ADC",
            hovermode="x unified",
            legend={"orientation": "h", "y": 1.08, "x": 0},
            xaxis={"gridcolor": "rgba(160,175,195,.13)", "zerolinecolor": "rgba(160,175,195,.25)"},
            yaxis={"gridcolor": "#29313b", "zerolinecolor": "#46515f"},
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": True, "responsive": True})
    elif not signal_a.size or not signal_b.size:
        st.info("Seçilen kayıtlardan en az birinde EKG dalga örneği saklanmamış. Metrik karşılaştırması kullanılabilir; dalga karşılaştırması için yeni kayıt alın.")
    else:
        st.info("EKG dalga örnekleme frekansı eksik; dalga grafiği çizilemedi.")

    session_a = record_a.get("Frekans Deney Oturum ID")
    session_b = record_b.get("Frekans Deney Oturum ID")
    phase_a = record_a.get("Deney Aşaması")
    phase_b = record_b.get("Deney Aşaması")
    if session_a and session_a == session_b and {phase_a, phase_b} == {"Öncesi", "Sonrası"}:
        st.success(
            f"Bu iki kayıt aynı frekans deney oturumuna ait: "
            f"{record_a.get('Frekans Deney Kategorisi')} · "
            f"{record_a.get('Deneysel Frekans (Hz)')} Hz. "
            "Öncesi/sonrası karşılaştırması aynı oturum etiketiyle yapılmış."
        )
    else:
        st.caption("Bilimsel karşılaştırma için ölçümlerin benzer koşullarda alınması; dinlenme, hareket, uyaran ve kayıt süresinin not edilmesi önemlidir.")

    st.markdown("### Kayıt bilgileri")
    info_a, info_b = st.columns(2)
    with info_a:
        st.markdown("**A · Referans**")
        st.write(f"{record_a.get('Grup Adı', '—')} · {record_a.get('Kayıt Zamanı', '—')}")
        st.caption(f"Uyaran: {record_a.get('Uyaran', '—')} · Sentetik: {'Evet' if record_a.get('Sentetik') else 'Hayır'}")
    with info_b:
        st.markdown("**B · Karşılaştırılan**")
        st.write(f"{record_b.get('Grup Adı', '—')} · {record_b.get('Kayıt Zamanı', '—')}")
        st.caption(f"Uyaran: {record_b.get('Uyaran', '—')} · Sentetik: {'Evet' if record_b.get('Sentetik') else 'Hayır'}")

    st.caption("Not: BPM, SDNN ve RMSSD değişimleri tek başına duygu değişimini veya bir ses frekansının etkisini kanıtlamaz. Ölçüm koşulları ve sinyal kalitesi birlikte değerlendirilmelidir.")
