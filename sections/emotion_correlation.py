"""Katılımcı öz bildirimi ile EKG metriklerinin betimsel ilişkisini gösterir."""
from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def render() -> None:
    st.markdown("## Duygu – EKG İlişki Haritası")
    st.caption("Katılımcının kendi duygu bildirimi ile aynı ölçümde elde edilen fizyolojik değerleri birlikte inceleyin.")

    all_records = st.session_state.get("subject_records", [])
    records = []
    for row in all_records:
        if not isinstance(row, dict):
            continue
        label = str(row.get("Duygu Kategorisi") or "").strip()
        if not label or row.get("Ölçüm Geçerliliği") != "Geçerli":
            continue
        item = {
            "Grup Adı": str(row.get("Grup Adı") or "Adlandırılmamış"),
            "Duygu kategorisi": label,
            "BPM": _number(row.get("BPM")),
            "SDNN (ms)": _number(row.get("SDNN (ms)")),
            "RMSSD (ms)": _number(row.get("RMSSD (ms)")),
            "Kayıt zamanı": row.get("Kayıt Zamanı", "—"),
            "Katılımcı bildirimi": row.get("Katılımcı Duygu Bildirimi", ""),
            "Uyaran": row.get("Uyaran", "—"),
            "Sentetik": bool(row.get("Sentetik", False)),
        }
        records.append(item)

    if not records:
        st.info("Henüz duygu bildirimiyle eşleştirilmiş geçerli ölçüm yok. Analiz sayfasında duygu bildirimi değerlendirin ve ölçümü tamamlayın. Daha önce kaydedilmiş, duygu etiketi içermeyen kayıtlar burada geriye dönük sınıflandırılmaz.")
        return

    group_options = ["Tüm gruplar"] + sorted({str(r.get("Grup Adı") or "Adlandırılmamış") for r in all_records if isinstance(r, dict)})
    selected_group = st.selectbox("Araştırma kapsamı · Katılımcı / grup", group_options, key="emotion_map_group")
    source_filter = st.selectbox("Veri kaynağı", ["Tüm kayıtlar", "Yalnızca gerçek sensör", "Yalnızca sentetik test"], key="emotion_map_source")
    filtered = records
    if selected_group != "Tüm gruplar":
        filtered = [r for r in filtered if str(r.get("Grup Adı") or "Adlandırılmamış") == selected_group]
    if source_filter == "Yalnızca gerçek sensör":
        filtered = [r for r in filtered if not r["Sentetik"]]
    elif source_filter == "Yalnızca sentetik test":
        filtered = [r for r in filtered if r["Sentetik"]]
    if not filtered:
        st.info("Seçilen filtrelerle eşleşen ölçüm bulunamadı.")
        return

    df = pd.DataFrame(filtered)
    real_df = df[~df["Sentetik"]].copy()
    st.markdown('<div class="sn-research-kicker">SELF-REPORTED EMOTION · ECG METRICS</div>', unsafe_allow_html=True)

    total = len(df)
    categories = int(df["Duygu kategorisi"].nunique())
    real_count = len(real_df)
    c1, c2, c3 = st.columns(3)
    c1.metric("Etiketli ölçüm", total)
    c2.metric("Duygu kategorisi", categories)
    c3.metric("Gerçek sensör kaydı", real_count)

    if df["Sentetik"].any():
        st.warning("Grafiklerde sentetik test kayıtları da bulunuyor. Araştırma bulgularını değerlendirirken sentetik kayıtları gerçek sensör ölçümlerinden ayrı tutun.")

    st.markdown("### Duygu kategorilerinin dağılımı")
    counts = df.groupby("Duygu kategorisi", dropna=False).size().sort_values(ascending=False)
    count_fig = go.Figure(go.Bar(
        x=counts.index.tolist(),
        y=counts.values.tolist(),
        marker={"color": "#b9c2ce", "line": {"color": "#eef2f7", "width": 0.6}},
        hovertemplate="%{x}<br>%{y} ölçüm<extra></extra>",
    ))
    count_fig.update_layout(
        height=300,
        margin={"l": 12, "r": 12, "t": 12, "b": 70},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0d1014",
        font={"color": "#dce2e9", "family": "Manrope, Arial, sans-serif"},
        yaxis_title="Ölçüm sayısı",
        xaxis_title="Katılımcının bildirdiği duygu",
        xaxis={"gridcolor": "#29313b"},
        yaxis={"gridcolor": "#29313b", "rangemode": "tozero"},
    )
    st.plotly_chart(count_fig, use_container_width=True, config={"displayModeBar": False, "responsive": True})

    st.markdown("### Kategoriye göre EKG metrikleri")
    grouped = df.groupby("Duygu kategorisi", sort=False).agg(
        **{
            "Ölçüm sayısı": ("Duygu kategorisi", "size"),
            "Ortalama BPM": ("BPM", "mean"),
            "Ortalama SDNN (ms)": ("SDNN (ms)", "mean"),
            "Ortalama RMSSD (ms)": ("RMSSD (ms)", "mean"),
        }
    ).reset_index()
    st.dataframe(grouped.round(2), use_container_width=True, hide_index=True)

    metrics_to_chart = [
        ("BPM", "Ortalama BPM", "Ortalama BPM", "#dce3eb"),
        ("SDNN", "Ortalama SDNN (ms)", "Ortalama SDNN", "#aeb8c6"),
        ("RMSSD", "Ortalama RMSSD (ms)", "Ortalama RMSSD", "#8997a9"),
    ]
    cols = st.columns(3)
    for column, (title, field, axis_title, color) in zip(cols, metrics_to_chart):
        chart_data = grouped.dropna(subset=[field])
        with column:
            st.markdown(f"**{title}**")
            if chart_data.empty:
                st.caption("Yeterli veri yok.")
            else:
                mini = go.Figure(go.Bar(
                    x=chart_data["Duygu kategorisi"],
                    y=chart_data[field],
                    marker_color=color,
                    hovertemplate="%{x}<br>%{y:.2f}<extra></extra>",
                ))
                mini.update_layout(
                    height=260,
                    margin={"l": 8, "r": 8, "t": 8, "b": 64},
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#0d1014",
                    font={"color": "#dce2e9", "size": 10},
                    showlegend=False,
                    xaxis={"tickangle": -35, "gridcolor": "#29313b"},
                    yaxis={"title": axis_title, "gridcolor": "#29313b"},
                )
                st.plotly_chart(mini, use_container_width=True, config={"displayModeBar": False, "responsive": True})

    small_groups = grouped[grouped["Ölçüm sayısı"] < 3]
    if not small_groups.empty:
        small_names = ", ".join(small_groups["Duygu kategorisi"].astype(str).tolist())
        st.warning(f"Örnek sayısı 3'ün altında olan kategoriler: {small_names}. Bu kategoriler için ortalamalar yalnızca betimleyicidir; genelleme yapılmamalıdır.")

    st.markdown("### Kayıt düzeyinde ilişki")
    detail = df[["Duygu kategorisi", "BPM", "SDNN (ms)", "RMSSD (ms)", "Kayıt zamanı", "Uyaran", "Katılımcı bildirimi"]].copy()
    st.dataframe(detail, use_container_width=True, hide_index=True)

    st.caption("Bilimsel sınır: Duygu etiketi katılımcının öznel bildirimidir. BPM, SDNN ve RMSSD fizyolojik ölçümlerdir; bu grafikler ilişki/dağılımı betimler, nedensellik göstermez ve EKG tek başına duygu tespiti yapmaz.")
