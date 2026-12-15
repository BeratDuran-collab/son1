import pandas as pd
import streamlit as st
from database import save_subject_records
from record_manager import reset_records


def render(uid: str) -> None:
    st.subheader("Grup / kişi bazlı geçmiş raporlar")
    records = st.session_state.subject_records
    if not records:
        st.info("Henüz kayıt yok. Analiz bölümünde bir ölçümü bitirince burada görünür.")
        return
    df = pd.DataFrame(records)
    st.dataframe(df, use_container_width=True)
    st.download_button("CSV raporunu indir", df.to_csv(index=False).encode("utf-8-sig"),
                       file_name="spektral_nabiz_rapor.csv", mime="text/csv")
    with st.expander("Tüm kayıtları sıfırla"):
        sure = st.checkbox("Tüm kayıtların kalıcı olarak silineceğini anlıyorum")
        if st.button("Kayıtları sil", disabled=not sure):
            try:
                save_subject_records(uid, [], st.session_state.auth_token)
            except Exception as exc:
                st.error(f"Bulut kaydı temizlenemedi; mevcut kayıtlar korundu: {exc}")
            else:
                reset_records()
                st.success("Tüm ölçüm kayıtları silindi.")
                st.rerun()
