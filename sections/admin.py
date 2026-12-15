"""Yalnızca Secrets allowlist'indeki doğrulanmış geliştirici hesaplarına açık yönetim özeti."""
from __future__ import annotations
import sys
import streamlit as st

from config import secret
from mailer import mail_configured
from voice_service import voice_config


def render(user: dict) -> None:
    if not user.get("is_admin"):
        st.error("Bu sayfa yalnızca yetkili geliştiricilere açıktır.")
        st.stop()

    st.subheader("Geliştirici Paneli")
    st.caption("Bu bölüm, yalnızca Streamlit Secrets içindeki ADMIN_EMAILS listesinde bulunan doğrulanmış hesaplarla açılır.")
    st.write(f"**Oturum:** {user.get('email', '—')} · **Rol:** Admin / Geliştirici")

    voice = voice_config()
    checks = [
        ("Firebase Web API", bool(secret("FIREBASE_API_KEY"))),
        ("Giriş yöntemi", True),
        ("ElevenLabs API anahtarı", bool(voice["has_key"])),
        ("ElevenLabs Voice ID", bool(voice["has_voice_id"])),
        ("Gmail SMTP", mail_configured()),
    ]
    st.markdown("#### Yapılandırma denetimi")
    st.caption("Kullanıcı ve yönetici girişi Firebase e-posta/şifre ile yapılır; Google OAuth etkinleştirildiyse Google girişi de kullanılabilir.")
    for label, ok in checks:
        st.write(("✅ " if ok else "⚠️ ") + label + (" tanımlı" if ok else " tanımlı değil"))

    st.markdown("#### Çalışma ortamı")
    a, b = st.columns(2)
    a.metric("Python", sys.version.split()[0])
    b.metric("ElevenLabs modeli", voice["model"])
    st.caption("Gizli anahtarlar bu ekranda hiçbir zaman gösterilmez. Firebase ölçüm geçmişi ve profili yalnızca oturum sahibinin UID alanında tutulur.")
    st.info("Yeni ESP32 akışı /device_streams/{group_id} yolunu ve project_members eşlemesini kullanır. Eski /gruplar yolu yalnızca eski veritabanı kuralları ayrıca izin veriyorsa okunabilir.")
