"""Akıllı EKG geçmişi: kayıtlı ölçümler, gerçek EKG dalga grafikleri ve dışa aktarma."""
from __future__ import annotations

import math
from datetime import datetime
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import save_subject_records
from record_manager import reset_records, MAX_STORED_SIGNAL_POINTS


SUMMARY_COLUMNS = [
    "Sıra", "Grup Adı", "Uyaran", "Kayıt Zamanı", "Ölçüm Geçerliliği",
    "BPM", "SDNN (ms)", "RMSSD (ms)", "Durum Etiketi", "Sinyal Kalitesi",
    "Duygu Kategorisi", "Duyguya Göre Deneysel Frekans (Hz)",
    "Deneysel Frekans (Hz)", "Deney Aşaması", "Sentetik",
    "Fizyolojik Değişim Algılandı", "Değişim Yönü",
    "Değişim Önceki BPM", "Değişim Güncel BPM", "Değişim Yüzde",
    "Fizyolojik Değişim Başlangıç (sn)", "Fizyolojik Değişim Bitiş (sn)",
]


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _record_label(index: int, record: dict) -> str:
    name = str(record.get("Grup Adı") or f"Kayıt {index + 1}")
    time_text = str(record.get("Kayıt Zamanı") or "Tarih belirtilmedi")
    bpm = _number(record.get("BPM"))
    bpm_text = f" · {bpm:.1f} BPM" if bpm is not None else ""
    seq = record.get("Sıra", index + 1)
    return f"#{seq}  {name}  ·  {time_text}{bpm_text}"


def _signal(record: dict) -> tuple[np.ndarray, float]:
    """Firebase'den gelen liste/dict biçimlerini güvenli float dizisine dönüştürür."""
    values = record.get("EKG Örnekleri")
    if isinstance(values, dict):
        # Firebase bazı listeleri {"0": value, "1": value, ...} biçiminde döndürebilir.
        try:
            values = [v for _, v in sorted(
                values.items(),
                key=lambda item: int(item[0]) if str(item[0]).isdigit() else 10**18,
            )]
        except (TypeError, ValueError):
            values = list(values.values())

    try:
        arr = np.asarray(values, dtype=np.float64).reshape(-1)
    except (TypeError, ValueError, OverflowError):
        arr = np.asarray([], dtype=np.float64)

    if arr.size:
        arr = arr[np.isfinite(arr)]

    fs = _number(record.get("EKG Örnekleme Hz"))
    if fs is None or fs <= 0:
        # Eski/ara sürüm kayıtlarında örnekleme alanı farklı adla bulunabilir.
        fs = _number(record.get("Orijinal Örnekleme Hz"))
        stride = _number(record.get("EKG Kayıt Stride")) or 1
        fs = fs / max(1, stride) if fs and fs > 0 else 0.0

    return arr, float(fs or 0.0)


def _make_signal_figure(signal: np.ndarray, fs: float, record: dict | None = None) -> go.Figure:
    """Tam kayıt dalga formunu ve varsa kaydedilmiş değişim segmentini çizer."""
    record = record if isinstance(record, dict) else {}
    times = np.arange(signal.size, dtype=np.float64) / fs
    fig = go.Figure()
    fig.add_trace(go.Scattergl(
        x=times,
        y=signal,
        mode="lines",
        name="EKG",
        line={"color": "#dce3ec", "width": 1.55},
        hovertemplate="%{x:.3f} s<br>%{y:.2f} ADC<extra></extra>",
    ))

    change_detected = bool(record.get("Fizyolojik Değişim Algılandı", False))
    start = record.get("Fizyolojik Değişim Başlangıç İndeksi")
    end = record.get("Fizyolojik Değişim Bitiş İndeksi")
    try:
        start_idx = int(start)
        end_idx = int(end)
    except (TypeError, ValueError, OverflowError):
        start_idx = end_idx = -1

    has_overlay = change_detected and 0 <= start_idx < end_idx < signal.size
    if has_overlay:
        highlighted = np.full(signal.size, np.nan, dtype=np.float64)
        highlighted[start_idx:end_idx + 1] = signal[start_idx:end_idx + 1]
        fig.add_trace(go.Scattergl(
            x=times,
            y=highlighted,
            mode="lines",
            name="Algılanan fizyolojik değişim",
            line={"color": "#aeb8c6", "width": 2.9},
            connectgaps=False,
            hovertemplate="Değişim bölgesi · %{x:.3f} s<br>%{y:.2f} ADC<extra></extra>",
        ))
        fig.add_vrect(
            x0=float(start_idx) / fs,
            x1=float(end_idx) / fs,
            fillcolor="rgba(220,227,236,.08)",
            line={"color": "rgba(174,184,198,.50)", "width": 1, "dash": "dot"},
            layer="below",
        )

    fig.update_layout(
        height=420,
        margin={"l": 18, "r": 18, "t": 22, "b": 22},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0e1115",
        font={"color": "#dce2e9", "family": "Manrope, Arial, sans-serif"},
        xaxis_title="Zaman (s)",
        yaxis_title="EKG genliği (ADC)",
        hovermode="x",
        showlegend=has_overlay,
        dragmode="zoom",
        xaxis={
            "gridcolor": "rgba(160,175,195,.13)",
            "zerolinecolor": "rgba(160,175,195,.25)",
            "showline": True,
            "linecolor": "#46515f",
        },
        yaxis={
            "gridcolor": "rgba(160,175,195,.13)",
            "zerolinecolor": "rgba(160,175,195,.25)",
            "showline": True,
            "linecolor": "#46515f",
        },
    )
    return fig


def _save_sync(uid: str, records: list[dict]) -> None:
    token = st.session_state.get("auth_token")
    save_subject_records(uid, records, token)


def render(uid: str) -> None:
    st.markdown("## Akıllı EKG Geçmişi")
    st.caption(
        "Kayıtlı ölçümlerin EKG dalga formlarını, biyometrik özetlerini "
        "ve deney bilgilerini güvenli biçimde inceleyin."
    )

    records_value = st.session_state.get("subject_records", [])
    records = [dict(row) for row in records_value if isinstance(row, dict)]

    if st.session_state.get("subject_records_load_failed"):
        st.warning(
            "Bulut arşivi henüz yüklenemedi. Yeni kayıtlar bu oturumda gösterilebilir; "
            "önce Firebase bağlantısını düzeltip sayfayı yeniden yükleyin. "
            "Bulut arşivi yüklenmeden tüm geçmişi silme işlemi yapılmamalıdır."
        )

    if not records:
        st.info(
            "Henüz kayıtlı ölçüm bulunmuyor. Analiz sayfasında geçerli bir "
            "ölçüm tamamlandığında kayıt burada görüntülenir."
        )
        return

    if st.session_state.get("records_sync_pending", False):
        st.warning(
            "Son ölçüm bu oturumda korundu ancak Firebase'e eşitlenemedi. "
            "Bağlantı düzeldiğinde arşivi yeniden eşitleyin."
        )

    sync_col, count_col = st.columns([1.5, 1])
    with sync_col:
        if st.button(
            "Ölçüm arşivini Firebase ile eşitle",
            key="history_sync_records",
            width="stretch",
        ):
            try:
                _save_sync(uid, records)
            except Exception as exc:
                st.error(f"Bulut eşitlemesi başarısız: {exc}")
                st.session_state["records_sync_pending"] = True
            else:
                st.session_state["records_sync_pending"] = False
                st.session_state.pop("records_save_retry_at", None)
                pending_map = st.session_state.get("pending_subject_records_by_uid", {})
                if isinstance(pending_map, dict):
                    pending_map.pop(uid, None)
                st.success("Ölçüm arşivi Firebase ile eşitlendi.")
    with count_col:
        st.metric("Arşivdeki ölçüm", len(records))

    st.markdown(
        '<div class="sn-research-kicker">MEASUREMENT ARCHIVE · PRIVATE SESSION RECORDS</div>',
        unsafe_allow_html=True,
    )

    indexed = list(enumerate(records))
    indexed.sort(
        key=lambda item: str(item[1].get("Kayıt Zamanı") or ""),
        reverse=True,
    )
    indices = [item[0] for item in indexed]

    # Her kayıt tek satırda: grup/katılımcı, BPM, duygu ve küçük EKG önizlemesi.
    st.markdown("### Kayıtların hızlı görünümü")
    current_user = st.session_state.get("auth_user") or {}
    participant_name = str(current_user.get("name") or current_user.get("email") or "Katılımcı").strip()
    for row_index, record in indexed:
        group_name = str(record.get("Grup Adı") or f"Kayıt {row_index + 1}")
        bpm_value = _number(record.get("BPM"))
        emotion_value = str(record.get("Katılımcı Duygu Bildirimi") or "").strip()
        if not emotion_value:
            emotion_value = str(record.get("Duygu Kategorisi") or "Belirtilmedi")
        row_cols = st.columns([1.55, 0.85, 1.35, 4.25], vertical_alignment="center")
        with row_cols[0]:
            st.markdown(f"**{escape(group_name)}**")
            st.caption(escape(participant_name))
        with row_cols[1]:
            st.metric("BPM", f"{bpm_value:.0f}" if bpm_value is not None else "—")
        with row_cols[2]:
            st.markdown("**Duygu durumu**")
            st.write(emotion_value[:90] if emotion_value else "Belirtilmedi")
        with row_cols[3]:
            mini_signal, mini_fs = _signal(record)
            if mini_signal.size >= 2 and mini_fs > 0:
                sample_idx = np.linspace(0, mini_signal.size - 1, min(180, mini_signal.size)).astype(int)
                mini_times = sample_idx / mini_fs
                mini_fig = go.Figure(go.Scattergl(
                    x=mini_times, y=mini_signal[sample_idx], mode="lines",
                    line={"color": "#d5dae1", "width": 1.5},
                    hovertemplate="%{x:.2f} s · %{y:.1f} ADC<extra></extra>",
                ))
                mini_fig.update_layout(
                    height=104, margin={"l": 4, "r": 4, "t": 4, "b": 4},
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#090c10",
                    font={"color": "#e5e7eb", "family": "Manrope, Arial, sans-serif"},
                    showlegend=False, xaxis={"visible": False, "fixedrange": True},
                    yaxis={"visible": False, "fixedrange": True},
                )
                st.plotly_chart(mini_fig, width="stretch", config={"displayModeBar": False}, key=f"history_mini_{record.get('Kayıt ID', row_index)}")
            else:
                st.caption("Bu kayıt için EKG önizlemesi bulunmuyor.")
        st.divider()

    selected_default = st.session_state.get("history_selected_index")
    if selected_default not in indices:
        selected_default = indices[0]

    selected_index = st.selectbox(
        "İncelenecek ölçüm",
        options=indices,
        index=indices.index(selected_default),
        format_func=lambda i: _record_label(i, records[i]),
        key="history_selected_index",
    )
    selected = records[selected_index]

    bpm = _number(selected.get("BPM"))
    sdnn = _number(selected.get("SDNN (ms)"))
    rmssd = _number(selected.get("RMSSD (ms)"))
    quality = str(selected.get("Sinyal Kalitesi") or "Belirtilmedi")
    valid_text = str(selected.get("Ölçüm Geçerliliği") or "Belirtilmedi")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BPM", f"{bpm:.1f}" if bpm is not None else "—")
    c2.metric("SDNN", f"{sdnn:.1f} ms" if sdnn is not None else "—")
    c3.metric("RMSSD", f"{rmssd:.1f} ms" if rmssd is not None else "—")
    c4.metric("Sinyal kalitesi", quality[:32])

    st.markdown("### Kayıtlı EKG dalga formu")
    signal, signal_fs = _signal(selected)

    if signal.size >= 2 and signal_fs > 0:
        fig = _make_signal_figure(signal, signal_fs, selected)
        st.plotly_chart(
            fig,
            width="stretch",
            config={
                "displayModeBar": True,
                "displaylogo": False,
                "responsive": True,
                "scrollZoom": True,
                "toImageButtonOptions": {
                    "format": "png",
                    "filename": f"spektral_nabiz_ekg_{selected.get('Sıra', selected_index + 1)}",
                    "scale": 2,
                },
            },
            key=f"history_signal_plot_{selected.get('Kayıt ID', selected_index)}",
        )
        duration = signal.size / signal_fs
        original_count = int(_number(selected.get("Orijinal Örnek Sayısı")) or signal.size)
        st.caption(
            f"{signal.size:,} saklanan nokta · {signal_fs:g} Hz kayıt örnekleme hızı · "
            f"{duration:.2f} sn görüntülenen süre · kaynakta {original_count:,} örnek."
        )

        if bool(selected.get("Fizyolojik Değişim Algılandı", False)):
            before_bpm = _number(selected.get("Değişim Önceki BPM"))
            current_bpm = _number(selected.get("Değişim Güncel BPM"))
            change_pct = _number(selected.get("Değişim Yüzde"))
            start_s = _number(selected.get("Fizyolojik Değişim Başlangıç (sn)"))
            end_s = _number(selected.get("Fizyolojik Değişim Bitiş (sn)"))
            st.markdown(
                "<div style='border:1px solid rgba(195,203,212,.55);border-left:4px solid #aeb8c6;"
                "border-radius:10px;padding:12px 14px;background:rgba(190,198,208,.10);'>"
                "<div style='color:#a9d8f5;font-weight:700;'>Fizyolojik değişim işaretlendi</div>"
                "<div style='color:#e8eee4;margin-top:5px;'>Grafikte gümüş vurgulu bölüm, "
                "önceki başlangıç aralığına göre algılanan değişim bölgesidir.</div></div>",
                unsafe_allow_html=True,
            )
            summary_bits = []
            if before_bpm is not None and current_bpm is not None:
                summary_bits.append(f"{before_bpm:.1f} BPM → {current_bpm:.1f} BPM")
            direction = str(selected.get("Değişim Yönü") or "").strip()
            if direction:
                summary_bits.append(direction)
            if change_pct is not None:
                summary_bits.append(f"RR farkı {change_pct:+.1f}%")
            if start_s is not None and end_s is not None:
                summary_bits.append(f"{start_s:.2f}–{end_s:.2f} sn")
            if summary_bits:
                st.caption(" · ".join(summary_bits))
        elif selected.get("Fizyolojik Değişim Değerlendirildi") is False:
            st.caption(
                "Bu kayıtta algoritma eşik üstü ve sürdürülen bir fizyolojik değişim işaretlemedi."
            )
        else:
            st.caption(
                "Bu eski kayıt, fizyolojik değişim işaretleme özelliği eklenmeden önce oluşturulmuş."
            )

        csv_signal = pd.DataFrame({
            "Zaman (s)": np.arange(signal.size, dtype=np.float64) / signal_fs,
            "EKG örneği (ADC)": signal,
        })
        st.download_button(
            "Seçili EKG dalgasını CSV indir",
            data=csv_signal.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"spektral_nabiz_ekg_{selected.get('Sıra', selected_index + 1)}.csv",
            mime="text/csv",
            key=f"history_signal_download_{selected.get('Kayıt ID', selected_index)}",
            width="stretch",
        )
    else:
        st.info(
            "Bu kayıtta yeniden çizim için yeterli EKG örneği veya geçerli örnekleme "
            "hızı bulunmuyor. Eski sürüm kayıtlarında yalnızca özet metrikler saklanmış olabilir."
        )

    st.markdown("### Ölçüm ayrıntıları")
    details = {
        column: selected.get(column)
        for column in SUMMARY_COLUMNS
        if column in selected
    }
    if details:
        st.dataframe(
            pd.DataFrame([details]),
            width="stretch",
            hide_index=True,
        )
    else:
        st.caption("Bu kayıt için ek ayrıntı alanı bulunmuyor.")

    emotion_text = str(selected.get("Katılımcı Duygu Bildirimi") or "").strip()
    if emotion_text:
        st.markdown("**Katılımcı duygu bildirimi**")
        st.write(emotion_text)

    note = str(selected.get("Bilimsel Not") or "").strip()
    if note:
        st.caption(note)

    st.markdown("### Arşiv özeti")
    summary_rows = [
        {key: row.get(key) for key in SUMMARY_COLUMNS if key in row}
        for row in reversed(records)
    ]
    summary_df = pd.DataFrame(summary_rows)
    st.dataframe(summary_df, width="stretch", hide_index=True)
    st.download_button(
        "Tüm ölçüm özetlerini CSV indir",
        data=summary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="spektral_nabiz_olcum_gecmisi.csv",
        mime="text/csv",
        key="history_summary_download",
        width="stretch",
    )

    with st.expander("Ölçüm arşivini sıfırla"):
        st.warning(
            "Bu işlem oturumdaki ve Firebase hesabındaki bütün ölçüm geçmişini "
            "kalıcı olarak siler. Bu işlem geri alınamaz."
        )
        confirmed = st.checkbox(
            "Tüm ölçüm kayıtlarının silinmesini onaylıyorum",
            key="history_delete_confirm",
            disabled=bool(st.session_state.get("subject_records_load_failed")),
        )
        if st.button(
            "Tüm geçmişi sil",
            disabled=(not confirmed) or bool(st.session_state.get("subject_records_load_failed")),
            type="secondary",
            key="history_delete_all",
        ):
            try:
                _save_sync(uid, [])
            except Exception as exc:
                st.error(f"Firebase arşivi silinemedi; kayıtlar korundu: {exc}")
            else:
                reset_records()
                st.session_state.pop("history_selected_index", None)
                st.session_state["records_sync_pending"] = False
                st.success("Ölçüm geçmişi silindi.")
                st.rerun()
