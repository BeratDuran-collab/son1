"""Akıllı EKG geçmişi: kayıtlı ölçümler, dalga grafikleri ve dışa aktarma."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import save_subject_records
from record_manager import reset_records


SUMMARY_COLUMNS = [
    "Sıra", "Grup Adı", "Uyaran", "Kayıt Zamanı", "Ölçüm Geçerliliği",
    "BPM", "SDNN (ms)", "RMSSD (ms)", "Durum Etiketi", "Sinyal Kalitesi",
    "Duygu Kategorisi", "Duyguya Göre Deneysel Frekans (Hz)",
    "Deneysel Frekans (Hz)", "Deney Aşaması", "Sentetik",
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
    values = record.get("EKG Örnekleri")
    try:
        arr = np.asarray(values, dtype=float).reshape(-1)
    except (TypeError, ValueError):
        return np.asarray([], dtype=float), 0.0
    arr = arr[np.isfinite(arr)]
    fs = _number(record.get("EKG Örnekleme Hz")) or 0.0
    return arr, fs


def render(uid: str) -> None:
    st.markdown("## Akıllı EKG Geçmişi")
    st.caption("Kayıtlı ölçümlerinizi, EKG dalga grafiklerini ve biyometrik özetleri inceleyin.")

    records = st.session_state.get("subject_records", [])
    records = [row for row in records if isinstance(row, dict)]

    if not records:
        st.info("Henüz kayıtlı ölçüm bulunmuyor. Analiz sayfasında geçerli bir ölçümü bitirdiğinizde kayıt otomatik olarak burada görünür.")
        return

    if st.session_state.get("records_sync_pending", False):
        st.warning("Son ölçüm bu oturumda korundu ancak Firebase'e eşitlenemedi. Bağlantı düzeldiyse aşağıdan yeniden deneyin.")

    if st.button("Ölçüm arşivini Firebase ile eşitle", key="history_sync_records", use_container_width=True):
        try:
            save_subject_records(uid, records, st.session_state.get("auth_token"))
        except Exception as exc:
            st.error(f"Bulut eşitlemesi başarısız: {exc}")
            st.session_state["records_sync_pending"] = True
        else:
            st.session_state["records_sync_pending"] = False
            st.success("Ölçüm arşivi Firebase ile eşitlendi.")

    # En yeni kayıtlar önce; kayıt dizisi korunur, sadece görünüm ters çevrilir.
    indexed = list(enumerate(records))
    indexed.sort(
        key=lambda item: str(item[1].get("Kayıt Zamanı") or ""),
        reverse=True,
    )
    indices = [item[0] for item in indexed]
    st.markdown('<div class="sn-research-kicker">MEASUREMENT ARCHIVE · PRIVATE SESSION RECORDS</div>', unsafe_allow_html=True)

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

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BPM", f"{bpm:.1f}" if bpm is not None else "—")
    c2.metric("SDNN", f"{sdnn:.1f} ms" if sdnn is not None else "—")
    c3.metric("RMSSD", f"{rmssd:.1f} ms" if rmssd is not None else "—")
    c4.metric("Sinyal", "Geçerli" if selected.get("Ölçüm Geçerliliği") == "Geçerli" else "Kontrol gerekli")

    st.markdown("### Kayıtlı EKG dalga formu")
    signal, signal_fs = _signal(selected)
    if signal.size and signal_fs > 0:
        x_values = np.arange(signal.size, dtype=float) / signal_fs
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=x_values,
            y=signal,
            mode="lines",
            name="EKG",
            line={"color": "#d5dce5", "width": 1.35},
            hovertemplate="%{x:.3f} s · %{y:.2f}<extra></extra>",
        ))
        fig.update_layout(
            height=390,
            margin={"l": 12, "r": 12, "t": 16, "b": 16},
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#0d1014",
            font={"color": "#dce2e9", "family": "Manrope, Arial, sans-serif"},
            xaxis_title="Zaman (s)",
            yaxis_title="EKG genliği / ADC",
            hovermode="x unified",
            showlegend=False,
            xaxis={"gridcolor": "#29313b", "zerolinecolor": "#46515f"},
            yaxis={"gridcolor": "#29313b", "zerolinecolor": "#46515f"},
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": True, "responsive": True})
        st.caption(
            f"Grafikte {len(signal):,} örnek gösteriliyor · kayıtlı örnekleme: {signal_fs:g} Hz · "
            f"süre: {len(signal) / signal_fs:.2f} sn."
        )
        csv_signal = pd.DataFrame({"Zaman (s)": x_values, "EKG örneği": signal})
        st.download_button(
            "Seçili EKG dalgasını CSV indir",
            data=csv_signal.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"spektral_nabiz_ekg_{selected.get('Sıra', selected_index + 1)}.csv",
            mime="text/csv",
            key="history_signal_download",
        )
    else:
        st.info("Bu kayıt eski sürümde oluşturulmuş; özet metrikleri mevcut ancak yeniden çizim için EKG dalga örnekleri saklanmamış.")

    st.markdown("### Ölçüm ayrıntıları")
    detail_columns = [column for column in SUMMARY_COLUMNS if column in selected]
    if "Grup Adı" not in detail_columns and "Grup Adı" in selected:
        detail_columns.insert(1, "Grup Adı")
    details = {column: selected.get(column) for column in detail_columns}
    st.dataframe(pd.DataFrame([details]), use_container_width=True, hide_index=True)

    if selected.get("Katılımcı Duygu Bildirimi"):
        st.markdown("**Katılımcı duygu bildirimi**")
        st.write(str(selected["Katılımcı Duygu Bildirimi"]))
    if selected.get("Bilimsel Not"):
        st.caption(str(selected["Bilimsel Not"]))

    st.markdown("### Arşiv özeti")
    summary_rows = []
    for row in reversed(records):
        summary_rows.append({key: row.get(key) for key in SUMMARY_COLUMNS if key in row})
    summary_df = pd.DataFrame(summary_rows)
    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Tüm ölçüm özetlerini CSV indir",
        data=summary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="spektral_nabiz_olcum_gecmisi.csv",
        mime="text/csv",
        key="history_summary_download",
    )

    with st.expander("Ölçüm arşivini sıfırla"):
        st.warning("Bu işlem kullanıcı hesabına ait bütün ölçüm geçmişini kalıcı olarak siler.")
        confirmed = st.checkbox("Tüm ölçüm kayıtlarının silinmesini onaylıyorum", key="history_delete_confirm")
        if st.button("Tüm geçmişi sil", disabled=not confirmed, type="secondary", key="history_delete_all"):
            try:
                save_subject_records(uid, [], st.session_state.get("auth_token"))
            except Exception as exc:
                st.error(f"Firebase arşivi silinemedi; kayıtlar korundu: {exc}")
            else:
                reset_records()
                st.session_state.pop("history_selected_index", None)
                st.success("Ölçüm geçmişi silindi.")
                st.rerun()
