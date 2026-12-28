"""İki kayıtlı ölçümü metrik ve EKG dalga formu açısından karşılaştırır."""
from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from frequency_spotify import _frequency_tracks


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
    """Firebase/JSON kayıt biçimlerini destekleyerek saklanan EKG'yi çözer."""
    values = record.get("EKG Örnekleri")
    if values is None:
        for key in ("ekg_samples", "ecg_samples", "samples", "values", "data"):
            if record.get(key) is not None:
                values = record.get(key)
                break

    if isinstance(values, str):
        import json
        try:
            values = json.loads(values)
        except (TypeError, ValueError):
            values = [part.strip() for part in values.replace(";", ",").split(",") if part.strip()]

    if isinstance(values, dict):
        try:
            values = [value for _, value in sorted(
                values.items(),
                key=lambda item: int(item[0]) if str(item[0]).isdigit() else 10**18,
            )]
        except (TypeError, ValueError):
            values = list(values.values())

    try:
        signal = np.asarray(values if values is not None else [], dtype=np.float64).reshape(-1)
    except (TypeError, ValueError, OverflowError):
        signal = np.asarray([], dtype=np.float64)
    if signal.size:
        signal = signal[np.isfinite(signal)]

    fs = _number(record.get("EKG Örnekleme Hz"))
    if fs is None or fs <= 0:
        original_fs = _number(record.get("Orijinal Örnekleme Hz"))
        stride = _number(record.get("EKG Kayıt Stride")) or 1.0
        fs = original_fs / max(1.0, stride) if original_fs and original_fs > 0 else 0.0
    if fs is None or fs <= 0:
        for key in ("ekg_sample_rate", "sample_rate", "fs"):
            fs = _number(record.get(key))
            if fs and fs > 0:
                break
    return signal, float(fs or 0.0)



def _record_frequency(record: dict) -> int | None:
    """Return the self-report frequency stored with a measurement."""
    for key in ("Duyguya Göre Deneysel Frekans (Hz)", "Önerilen Frekans (Hz)"):
        value = _number(record.get(key))
        if value is not None and 0 < value <= 20000:
            return int(value)
    return None


def _record_emotion(record: dict) -> str:
    """Prefer the classifier category; retain the participant's original text."""
    category = str(record.get("Duygu Kategorisi") or "").strip()
    report = str(record.get("Katılımcı Duygu Bildirimi") or "").strip()
    if category and report and category.casefold() not in report.casefold():
        return f"{category} · “{report[:110]}”"
    return category or report or "Duygu bildirimi bulunmuyor"


def _frequency_catalog(frequency_hz: int) -> list[dict]:
    """Load a frequency's artwork-backed catalog once per Streamlit session."""
    cache = st.session_state.setdefault("compare_frequency_catalog", {})
    if frequency_hz in cache:
        return cache[frequency_hz]
    try:
        client_id = str(st.secrets.get("SPOTIFY_CLIENT_ID", "") or "").strip()
        client_secret = str(st.secrets.get("SPOTIFY_CLIENT_SECRET", "") or "").strip()
    except Exception:
        client_id, client_secret = "", ""
    try:
        found, _missing = _frequency_tracks(client_id, client_secret, [frequency_hz])
        tracks = [item for item in found if isinstance(item, dict)]
    except Exception:
        tracks = []
    cache[frequency_hz] = tracks
    return tracks


def _render_record_summary(index: int, record: dict) -> None:
    """Tek satırda küçük EKG, duygu bildirimi ve frekans/Spotify eşleşmesini gösterir."""
    signal, fs = _signal(record)
    emotion = _record_emotion(record)
    frequency_hz = _record_frequency(record)
    record_id = str(record.get("Kayıt ID") or f"{record.get('Sıra', index)}_{index}")
    recommendation_name = str(
        record.get("Durum Etiketi")
        or record.get("Frekans Deney Kategorisi")
        or record.get("Duygu Kategorisi")
        or "Deneysel frekans önerisi"
    ).strip()

    with st.container(border=True):
        st.caption(_label(index, record))
        ecg_col, emotion_col, recommendation_col = st.columns(
            [1.55, 1.15, 2.7],
            vertical_alignment="center",
        )
        with ecg_col:
            st.markdown("**EKG grafiği**")
            if signal.size >= 2 and fs > 0:
                sample_idx = np.linspace(0, signal.size - 1, min(240, signal.size)).astype(int)
                figure = go.Figure(go.Scattergl(
                    x=sample_idx.astype(float) / fs,
                    y=signal[sample_idx],
                    mode="lines",
                    line={"color": "#dce3ec", "width": 1.45},
                    hovertemplate="%{x:.2f} sn · %{y:.1f} ADC<extra></extra>",
                ))
                figure.update_layout(
                    height=118,
                    margin={"l": 2, "r": 2, "t": 3, "b": 3},
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#0d1014",
                    showlegend=False,
                    xaxis={"visible": False, "fixedrange": True},
                    yaxis={"visible": False, "fixedrange": True},
                )
                st.plotly_chart(
                    figure,
                    width="stretch",
                    config={"displayModeBar": False, "responsive": True},
                    key=f"compare_record_ecg_{record_id}",
                )
                st.caption(f"{signal.size:,} örnek · {fs:g} Hz")
            else:
                st.caption("Bu kayıtta görüntülenebilir EKG örneği bulunmuyor.")
        with emotion_col:
            st.markdown("**Duygu**")
            st.write(emotion)
            bpm = _number(record.get("BPM"))
            if bpm is not None:
                st.caption(f"{bpm:.0f} BPM")

        with recommendation_col:
            st.markdown("**Frekans önerisi ve Spotify kaydı**")
            if frequency_hz:
                st.markdown(f"**{recommendation_name} · {frequency_hz} Hz**")
            else:
                st.markdown(f"**{recommendation_name}**")
                st.caption("Bu ölçümde kaydedilmiş frekans eşleşmesi yok.")

            tracks = _frequency_catalog(frequency_hz) if frequency_hz else []
            if not tracks:
                st.caption(
                    "Bu frekans için kapak görseli bulunan katalog eşleşmesi alınamadı."
                    if frequency_hz else
                    "Spotify parça bilgisi gösterilemiyor."
                )
            else:
                track = tracks[0]
                album = track.get("album") if isinstance(track.get("album"), dict) else {}
                images = album.get("images") if isinstance(album.get("images"), list) else []
                image_url = str(images[0].get("url") or "").strip() if images and isinstance(images[0], dict) else ""
                artists = track.get("artists") if isinstance(track.get("artists"), list) else []
                artist = ", ".join(
                    str(item.get("name") or "").strip()
                    for item in artists
                    if isinstance(item, dict) and str(item.get("name") or "").strip()
                ) or "Sanatçı belirtilmedi"
                title = str(track.get("name") or "Parça adı bulunamadı").strip()
                album_name = str(album.get("name") or "").strip()
                info_col, cover_col = st.columns([2.5, 1], vertical_alignment="center")
                with info_col:
                    st.write(f"**{title}**")
                    st.caption(artist)
                    if album_name:
                        st.caption(f"Albüm: {album_name}")
                    external = track.get("external_urls") if isinstance(track.get("external_urls"), dict) else {}
                    spotify_url = str(external.get("spotify") or "").strip()
                    spotify_id = str(track.get("spotify_id") or "").strip()
                    direct_url = spotify_url if spotify_url.startswith("https://open.spotify.com/track/") else ""
                    if not direct_url and spotify_id:
                        direct_url = f"https://open.spotify.com/track/{spotify_id}"
                    if direct_url:
                        st.link_button("Spotify'da aç", direct_url, use_container_width=True)
                    elif spotify_url.startswith("https://open.spotify.com/search/"):
                        st.link_button("Spotify'da ara", spotify_url, use_container_width=True)
                with cover_col:
                    if image_url.startswith("https://"):
                        st.image(image_url, width=92)
                    else:
                        st.caption("Kapak görseli yok")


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

    st.markdown("### EKG · Duygu · Frekans eşleşmeleri")
    st.caption(
        "Her satırda kayıtlı EKG dalga formu, katılımcının bildirdiği duygu, "
        "bu bildirimle eşleştirilen frekans ve katalogdaki Spotify parça bilgisi birlikte gösterilir."
    )
    for summary_index, summary_record in enumerate(records):
        _render_record_summary(summary_index, summary_record)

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
