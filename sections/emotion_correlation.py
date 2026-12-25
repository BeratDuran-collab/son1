
"""Katılımcı öz bildirimi ile EKG metriklerinin betimsel ilişkisini gösterir."""
from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


BG = "#0d1014"
GRID = "#29313b"
TEXT = "#dce2e9"
MUTED = "#929daa"
SILVER = "#c4ccd6"
ACCENT = "#9eabc0"
# Külçe altın görünümü: doygun sarı-altın, sıcak gölgeler ve parlak yansımalar.
GOLD = "#D99A00"
GOLD_LIGHT = "#FFF4B0"
GOLD_DARK = "#805000"
GOLD_PALETTE = ["#E7AD16", "#F4C542", "#D99A00", "#F0B82D", "#C88700"]


def _number(value: Any) -> float | None:
    """Sonlu ve geçerli sayısal değer döndürür."""
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    return number if math.isfinite(number) else None


def _text(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback

    try:
        result = str(value).strip()
    except Exception:
        return fallback

    return result if result else fallback


def _flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value

    if value is None:
        return False

    if isinstance(value, str):
        return value.strip().lower() in {
            "true", "1", "yes", "evet", "sentetik"
        }

    number = _number(value)
    return number == 1 if number is not None else False


def _records_from_session() -> list[dict]:
    """Session State içindeki kayıtları güvenli biçimde alır."""
    source = st.session_state.get("subject_records", [])

    if isinstance(source, dict):
        source = list(source.values())

    if not isinstance(source, (list, tuple)):
        return []

    return [row for row in source if isinstance(row, dict)]


def _extract_samples(value: Any) -> list[float]:
    """EKG örneklerini liste, NumPy dizisi, Firebase nesnesi veya JSON'dan alır."""
    if value is None:
        return []
    if hasattr(value, "tolist"):
        try:
            value = value.tolist()
        except Exception:
            return []
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            value = [part.strip() for part in raw.replace(";", ",").split(",") if part.strip()]
    if isinstance(value, dict):
        for key in ("EKG Örnekleri", "ekg_ornekleri", "ecg_samples", "raw_samples", "samples", "values", "data"):
            if key in value:
                return _extract_samples(value[key])
        try:
            ordered = sorted(value.items(), key=lambda item: int(item[0]))
            if ordered and all(str(k).isdigit() for k, _ in ordered):
                value = [v for _, v in ordered]
            else:
                return []
        except (TypeError, ValueError):
            return []
    if not isinstance(value, (list, tuple)):
        return []
    samples: list[float] = []
    for item in value:
        if isinstance(item, dict):
            item = item.get("value", item.get("sample", item.get("y")))
        number = _number(item)
        if number is not None:
            samples.append(number)
    return samples


def _sampling_rate(row: dict) -> float:
    """Kayıttaki örnekleme hızını bulur."""
    fs = _number(row.get("EKG Örnekleme Hz"))
    if fs is None or fs <= 0:
        fs = _number(row.get("Orijinal Örnekleme Hz"))
    if fs is None or fs <= 0:
        fs = _number(row.get("sampling_rate", row.get("fs")))

    if fs is None or fs <= 0:
        fs = 100.0

    return fs


def _make_figure_layout(
    fig: go.Figure,
    *,
    height: int = 320,
    horizontal: bool = False,
) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={
            "l": 16 if horizontal else 12,
            "r": 18,
            "t": 28,
            "b": 42 if horizontal else 72,
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=BG,
        font={
            "color": TEXT,
            "family": "Manrope, Arial, sans-serif",
            "size": 12,
        },
        showlegend=False,
        hoverlabel={
            "bgcolor": "#171c23",
            "bordercolor": "#657181",
            "font": {"color": TEXT},
        },
    )

    if horizontal:
        fig.update_xaxes(
            showgrid=True,
            gridcolor=GRID,
            zeroline=False,
            rangemode="tozero",
        )
        fig.update_yaxes(
            showgrid=False,
            automargin=True,
        )
    else:
        fig.update_xaxes(
            showgrid=False,
            tickangle=-15,
            automargin=True,
        )
        fig.update_yaxes(
            showgrid=True,
            gridcolor=GRID,
            zeroline=False,
            rangemode="tozero",
        )

    return fig


def _ecg_figure(
    samples: list[float],
    fs: float,
    change_start: int | None = None,
    change_end: int | None = None,
) -> go.Figure:
    """Seçilen kaydın gerçek EKG örneklerini zaman ekseninde çizer."""
    fs = fs if math.isfinite(fs) and fs > 0 else 100.0
    time_axis = [index / fs for index in range(len(samples))]
    fig = go.Figure()

    if (
        isinstance(change_start, int)
        and isinstance(change_end, int)
        and 0 <= change_start < change_end < len(samples)
    ):
        fig.add_vrect(
            x0=change_start / fs,
            x1=change_end / fs,
            fillcolor="rgba(80, 255, 120, 0.16)",
            line_width=0,
            layer="below",
        )
        fig.add_trace(go.Scatter(
            x=time_axis[change_start:change_end + 1],
            y=samples[change_start:change_end + 1],
            mode="lines",
            line={"color": "#7CFF8B", "width": 1.8},
            name="İşaretlenen değişim aralığı",
            hovertemplate="Zaman: %{x:.3f} sn<br>Örnek: %{y:.1f}<extra></extra>",
        ))

    fig.add_trace(go.Scatter(
        x=time_axis,
        y=samples,
        mode="lines",
        line={"color": "#c4ccd6", "width": 1.35},
        name="EKG",
        hovertemplate="Zaman: %{x:.3f} sn<br>Örnek değeri: %{y:.1f}<extra></extra>",
    ))
    fig.update_layout(
        height=390,
        margin={"l": 58, "r": 22, "t": 22, "b": 52},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=BG,
        font={"color": TEXT, "family": "Manrope, Arial, sans-serif", "size": 12},
        showlegend=False,
        hovermode="x unified",
        xaxis_title="Zaman (saniye)",
        yaxis_title="EKG örnek değeri (ADC)",
        hoverlabel={"bgcolor": "#171c23", "bordercolor": "#657181", "font": {"color": TEXT}},
    )
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=False, automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def _add_gold_reflections(fig: go.Figure, positions: list[int], values: list[float]) -> None:
    """Sütunların üzerinde külçe altın hissi veren ince, dikey ışık yansımaları."""
    for x, value in zip(positions, values):
        if not math.isfinite(float(value)) or value <= 0:
            continue
        # Ana parlak yansıma ve iki daha ince kenar parıltısı.
        fig.add_trace(go.Scatter(
            x=[x - 0.075, x - 0.075],
            y=[0, value],
            mode="lines",
            line={"color": "rgba(255,244,176,0.62)", "width": 2.2},
            hoverinfo="skip",
            showlegend=False,
        ))
        fig.add_trace(go.Scatter(
            x=[x + 0.025, x + 0.025],
            y=[0, value],
            mode="lines",
            line={"color": "rgba(255,255,220,0.48)", "width": 3.0},
            hoverinfo="skip",
            showlegend=False,
        ))
        fig.add_trace(go.Scatter(
            x=[x + 0.105, x + 0.105],
            y=[0, value],
            mode="lines",
            line={"color": "rgba(128,80,0,0.42)", "width": 1.5},
            hoverinfo="skip",
            showlegend=False,
        ))


def _category_count_chart(counts: pd.Series) -> go.Figure:
    labels = counts.index.astype(str).tolist()
    values = counts.astype(int).tolist()
    positions = list(range(len(labels)))
    colors = [GOLD_PALETTE[i % len(GOLD_PALETTE)] for i in positions]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=positions,
        y=values,
        width=0.38,
        marker={
            "color": colors,
            "cornerradius": "7px",
            "line": {"color": GOLD_LIGHT, "width": 1.35},
        },
        text=values,
        textposition="outside",
        textfont={"color": GOLD_LIGHT, "size": 11},
        cliponaxis=False,
        customdata=labels,
        hovertemplate="<b>%{customdata}</b><br>%{y} ölçüm<extra></extra>",
        showlegend=False,
    ))
    _add_gold_reflections(fig, positions, values)
    fig.update_layout(
        xaxis={"tickmode": "array", "tickvals": positions, "ticktext": labels},
        xaxis_title="Katılımcının bildirdiği duygu",
        yaxis_title="Ölçüm sayısı",
        bargap=0.48,
    )
    return _make_figure_layout(fig, height=320)


def _metric_chart(
    data: pd.DataFrame,
    field: str,
    title: str,
    color: str,
    unit: str,
) -> go.Figure | None:
    chart_data = data.dropna(subset=[field]).copy()
    if chart_data.empty:
        return None

    labels = chart_data["Duygu kategorisi"].astype(str).tolist()
    values = chart_data[field].astype(float).tolist()
    counts = chart_data["Ölçüm sayısı"].astype(int).tolist()
    positions = list(range(len(labels)))
    colors = [GOLD_PALETTE[i % len(GOLD_PALETTE)] for i in positions]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=positions,
        y=values,
        width=0.38,
        marker={
            "color": colors,
            "cornerradius": "7px",
            "line": {"color": GOLD_LIGHT, "width": 1.3},
        },
        text=[f"{value:.2f}" for value in values],
        textposition="outside",
        textfont={"color": GOLD_LIGHT, "size": 10},
        cliponaxis=False,
        customdata=counts,
        hovertemplate=(
            f"<b>{title}</b><br>Değer: %{{y:.2f}} {unit}<br>"
            "Ölçüm sayısı: %{customdata}<extra></extra>"
        ),
        showlegend=False,
    ))
    _add_gold_reflections(fig, positions, values)
    fig.update_layout(
        bargap=0.48,
        title={"text": title, "x": 0.02, "xanchor": "left", "font": {"size": 14, "color": GOLD_LIGHT}},
        xaxis={"tickmode": "array", "tickvals": positions, "ticktext": labels},
        xaxis_title="Duygu kategorisi",
        yaxis_title=unit,
    )
    return _make_figure_layout(fig, height=300)


def _plot_config(filename: str) -> dict:
    return {
        "displayModeBar": True,
        "responsive": True,
        "displaylogo": False,
        "toImageButtonOptions": {
            "format": "png",
            "filename": filename,
            "scale": 2,
        },
    }


def render() -> None:
    """Duygu-EKG ilişki haritası sayfasını oluşturur."""

    st.markdown("## Duygu – EKG İlişki Haritası")

    st.caption(
        "Katılımcının kendi duygu bildirimi ile aynı ölçümde "
        "elde edilen fizyolojik değerleri birlikte inceleyin."
    )

    all_records = _records_from_session()
    records = []

    for row in all_records:
        label = _text(row.get("Duygu Kategorisi"))

        if not label:
            continue

        if _text(row.get("Ölçüm Geçerliliği")) != "Geçerli":
            continue

        group_name = _text(
            row.get("Grup Adı"),
            "Adlandırılmamış",
        )

        samples_value = None
        for sample_key in ("EKG Örnekleri", "ecg_samples", "raw_samples", "samples"):
            if row.get(sample_key) is not None:
                samples_value = row.get(sample_key)
                break
        samples = _extract_samples(samples_value)

        records.append({
            "Kayıt ID": _text(row.get("Kayıt ID"), f"record-{len(records)}"),
            "Grup Adı": group_name,
            "Duygu kategorisi": label,
            "BPM": _number(row.get("BPM")),
            "SDNN (ms)": _number(row.get("SDNN (ms)")),
            "RMSSD (ms)": _number(row.get("RMSSD (ms)")),
            "Kayıt zamanı": _text(
                row.get("Kayıt Zamanı"),
                "—",
            ),
            "Katılımcı bildirimi": _text(
                row.get("Katılımcı Duygu Bildirimi")
            ),
            "Uyaran": _text(row.get("Uyaran"), "—"),
            "Sentetik": _flag(row.get("Sentetik")),
            "EKG Örnekleri": samples,
            "Örnekleme Hz": _sampling_rate(row),
            "Değişim Başlangıç İndeksi": _number(row.get("Fizyolojik Değişim Başlangıç İndeksi")),
            "Değişim Bitiş İndeksi": _number(row.get("Fizyolojik Değişim Bitiş İndeksi")),
            "Değişim Algılandı": _flag(row.get("Fizyolojik Değişim Algılandı")),
        })

    if not records:
        st.info(
            "Henüz duygu bildirimiyle eşleştirilmiş geçerli "
            "ölçüm bulunmuyor. Analiz sayfasında katılımcı "
            "duygu bildirimini değerlendirip ölçümü kaydedin."
        )
        return

    df = pd.DataFrame(records)

    # Araştırma filtreleri.
    st.markdown("### Araştırma filtreleri")

    group_options = ["Tüm gruplar"] + sorted(
        df["Grup Adı"].dropna().unique().tolist()
    )

    filter_col1, filter_col2 = st.columns(2)

    with filter_col1:
        selected_group = st.selectbox(
            "Katılımcı / grup",
            group_options,
            key="emotion_map_group",
        )

    with filter_col2:
        source_filter = st.selectbox(
            "Veri kaynağı",
            [
                "Tüm kayıtlar",
                "Yalnızca gerçek sensör",
                "Yalnızca sentetik test",
            ],
            key="emotion_map_source",
        )

    filtered = df.copy()

    if selected_group != "Tüm gruplar":
        filtered = filtered[
            filtered["Grup Adı"] == selected_group
        ]

    if source_filter == "Yalnızca gerçek sensör":
        filtered = filtered[~filtered["Sentetik"]]

    elif source_filter == "Yalnızca sentetik test":
        filtered = filtered[filtered["Sentetik"]]

    if filtered.empty:
        st.info("Seçilen filtrelerle eşleşen ölçüm bulunamadı.")
        return

    df = filtered.reset_index(drop=True)
    real_df = df[~df["Sentetik"]].copy()

    st.markdown(
        '<div class="sn-research-kicker">'
        'SELF-REPORTED EMOTION · ECG METRICS'
        '</div>',
        unsafe_allow_html=True,
    )

    # Özet metrikler.
    total = len(df)
    categories = int(df["Duygu kategorisi"].nunique())
    real_count = len(real_df)
    synthetic_count = int(df["Sentetik"].sum())

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Etiketli ölçüm", total)
    c2.metric("Duygu kategorisi", categories)
    c3.metric("Gerçek sensör", real_count)
    c4.metric("Sentetik test", synthetic_count)

    if synthetic_count > 0:
        st.warning(
            "Seçili veri kümesinde sentetik test kayıtları "
            "bulunuyor. Bilimsel değerlendirmelerde gerçek "
            "sensör verileri ayrıca incelenmelidir."
        )

    # Genel ortalama fizyolojik değerler.
    st.markdown("---")
    st.markdown("### Genel EKG ölçüm ortalamaları")

    average_columns = st.columns(3)

    average_definitions = [
        ("BPM", "Ortalama BPM", "atım/dk"),
        ("SDNN (ms)", "Ortalama SDNN", "ms"),
        ("RMSSD (ms)", "Ortalama RMSSD", "ms"),
    ]

    for column, (field, title, unit) in zip(
        average_columns,
        average_definitions,
    ):
        average = df[field].mean()

        with column:
            column.metric(
                title,
                f"{average:.2f} {unit}" if pd.notna(average) else "—",
            )

    # Seçilen ölçüme ait gerçek EKG dalga grafiği.
    st.markdown("---")
    st.markdown("### Seçilen ölçümün EKG dalga grafiği")

    waveform_indices = [
        int(index)
        for index, row in df.iterrows()
        if isinstance(row["EKG Örnekleri"], list) and len(row["EKG Örnekleri"]) >= 2
    ]

    if not waveform_indices:
        st.warning(
            "Bu filtredeki duygu etiketli kayıtların hiçbirinde çizilebilir "
            "EKG örneği saklanmamış. BPM/SDNN/RMSSD değerlerinden gerçek EKG "
            "dalgası üretilemez. EKG örneklerinin ölçüm kaydedilirken "
            "'EKG Örnekleri' alanına yazılması gerekir."
        )
    else:
        def waveform_label(index: int) -> str:
            row = df.iloc[index]
            source = "Sentetik test" if row["Sentetik"] else "Gerçek sensör"
            bpm_text = f"{row['BPM']:.1f}" if pd.notna(row["BPM"]) else "—"
            return (
                f"{row['Duygu kategorisi']} · {row['Kayıt zamanı']} · "
                f"BPM {bpm_text} · {source} · {len(row['EKG Örnekleri'])} örnek"
            )

        selected_waveform = st.selectbox(
            "EKG dalgası gösterilecek ölçüm",
            waveform_indices,
            format_func=waveform_label,
            key="emotion_map_ecg_record",
        )
        selected_record = df.iloc[int(selected_waveform)]
        selected_samples = selected_record["EKG Örnekleri"]
        selected_fs = float(selected_record["Örnekleme Hz"])
        start_value = selected_record["Değişim Başlangıç İndeksi"]
        end_value = selected_record["Değişim Bitiş İndeksi"]
        change_start = int(start_value) if pd.notna(start_value) else None
        change_end = int(end_value) if pd.notna(end_value) else None

        ecg_fig = _ecg_figure(
            selected_samples,
            selected_fs,
            change_start=change_start,
            change_end=change_end,
        )
        st.plotly_chart(
            ecg_fig,
            use_container_width=True,
            config=_plot_config("spektral_nabiz_secili_olcum_ekg"),
        )

        waveform_info = st.columns(4)
        waveform_info[0].metric("Örnek sayısı", f"{len(selected_samples):,}")
        waveform_info[1].metric("Örnekleme hızı", f"{selected_fs:g} Hz")
        waveform_info[2].metric("Kayıt süresi", f"{len(selected_samples) / selected_fs:.2f} sn")
        bpm_value = selected_record["BPM"]
        waveform_info[3].metric("Ölçüm BPM", f"{bpm_value:.1f}" if pd.notna(bpm_value) else "—")

        if (
            selected_record["Değişim Algılandı"]
            and change_start is not None
            and change_end is not None
            and 0 <= change_start < change_end < len(selected_samples)
        ):
            st.caption("Yeşil alan, kayıt sırasında işaretlenmiş fizyolojik değişim aralığını gösterir; tek başına ritim bozukluğu tanısı değildir.")
        elif selected_record["Sentetik"]:
            st.caption("Bu grafik sentetik test kaydından alınmıştır; gerçek sensör ölçümü olarak değerlendirilmemelidir.")
        else:
            st.caption("Grafik, seçilen ölçüm kaydında saklanan EKG örneklerinden oluşturulmuştur. Kayıtta işaretlenmiş bir fizyolojik değişim aralığı bulunmuyor.")

    # Duygu dağılımı.
    st.markdown("---")
    st.markdown("### 1. Duygu kategorilerinin dağılımı")

    counts = (
        df.groupby("Duygu kategorisi")
        .size()
        .sort_values(ascending=False)
    )

    count_fig = _category_count_chart(counts)

    st.plotly_chart(
        count_fig,
        width="stretch",
        config=_plot_config("spektral_nabiz_duygu_dagilimi"),
    )

    if categories == 1:
        st.caption(
            "Şu anda yalnızca bir duygu kategorisi bulunuyor. "
            "Bu grafik kategori çeşitliliğini değil, mevcut "
            "kategorideki ölçüm sayısını gösterir."
        )

    # Kategori bazlı fizyolojik ortalamalar.
    st.markdown("---")
    st.markdown("### 2. Kategoriye göre EKG metrikleri")

    grouped = (
        df.groupby("Duygu kategorisi", sort=True)
        .agg(
            **{
                "Ölçüm sayısı": ("Duygu kategorisi", "size"),
                "Ortalama BPM": ("BPM", "mean"),
                "Ortalama SDNN (ms)": ("SDNN (ms)", "mean"),
                "Ortalama RMSSD (ms)": ("RMSSD (ms)", "mean"),
            }
        )
        .reset_index()
    )

    display_grouped = grouped.copy()

    numeric_columns = [
        "Ortalama BPM",
        "Ortalama SDNN (ms)",
        "Ortalama RMSSD (ms)",
    ]

    display_grouped[numeric_columns] = (
        display_grouped[numeric_columns].round(2)
    )

    st.dataframe(
        display_grouped,
        width="stretch",
        hide_index=True,
    )

    metric_definitions = [
        (
            "Ortalama BPM",
            "Ortalama BPM",
            "#dce3eb",
            "atım/dk",
        ),
        (
            "Ortalama SDNN (ms)",
            "Ortalama SDNN",
            "#aeb8c6",
            "ms",
        ),
        (
            "Ortalama RMSSD (ms)",
            "Ortalama RMSSD",
            "#8997a9",
            "ms",
        ),
    ]

    metric_columns = st.columns(3)

    for column, (field, title, color, unit) in zip(
        metric_columns,
        metric_definitions,
    ):
        with column:
            fig = _metric_chart(
                grouped,
                field,
                title,
                color,
                unit,
            )

            if fig is None:
                st.markdown(f"**{title}**")
                st.caption("Bu metrik için geçerli sayısal veri yok.")
            else:
                st.plotly_chart(
                    fig,
                    width="stretch",
                    config=_plot_config(
                        "spektral_nabiz_" + title.lower().replace(" ", "_")
                    ),
                )

    # Örnek sayısı uyarıları.
    small_groups = grouped[
        grouped["Ölçüm sayısı"] < 3
    ]

    if not small_groups.empty:
        small_names = ", ".join(
            small_groups["Duygu kategorisi"]
            .astype(str)
            .tolist()
        )

        st.warning(
            "Örnek sayısı 3'ün altında olan kategoriler: "
            f"{small_names}. Bu kategorilerdeki ortalamalar "
            "yalnızca betimleyicidir; genelleme yapılmamalıdır."
        )

    # Kayıt düzeyinde inceleme.
    st.markdown("---")
    st.markdown("### 3. Kayıt düzeyinde ilişki")

    detail_columns = [
        "Duygu kategorisi",
        "BPM",
        "SDNN (ms)",
        "RMSSD (ms)",
        "Kayıt zamanı",
        "Uyaran",
        "Katılımcı bildirimi",
    ]

    detail = df[detail_columns].copy()

    st.dataframe(
        detail,
        width="stretch",
        hide_index=True,
    )

    # Gerçek sensör kayıtlarının ayrı görünümü.
    st.markdown("---")
    st.markdown("### 4. Gerçek sensör verisi")

    if real_df.empty:
        st.info(
            "Seçili filtrelerde gerçek sensörden alınmış "
            "duygu etiketli geçerli kayıt bulunmuyor."
        )
    else:
        real_summary = (
            real_df.groupby("Duygu kategorisi")
            .agg(
                **{
                    "Gerçek ölçüm sayısı": (
                        "Duygu kategorisi",
                        "size",
                    ),
                    "Ortalama BPM": ("BPM", "mean"),
                    "Ortalama SDNN (ms)": ("SDNN (ms)", "mean"),
                    "Ortalama RMSSD (ms)": ("RMSSD (ms)", "mean"),
                }
            )
            .reset_index()
        )

        real_summary[numeric_columns] = (
            real_summary[numeric_columns].round(2)
        )

        st.dataframe(
            real_summary,
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "Bilimsel sınır: Duygu etiketi katılımcının öznel "
        "bildirimidir. BPM, SDNN ve RMSSD fizyolojik ölçümlerdir. "
        "Bu grafikler gözlenen dağılım ve ilişkileri betimler; "
        "nedensellik göstermez. EKG tek başına duygu tespiti yapmaz. "
        "Güvenilir istatistiksel karşılaştırmalar için her kategoride "
        "yeterli sayıda bağımsız katılımcı ve ölçüm gerekir."
    )