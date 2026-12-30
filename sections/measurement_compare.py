"""İki kayıtlı ölçümü metrik ve EKG dalga formu açısından karşılaştırır."""
from __future__ import annotations

import json
import math
import re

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


def _normal_key(value: object) -> str:
    """Alan adlarını boşluk/alt çizgi ve büyük-küçük harften bağımsız eşleştirir."""
    return "".join(char for char in str(value).casefold() if char.isalnum())


def _mapping_value(mapping: dict, aliases: tuple[str, ...]):
    wanted = {_normal_key(alias) for alias in aliases}
    for key, value in mapping.items():
        if _normal_key(key) in wanted:
            return value
    return None


def _sample_values(value) -> list[float]:
    """Liste, JSON, iç içe Firebase nesnesi ve örnek nesnelerini çözer."""
    if value is None:
        return []
    if hasattr(value, "tolist"):
        try:
            value = value.tolist()
        except (TypeError, ValueError):
            return []
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            value = [part for part in re.split(r"[,;\s]+", raw) if part]
    if isinstance(value, dict):
        nested = _mapping_value(
            value,
            ("EKG Örnekleri", "ekg_ornekleri", "ekg_samples", "ecg_samples",
             "raw_samples", "samples", "values", "data", "signal", "ecg"),
        )
        if nested is not None:
            return _sample_values(nested)
        keys = list(value)
        if keys and all(str(key).isdigit() for key in keys):
            value = [value[key] for key in sorted(keys, key=lambda key: int(str(key)))]
        else:
            return []
    if not isinstance(value, (list, tuple)):
        number = _number(value)
        return [number] if number is not None else []

    samples: list[float] = []
    for item in value:
        if isinstance(item, dict):
            item = _mapping_value(item, ("value", "sample", "y", "adc"))
        if isinstance(item, (list, tuple)):
            samples.extend(_sample_values(item))
            continue
        number = _number(item)
        if number is not None:
            samples.append(number)
    return samples


def _signal(record: dict) -> tuple[np.ndarray, float]:
    """Firebase/JSON ve eski alan adlarındaki saklanmış EKG'yi çözer."""
    if not isinstance(record, dict):
        return np.asarray([], dtype=np.float64), 0.0

    values = _mapping_value(
        record,
        ("EKG Örnekleri", "ekg_ornekleri", "ekg_samples", "ecg_samples",
         "raw_samples", "samples", "values", "data", "signal", "ecg"),
    )
    signal = np.asarray(_sample_values(values), dtype=np.float64)
    if signal.size:
        signal = signal[np.isfinite(signal)]

    fs = _number(_mapping_value(
        record,
        ("EKG Örnekleme Hz", "ekg_sample_rate", "ecg_sample_rate",
         "sample_rate", "sampling_rate", "sample_rate_hz", "sampling_rate_hz",
         "sampling_frequency", "fs", "fs_hz"),
    ))
    if fs is None or fs <= 0:
        original_fs = _number(_mapping_value(record, ("Orijinal Örnekleme Hz", "original_sample_rate")))
        stride = _number(_mapping_value(record, ("EKG Kayıt Stride", "ekg_record_stride", "stride"))) or 1.0
        fs = original_fs / max(1.0, stride) if original_fs and original_fs > 0 else 0.0

    # Eski kayıtlarda frekans alanı bulunmayabilir. Kayıt süresi varsa
    # saklanan örneklerin uçtan uca zaman aralığından örnekleme hızı çıkarılır.
    if (fs is None or fs <= 0) and signal.size > 1:
        duration = _number(_mapping_value(record, ("Kayıt Süresi (sn)", "duration_s", "duration")))
        if duration is not None and duration > 0:
            fs = (signal.size - 1) / duration

    if fs is None or not math.isfinite(fs) or fs <= 0:
        fs = 0.0
    return signal, float(fs)


def _signal_axis(signal: np.ndarray, fs: float) -> tuple[np.ndarray, str]:
    """Örnekleme hızı varsa saniye, yoksa dürüstçe örnek indeksi döndürür."""
    indices = np.arange(signal.size, dtype=np.float64)
    if math.isfinite(fs) and fs > 0:
        return indices / fs, "Zaman (s)"
    return indices, "Örnek indeksi (örnekleme hızı kayıtlı değil)"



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
        ecg_col, emotion_col, frequency_col, cover_col = st.columns(
            [1.65, 1.15, 1.2, 0.9],
            vertical_alignment="center",
        )
        with ecg_col:
            st.markdown("**EKG grafiği**")
            if signal.size >= 2:
                sample_idx = np.unique(
                    np.linspace(0, signal.size - 1, min(600, signal.size)).astype(int)
                )
                x_values, x_title = _signal_axis(signal[sample_idx], fs)
                hover_label = "sn" if fs > 0 else "örnek"
                figure = go.Figure(go.Scattergl(
                    x=x_values,
                    y=signal[sample_idx],
                    mode="lines",
                    line={"color": "#dce3ec", "width": 1.55},
                    hovertemplate=f"%{{x:.2f}} {hover_label} · %{{y:.1f}} ADC<extra></extra>",
                ))
                figure.update_layout(
                    height=132,
                    margin={"l": 2, "r": 2, "t": 3, "b": 3},
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#0d1014",
                    showlegend=False,
                    xaxis={"visible": False, "fixedrange": True, "title": x_title},
                    yaxis={"visible": False, "fixedrange": True},
                )
                st.plotly_chart(
                    figure,
                    width="stretch",
                    config={"displayModeBar": False, "responsive": True},
                    key=f"compare_record_ecg_{record_id}",
                )
                if fs > 0:
                    st.caption(f"{signal.size:,} örnek · {fs:g} Hz")
                else:
                    st.caption(f"{signal.size:,} örnek · Örnekleme hızı kayıtta yok; yatay eksen örnek indeksidir.")
            else:
                st.caption("Bu kayıtta görüntülenebilir EKG örneği bulunmuyor.")

        with emotion_col:
            st.markdown("**Duygu**")
            st.markdown(f"### {emotion}")
            bpm = _number(record.get("BPM"))
            if bpm is not None:
                st.caption(f"Nabız · {bpm:.0f} BPM")

        tracks = _frequency_catalog(frequency_hz) if frequency_hz else []
        track = tracks[0] if tracks else {}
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
        external = track.get("external_urls") if isinstance(track.get("external_urls"), dict) else {}
        spotify_url = str(external.get("spotify") or "").strip()
        spotify_id = str(track.get("spotify_id") or "").strip()
        direct_url = spotify_url if spotify_url.startswith("https://open.spotify.com/track/") else ""
        if not direct_url and spotify_id:
            direct_url = f"https://open.spotify.com/track/{spotify_id}"

        with frequency_col:
            st.markdown("**Frekans**")
            if frequency_hz:
                st.markdown(f"### {frequency_hz} Hz")
                st.caption(recommendation_name)
            else:
                st.markdown(f"**{recommendation_name}**")
                st.caption("Kayıtlı frekans yok.")
            if tracks:
                st.write(f"**{title}**")
                st.caption(artist)
                if album_name:
                    st.caption(f"Albüm: {album_name}")
                if direct_url:
                    st.link_button("Spotify'da aç", direct_url, use_container_width=True)
                elif spotify_url.startswith("https://open.spotify.com/search/"):
                    st.link_button("Spotify'da ara", spotify_url, use_container_width=True)
            else:
                st.caption("Spotify eşleşmesi bulunamadı.")

        with cover_col:
            st.markdown("**Kapak**")
            if image_url.startswith("https://"):
                st.image(image_url, width="stretch")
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
    has_a = signal_a.size >= 2
    has_b = signal_b.size >= 2
    if has_a or has_b:
        fig = go.Figure()
        if has_a:
            x_a, _title_a = _signal_axis(signal_a, fs_a)
            fig.add_trace(go.Scattergl(
                x=x_a,
                y=signal_a,
                mode="lines",
                name="A · Referans",
                line={"color": "#9ba7b6", "width": 1.45},
            ))
        if has_b:
            x_b, _title_b = _signal_axis(signal_b, fs_b)
            fig.add_trace(go.Scattergl(
                x=x_b,
                y=signal_b,
                mode="lines",
                name="B · Karşılaştırılan",
                line={"color": "#e4e9ef", "width": 1.65},
            ))
        plotted_rates = [
            rate for available, rate in ((has_a, fs_a), (has_b, fs_b)) if available
        ]
        axis_title = (
            "Kayıt içindeki zaman (s)"
            if plotted_rates and all(rate > 0 for rate in plotted_rates)
            else "Zaman (s); hızı bilinmeyen kayıt için örnek indeksi"
        )
        fig.update_layout(
            height=410,
            margin={"l": 12, "r": 12, "t": 20, "b": 16},
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#0d1014",
            font={"color": "#dce2e9", "family": "Manrope, Arial, sans-serif"},
            xaxis_title=axis_title,
            yaxis_title="EKG genliği / ADC",
            hovermode="x unified",
            legend={"orientation": "h", "y": 1.08, "x": 0},
            xaxis={"gridcolor": "rgba(160,175,195,.13)", "zerolinecolor": "rgba(160,175,195,.25)"},
            yaxis={"gridcolor": "#29313b", "zerolinecolor": "#46515f"},
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": True, "responsive": True})
        if not has_a or not has_b:
            missing = "A · Referans" if not has_a else "B · Karşılaştırılan"
            st.warning(f"{missing} kaydında çizilebilir EKG örneği bulunmuyor; mevcut kayıt grafiği yine de gösteriliyor.")
        if (has_a and fs_a <= 0) or (has_b and fs_b <= 0):
            st.caption("Örnekleme hızı kaydedilmemiş ölçümlerde yatay eksen saniye değil, örnek indeksidir.")
    else:
        st.info("Seçilen iki kayıtta da çizilebilir EKG dalga örneği bulunmuyor. BPM/HRV değerleri dalga biçimini yeniden oluşturmak için yeterli değildir; yeni ölçümde ham EKG örnekleri kaydedilmelidir.")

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
