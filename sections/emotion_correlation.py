
"""Katılımcı öz bildirimi ile EKG metriklerinin betimsel ilişkisini gösterir."""
from __future__ import annotations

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


def _number(value: Any) -> float | None:
    """Sonlu ve geçerli sayısal değer döndürür."""
    if value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    return number if math.isfinite(number) else None


def _text(value: Any, fallback: str = "") -> str:
    """None ve eksik metinleri güvenli biçimde işler."""
    if value is None:
        return fallback

    try:
        result = str(value).strip()
    except Exception:
        return fallback

    return result if result else fallback


def _flag(value: Any) -> bool:
    """Boolean, metin ve sayısal sentetik kayıt değerlerini işler."""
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


def _make_figure_layout(
    fig: go.Figure,
    *,
    height: int = 320,
    horizontal: bool = False,
) -> go.Figure:
    """Tüm grafiklerde ortak görsel dili uygular."""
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
            tickangle=-25,
            automargin=True,
        )
        fig.update_yaxes(
            showgrid=True,
            gridcolor=GRID,
            zeroline=False,
            rangemode="tozero",
        )

    return fig


def _category_count_chart(counts: pd.Series) -> go.Figure:
    """Duygu kategorilerinin dağılım grafiğini oluşturur."""
    labels = counts.index.astype(str).tolist()
    values = counts.astype(int).tolist()

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=labels,
            y=values,
            width=0.42,
            marker={
                "color": SILVER,
                "line": {
                    "color": "#eef2f7",
                    "width": 0.7,
                },
            },
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "%{y} ölçüm"
                "<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        xaxis_title="Katılımcının bildirdiği duygu",
        yaxis_title="Ölçüm sayısı",
    )

    return _make_figure_layout(fig, height=320)


def _metric_chart(
    data: pd.DataFrame,
    field: str,
    title: str,
    color: str,
    unit: str,
) -> go.Figure | None:
    """Kategori ortalamalarını dar ve okunaklı sütunlarla gösterir."""
    chart_data = data.dropna(subset=[field]).copy()

    if chart_data.empty:
        return None

    labels = chart_data["Duygu kategorisi"].astype(str).tolist()
    values = chart_data[field].astype(float).tolist()
    counts = chart_data["Ölçüm sayısı"].astype(int).tolist()

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=labels,
            y=values,
            width=0.38,
            marker={
                "color": color,
                "line": {
                    "color": "#e4e9ef",
                    "width": 0.5,
                },
            },
            text=[
                f"{value:.2f}" for value in values
            ],
            textposition="outside",
            cliponaxis=False,
            customdata=counts,
            hovertemplate=(
                "<b>%{x}</b><br>"
                f"{title}: %{{y:.2f}} {unit}<br>"
                "Ölçüm sayısı: %{customdata}"
                "<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title={
            "text": title,
            "x": 0.02,
            "xanchor": "left",
            "font": {"size": 14, "color": TEXT},
        },
        xaxis_title="Duygu kategorisi",
        yaxis_title=unit,
    )

    return _make_figure_layout(fig, height=300)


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

        records.append({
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
        })

    if not records:
        st.info(
            "Henüz duygu bildirimiyle eşleştirilmiş geçerli "
            "ölçüm bulunmuyor. Analiz sayfasında katılımcı "
            "duygu bildirimini değerlendirip ölçümü kaydedin."
        )
        return

    df = pd.DataFrame(records)

    # Filtreler yalnızca analiz edilebilir kayıtlar üzerinden oluşturulur.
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
        use_container_width=True,
        config={
            "displayModeBar": True,
            "responsive": True,
            "displaylogo": False,
            "toImageButtonOptions": {
                "format": "png",
                "filename": "spektral_nabiz_duygu_dagilimi",
                "scale": 2,
            },
        },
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
        use_container_width=True,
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
                    use_container_width=True,
                    config={
                        "displayModeBar": True,
                        "responsive": True,
                        "displaylogo": False,
                        "toImageButtonOptions": {
                            "format": "png",
                            "filename": (
                                "spektral_nabiz_"
                                + title.lower().replace(" ", "_")
                            ),
                            "scale": 2,
                        },
                    },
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
        use_container_width=True,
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
            use_container_width=True,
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
