import streamlit as st
import content


def render_hardware() -> None:
    st.subheader("ESP32, EKG sensörü ve veri hattı")
    with st.container(border=True):
        st.markdown(content.HARDWARE_MD)


def render_frequencies() -> None:
    st.subheader("Deneysel ses uyaranları")
    st.warning("Frekansların belirli duyguları tedavi ettiği veya fizyolojik sonuçları garanti ettiği bilimsel olarak kabul edilmiş değildir.")
    st.markdown(content.FREQ_INTRO_MD)
    cols = st.columns(2)
    for i, f in enumerate(content.FREQUENCIES):
        with cols[i % 2]:
            st.markdown(f"""<div class="sn-card"><div><span class="sn-hz">{f['hz']} Hz</span><span class="sn-chip">{f['tag']}</span></div>
<p><b>Popüler iddia:</b> {f['claim']}</p><p><b>Bilimsel durum:</b> {f['science']}</p><p><b>Projedeki rol:</b> {f['role']}</p></div>""",
                        unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(content.EVIDENCE_BOX_MD)
        st.markdown(content.FREQUENCY_GENERAL)


def render_science() -> None:
    st.subheader("Proje bilgileri ve bilimsel notlar")
    st.caption("Güncel sürüm: Zeta duygu bildirimi, kişisel Spotify müzik akışı, deneysel frekansların sınırları ve EKG analiz yaklaşımı.")
    with st.container(border=True):
        st.markdown(content.SCIENCE_MD)
