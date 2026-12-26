"""Encrypted persistent storage for the central Spotify owner credentials.

Uses a dedicated Supabase table; it does not read from or write to Firebase.
The refresh token is encrypted with a key derived from the server-only Spotify
client secret before it is sent to Supabase.
"""
from __future__ import annotations

import base64
import hashlib
from typing import Any

import requests
import streamlit as st
from cryptography.fernet import Fernet, InvalidToken


TABLE = "spotify_owner_credentials"
SLOT = "spektral-nabiz-owner"


class SpotifyOwnerStoreError(RuntimeError):
    """Safe, user-readable persistent credential storage error."""


def _secret(name: str) -> str:
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or "").strip()


def _settings() -> tuple[str, str]:
    url = _secret("SUPABASE_URL").rstrip("/")
    key = _secret("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise SpotifyOwnerStoreError(
            "Güvenli Spotify depolaması yapılandırılmamış. SUPABASE_URL ve "
            "SUPABASE_SERVICE_ROLE_KEY değerlerini Streamlit Secrets alanına ekleyin."
        )
    if not url.startswith("https://"):
        raise SpotifyOwnerStoreError("SUPABASE_URL güvenli HTTPS adresi olmalıdır.")
    return url, key


def storage_is_configured() -> bool:
    try:
        _settings()
        return True
    except SpotifyOwnerStoreError:
        return False


def _cipher(client_secret: str) -> Fernet:
    if not client_secret:
        raise SpotifyOwnerStoreError("Spotify Client Secret eksik; token şifreleme anahtarı türetilemiyor.")
    digest = hashlib.sha256(
        b"spektral-nabiz/spotify-owner-refresh/v1:" + client_secret.encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _headers(service_key: str, *, prefer: str | None = None) -> dict[str, str]:
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    return headers


def save_owner_credentials(refresh_token: str, user_id: str, client_secret: str) -> None:
    """Encrypt and upsert the single central owner credential record."""
    if not refresh_token or not user_id:
        raise SpotifyOwnerStoreError("Spotify hesap bilgileri eksik; güvenli kayıt yapılamadı.")
    url, service_key = _settings()
    encrypted = _cipher(client_secret).encrypt(refresh_token.encode("utf-8")).decode("ascii")
    response = requests.post(
        f"{url}/rest/v1/{TABLE}?on_conflict=slot",
        headers=_headers(service_key, prefer="resolution=merge-duplicates,return=minimal"),
        json={"slot": SLOT, "owner_user_id": user_id, "refresh_token_encrypted": encrypted},
        timeout=(5, 15),
    )
    if not response.ok:
        raise SpotifyOwnerStoreError(
            f"Spotify güvenli depoya kaydedilemedi (HTTP {response.status_code}). "
            "Supabase tablosunu ve service role anahtarını kontrol edin."
        )


def load_owner_credentials(client_secret: str) -> dict[str, str] | None:
    """Read and decrypt the owner credential; return None when not initialized."""
    url, service_key = _settings()
    response = requests.get(
        f"{url}/rest/v1/{TABLE}",
        headers=_headers(service_key),
        params={"slot": f"eq.{SLOT}", "select": "owner_user_id,refresh_token_encrypted", "limit": "2"},
        timeout=(5, 15),
    )
    if not response.ok:
        raise SpotifyOwnerStoreError(
            f"Spotify güvenli depo okunamadı (HTTP {response.status_code}). "
            "Supabase tablo erişimini kontrol edin."
        )
    rows: Any = response.json()
    if not rows:
        return None
    if not isinstance(rows, list) or len(rows) != 1:
        raise SpotifyOwnerStoreError("Spotify güvenli depoda tekil hesap kaydı doğrulanamadı.")
    row = rows[0]
    try:
        token = _cipher(client_secret).decrypt(
            str(row["refresh_token_encrypted"]).encode("ascii")
        ).decode("utf-8")
    except (KeyError, ValueError, InvalidToken, UnicodeError) as exc:
        raise SpotifyOwnerStoreError(
            "Spotify token kaydı çözülemedi. Client Secret değiştiyse merkezî hesabı yeniden yetkilendirin."
        ) from exc
    user_id = str(row.get("owner_user_id") or "")
    if not token or not user_id:
        raise SpotifyOwnerStoreError("Spotify güvenli depo kaydı eksik veya bozuk.")
    return {"refresh_token": token, "user_id": user_id}
