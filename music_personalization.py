"""Spotify catalog search, playlist creation and per-session personalization."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import statistics
import time
from datetime import datetime
from urllib.parse import urlencode

import numpy as np
import plotly.graph_objects as go
import requests
import streamlit as st
from content import FREQ_BY_HZ, FREQUENCIES

API = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
SCOPES = "playlist-modify-private playlist-modify-public"
PROFILE_VERSION = 1
MAX_PROFILE_BYTES = 64 * 1024
MAX_CATALOG_ITEMS = 300

GENRES = {
    "Türkçe Rap": ["turkish rap"], "Rap / Hip-Hop": ["rap", "hip-hop"],
    "Trap": ["trap"], "Drill": ["drill"], "Pop": ["pop"],
    "Türkçe Pop": ["turkish pop"], "Rock": ["rock"], "Alternative": ["alternative"],
    "Indie": ["indie"], "R&B / Soul": ["r-n-b"], "Lo-fi": ["lo-fi"],
    "Elektronik / EDM": ["edm", "electronic"], "House": ["house"],
    "Techno": ["techno"], "Klasik": ["classical"], "Jazz": ["jazz"],
    "Ambient": ["ambient"], "Metal": ["metal"], "Reggae": ["reggae"],
    "Latin": ["latin"], "Afrobeats": ["afrobeats"], "Country": ["country"],
    "Folk": ["folk"], "Türk Halk Müziği": ["turkish folk"],
    "Arabesk": ["arabesque"], "Soundtrack": ["soundtrack"],
    "Funk": ["funk"], "Disco": ["disco"], "Punk": ["punk"],
    "Gospel": ["gospel"], "Blues": ["blues"], "K-pop": ["k-pop"],
}
MOOD_TERMS = {
    "Sakinlik": ["ambient", "chill", "classical"],
    "Odak": ["lo-fi", "ambient", "instrumental"],
    "Enerji": ["edm", "rock", "hip-hop"],
    "Dengeli": ["indie", "pop", "r-n-b"],
    "Kendi tercihlerim": [],
}


class SpotifyIntegrationError(RuntimeError):
    """Expected, user-readable Spotify integration error."""


def _secret(key: str) -> str:
    try:
        value = st.secrets.get(key, "")
    except Exception:
        value = ""
    return str(value or os.environ.get(key, "") or "").strip()


def _config() -> tuple[str, str, str]:
    return _secret("SPOTIFY_CLIENT_ID"), _secret("SPOTIFY_CLIENT_SECRET"), _secret("SPOTIFY_REDIRECT_URI")


def _spotify_fernet(client_secret: str) -> Fernet:
    """Derive a per-app encryption key without storing Spotify tokens in plaintext."""
    digest = hashlib.sha256(("spektral-nabiz:spotify-refresh:v1:" + client_secret).encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _persist_refresh_token(refresh_token: str, client_secret: str) -> None:
    uid = str(st.session_state.get("sn_spotify_owner_uid") or "")
    firebase_token = str(st.session_state.get("sn_spotify_firebase_token") or "")
    if not uid or not firebase_token or not refresh_token:
        raise SpotifyIntegrationError("Spotify bağlantısını kalıcı kaydetmek için Spektral Nabız oturumu gerekli.")
    encrypted = _spotify_fernet(client_secret).encrypt(refresh_token.encode("utf-8")).decode("ascii")
    update_profile(uid, firebase_token, {"spotify_refresh_token_enc": encrypted})
    st.session_state["sn_spotify_restore_checked_uid"] = uid


def _restore_saved_refresh_token(client_secret: str) -> bool:
    uid = str(st.session_state.get("sn_spotify_owner_uid") or "")
    firebase_token = str(st.session_state.get("sn_spotify_firebase_token") or "")
    if not uid or not firebase_token:
        return False
    if st.session_state.get("sn_spotify_restore_checked_uid") == uid:
        return isinstance(st.session_state.get("sn_spotify_user_token"), dict)
    st.session_state["sn_spotify_restore_checked_uid"] = uid
    profile = get_profile(uid, firebase_token)
    encrypted = str(profile.get("spotify_refresh_token_enc") or "")
    if not encrypted:
        return False
    try:
        refresh = _spotify_fernet(client_secret).decrypt(encrypted.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeError):
        st.session_state["sn_spotify_notice"] = "Kayıtlı Spotify bağlantısı doğrulanamadı. Lütfen hesabı yeniden bağlayın."
        return False
    st.session_state["sn_spotify_user_token"] = {"access_token": "", "refresh_token": refresh, "expires_at": 0}
    return True


def _payload(response: requests.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def _check_response(response: requests.Response, data: dict) -> None:
    if response.ok:
        return
    if response.status_code == 429:
        error = data.get("error", {})
        reason = error.get("reason") if isinstance(error, dict) else None
        if reason == "QUOTA_EXCEEDED":
            raise SpotifyIntegrationError(
                "Spotify uygulamasının geliştirici kotası doldu (QUOTA_EXCEEDED). "
                "Bu kota zaman penceresi boyunca yenilenene kadar yeni katalog isteği göndermeyin."
            )
        retry = str(response.headers.get("Retry-After", "")).strip()
        suffix = f" Yeniden denemeden önce {retry} saniye bekleyin." if retry.isdigit() else ""
        raise SpotifyIntegrationError("Spotify istek hız sınırına ulaşıldı." + suffix)
    if response.status_code == 401:
        raise SpotifyIntegrationError(
            "Spotify kimlik doğrulaması başarısız (401). Client ID/Client Secret eşleşmesini, "
            "OAuth belirtecinin süresini ve yeniden yetkilendirme durumunu kontrol edin."
        )
    if response.status_code == 403:
        raise SpotifyIntegrationError(
            "Spotify isteği yetki nedeniyle reddedildi (403). Personal erişim katmanında "
            "uygulama sahibinin Premium hesabı, izin verilen kullanıcı listesi ve "
            "playlist-modify-private / playlist-modify-public izinleri gerekir. "
            "Bu uygulama herkese açık son kullanıcı entegrasyonu olacaksa Business erişimi "
            "için Spotify onayı gerekebilir. Hesap bağlamak tek başına erişim katmanı kısıtını kaldırmaz."
        )
    if response.status_code == 404:
        raise SpotifyIntegrationError("Spotify kataloğunda bu kayıt bulunamadı.")
    err = data.get("error", {})
    message = err.get("message", "") if isinstance(err, dict) else str(err or "")
    raise SpotifyIntegrationError(f"Spotify API hatası (HTTP {response.status_code}): {str(message)[:160] or 'İstek tamamlanamadı.'}")


def _owner_setup_callback(client_id: str, client_secret: str, redirect_uri: str, is_admin: bool) -> None:
    """One-time admin-only OAuth bootstrap for the central project Spotify account."""
    try:
        code = st.query_params.get("code")
        state = st.query_params.get("state")
        error = st.query_params.get("error")
    except Exception:
        return
    if not code and not error:
        return
    if not is_admin:
        st.session_state["sn_spotify_notice"] = "Merkezî Spotify yetkilendirmesi yalnızca proje yöneticisi tarafından yapılabilir."
        _clear_callback_params()
        return
    if error:
        st.session_state["sn_spotify_notice"] = "Spotify yetkilendirmesi iptal edildi."
        _clear_callback_params()
        return
    if not state or not _valid_oauth_state(str(state), client_secret):
        st.session_state["sn_spotify_notice"] = "Spotify güvenlik doğrulaması başarısız veya süresi dolmuş. Yeniden deneyin."
        _clear_callback_params()
        return
    try:
        response = requests.post(TOKEN_URL, auth=(client_id, client_secret),
            data={"grant_type": "authorization_code", "code": str(code), "redirect_uri": redirect_uri}, timeout=(4, 12))
        data = _payload(response)
        _check_response(response, data)
        access, refresh = str(data.get("access_token") or ""), str(data.get("refresh_token") or "")
        if not access or not refresh:
            raise SpotifyIntegrationError("Spotify yenileme anahtarı döndürmedi.")
        profile = _api("GET", "/me", access)
        owner_id = str(profile.get("id") or "")
        if not owner_id:
            raise SpotifyIntegrationError("Spotify hesap kimliği doğrulanamadı.")
        st.session_state["sn_spotify_owner_setup_refresh"] = refresh
        st.session_state["sn_spotify_owner_setup_user_id"] = owner_id
        st.session_state["sn_spotify_notice"] = "Merkezî Spotify hesabı doğrulandı. Aşağıdaki iki değeri yalnızca Streamlit Secrets alanına kaydedin."
    except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
        st.session_state["sn_spotify_notice"] = "Merkezî Spotify kurulumu başarısız: " + str(exc)
    finally:
        _clear_callback_params()

def _owner_token(client_id: str, client_secret: str) -> str | None:
    """Return an access token for the centrally configured Spektral Nabız Spotify account."""
    refresh = _secret("SPOTIFY_OWNER_REFRESH_TOKEN")
    if not refresh:
        return None
    cached = st.session_state.get("sn_spotify_owner_token")
    if isinstance(cached, dict) and cached.get("access_token") and float(cached.get("expires_at") or 0) > time.time() + 45:
        return str(cached["access_token"])
    response = requests.post(TOKEN_URL, auth=(client_id, client_secret),
        data={"grant_type": "refresh_token", "refresh_token": refresh}, timeout=(4, 12))
    data = _payload(response)
    _check_response(response, data)
    access = str(data.get("access_token") or "")
    if not access:
        raise SpotifyIntegrationError("Merkezî Spotify erişim anahtarı yenilenemedi.")
    profile = _api("GET", "/me", access)
    expected_id = _secret("SPOTIFY_OWNER_USER_ID")
    if expected_id and str(profile.get("id") or "") != expected_id:
        raise SpotifyIntegrationError("Spotify yetkilendirmesi beklenen Spektral Nabız hesabına ait değil.")
    st.session_state["sn_spotify_owner_token"] = {"access_token": access, "expires_at": time.time() + max(60, int(data.get("expires_in") or 3600)) - 60}
    return access


def _owner_api(method: str, endpoint: str, client_id: str, client_secret: str, body: dict | None = None) -> dict:
    token = _owner_token(client_id, client_secret)
    if not token:
        raise SpotifyIntegrationError("Merkezî Spotify hesabı henüz yetkilendirilmedi. Proje yöneticisi kurulum adımını tamamlamalı.")
    return _api(method, endpoint, token, body=body)


def _frequency_tracks(client_id: str, client_secret: str, frequencies: list[int]) -> tuple[list[dict], list[int]]:
    """Only accept existing Spotify tracks whose title or album explicitly names the selected Hz."""
    found, missing, seen = [], [], set()
    for hz in list(dict.fromkeys(int(value) for value in frequencies if int(value) > 0))[:8]:
        candidates = []
        for query in (f"{hz} Hz", f"{hz}Hz"):
            candidates.extend(_track_search(client_id, client_secret, query))
        pattern = re.compile(rf"(?<!\\d){hz}\\s*hz(?![a-z])", re.IGNORECASE)
        exact = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            album = item.get("album") if isinstance(item.get("album"), dict) else {}
            if not pattern.search(str(item.get("name") or "") + " " + str(album.get("name") or "")):
                continue
            track_id = str(item.get("id") or "")
            if track_id and track_id not in seen:
                seen.add(track_id)
                exact.append(item)
        selected = select_tracks(exact, [], target_count=2)
        if selected:
            found.extend(selected)
        else:
            missing.append(hz)
    return found, missing

@st.cache_data(ttl=3300, show_spinner=False)
def _app_token(client_id: str, client_secret: str) -> str:
    response = requests.post(
        TOKEN_URL,
        auth=(client_id, client_secret),
        data={"grant_type": "client_credentials"},
        timeout=(4, 12),
    )
    data = _payload(response)
    _check_response(response, data)
    token = str(data.get("access_token") or "")
    if not token:
        raise SpotifyIntegrationError("Spotify katalog erişim anahtarı alınamadı.")
    return token


def _api(method: str, endpoint: str, token: str, *, params: dict | None = None, body: dict | None = None) -> dict:
    response = requests.request(
        method,
        API + endpoint,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        params=params,
        json=body,
        timeout=(4, 15),
    )
    data = _payload(response)
    _check_response(response, data)
    return data


@st.cache_data(ttl=600, show_spinner=False)
def _artist_search(client_id: str, client_secret: str, query: str, offset: int) -> list[dict]:
    token = _app_token(client_id, client_secret)
    data = _api(
        "GET", "/search", token,
        params={"q": query, "type": "artist", "limit": 10, "offset": offset, "market": "TR"},
    )
    rows = data.get("artists", {}).get("items", [])
    result = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("id") or not row.get("name"):
            continue
        result.append({
            "id": str(row["id"]),
            "name": str(row["name"])[:120],
            "genres": [str(value)[:60] for value in row.get("genres", [])[:20] if value],
            "url": str(row.get("external_urls", {}).get("spotify") or ""),
        })
    return result


@st.cache_data(ttl=300, show_spinner=False)
def _track_search(client_id: str, client_secret: str, query: str) -> list[dict]:
    token = _app_token(client_id, client_secret)
    data = _api(
        "GET", "/search", token,
        params={"q": query, "type": "track", "limit": 10, "offset": 0, "market": "TR"},
    )
    rows = data.get("tracks", {}).get("items", [])
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _clear_callback_params() -> None:
    for key in ("code", "state", "error", "error_description"):
        try:
            if key in st.query_params:
                del st.query_params[key]
        except Exception:
            pass


def _signed_oauth_state(client_secret: str) -> str:
    timestamp = str(int(time.time())).encode('ascii')
    signature = hmac.new(client_secret.encode('utf-8'), timestamp, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(timestamp + b'.' + signature).decode('ascii').rstrip('=')

def _valid_oauth_state(value: str, client_secret: str) -> bool:
    try:
        raw = base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
        timestamp_raw, signature = raw.split(b'.', 1)
        age = time.time() - int(timestamp_raw.decode('ascii'))
        expected = hmac.new(client_secret.encode('utf-8'), timestamp_raw, hashlib.sha256).digest()
        return -30 <= age <= 600 and hmac.compare_digest(signature, expected)
    except (ValueError, TypeError, UnicodeError):
        return False

def _auth_callback(client_id: str, client_secret: str, redirect_uri: str) -> None:
    try:
        code = st.query_params.get('code')
        returned_state = st.query_params.get('state')
        auth_error = st.query_params.get('error')
    except Exception:
        return
    if not code and not auth_error:
        return
    if auth_error:
        st.session_state['sn_spotify_notice'] = 'Spotify bağlantısı tamamlanmadı veya iptal edildi.'
        _clear_callback_params()
        return
    # İmzalı state, Spotify dönüşünde Streamlit oturumu yenilense de doğrulanabilir.
    if not returned_state or not _valid_oauth_state(str(returned_state), client_secret):
        st.session_state['sn_spotify_notice'] = 'Spotify güvenlik doğrulaması başarısız veya süresi dolmuş. Yeniden bağlanın.'
        _clear_callback_params()
        return
    try:
        response = requests.post(TOKEN_URL, auth=(client_id, client_secret),
            data={'grant_type': 'authorization_code', 'code': str(code), 'redirect_uri': redirect_uri}, timeout=(4, 12))
        data = _payload(response)
        _check_response(response, data)
        access, refresh = str(data.get('access_token') or ''), str(data.get('refresh_token') or '')
        if not access or not refresh:
            raise SpotifyIntegrationError('Spotify kullanıcı token yanıtı eksik.')
        st.session_state['sn_spotify_user_token'] = {'access_token': access, 'refresh_token': refresh,
            'expires_at': time.time() + max(60, int(data.get('expires_in') or 3600)) - 60}
        try:
            _persist_refresh_token(refresh, client_secret)
            st.session_state['sn_spotify_notice'] = 'Spotify hesabı başarıyla bağlandı ve güvenli biçimde kaydedildi.'
        except Exception as exc:
            st.session_state['sn_spotify_notice'] = f'Spotify bağlandı ancak kalıcı kaydedilemedi: {str(exc)[:180]}'
    except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
        st.session_state['sn_spotify_notice'] = f'Spotify bağlantısı başarısız: {exc}'
    finally:
        _clear_callback_params()

def _auth_url(client_id: str, client_secret: str, redirect_uri: str) -> str:
    state = _signed_oauth_state(client_secret)
    query = urlencode({'client_id': client_id, 'response_type': 'code', 'redirect_uri': redirect_uri,
        'scope': SCOPES, 'state': state, 'show_dialog': 'false'})
    return AUTHORIZE_URL + '?' + query

def _refresh_token(client_id: str, client_secret: str) -> str:
    token_data = st.session_state.get("sn_spotify_user_token")
    if not isinstance(token_data, dict) or not token_data.get("refresh_token"):
        st.session_state.pop("sn_spotify_user_token", None)
        raise SpotifyIntegrationError("Spotify oturumu sona erdi. Hesabı yeniden bağlayın.")
    response = requests.post(
        TOKEN_URL,
        auth=(client_id, client_secret),
        data={"grant_type": "refresh_token", "refresh_token": token_data["refresh_token"]},
        timeout=(4, 12),
    )
    data = _payload(response)
    _check_response(response, data)
    access = str(data.get("access_token") or "")
    if not access:
        raise SpotifyIntegrationError("Spotify erişim anahtarı yenilenemedi.")
    token_data["access_token"] = access
    if data.get("refresh_token"):
        token_data["refresh_token"] = str(data["refresh_token"])
    token_data["expires_at"] = time.time() + max(60, int(data.get("expires_in") or 3600)) - 60
    st.session_state["sn_spotify_user_token"] = token_data
    if token_data.get("refresh_token"):
        try:
            _persist_refresh_token(str(token_data["refresh_token"]), client_secret)
        except Exception as exc:
            st.session_state["sn_spotify_notice"] = f"Spotify oturumu yenilendi ancak kalıcı kayıt güncellenemedi: {str(exc)[:160]}"
    return access


def _user_token(client_id: str, client_secret: str) -> str | None:
    data = st.session_state.get("sn_spotify_user_token")
    if not isinstance(data, dict):
        _restore_saved_refresh_token(client_secret)
        data = st.session_state.get("sn_spotify_user_token")
    if not isinstance(data, dict):
        return None
    if data.get("access_token") and float(data.get("expires_at") or 0) > time.time() + 45:
        return str(data["access_token"])
    try:
        return _refresh_token(client_id, client_secret)
    except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError):
        st.session_state.pop("sn_spotify_user_token", None)
        return None


def _user_api(method: str, endpoint: str, client_id: str, client_secret: str, body: dict | None = None) -> dict:
    token = _user_token(client_id, client_secret)
    if not token:
        raise SpotifyIntegrationError("Önce Spotify hesabınızı bağlayın.")
    try:
        return _api(method, endpoint, token, body=body)
    except SpotifyIntegrationError as exc:
        if "erişimi reddedildi" not in str(exc).lower():
            raise
        token = _refresh_token(client_id, client_secret)
        return _api(method, endpoint, token, body=body)


def _query_text(text: str) -> str:
    return " ".join(str(text or "").replace('"', " ").replace("\\", " ").split())[:80]


def build_query_plan(
    favorite_artists: list[str],
    preferred_genres: list[str],
    excluded_genres: list[str],
    listening_goal: str,
    language: str = "Karışık",
    custom_terms: str = "",
    emotion_text: str = "",
) -> tuple[list[str], list[str]]:
    """Build bounded Spotify queries from artist preferences and self-reported mood."""
    excluded = set(excluded_genres)
    negative = " ".join(f"NOT genre:{term.replace(' ', '-')}" for name in excluded for term in GENRES.get(name, []))
    artist_queries = []
    for name in favorite_artists:
        clean = _query_text(name)
        if clean:
            query = f"artist:{clean}"
            if negative:
                query += " " + negative
            artist_queries.append(query)
    genre_queries = []
    for name in preferred_genres:
        if name in excluded:
            continue
        for term in GENRES.get(name, []):
            query = f"genre:{term.replace(' ', '-')}"
            if negative:
                query += " " + negative
            genre_queries.append(query)
    language_term = {"Türkçe": "Turkish", "İngilizce": "English", "Karışık": ""}.get(language, "")
    extra = _query_text(custom_terms)
    suffix = " ".join(part for part in (language_term, extra) if part)
    preference = list(dict.fromkeys(artist_queries + genre_queries))
    if suffix:
        preference = [f"{query} {suffix}" for query in preference]
    # Use the participant's own mood text as the primary listening context.
    # The optional listening goal remains available as an override in advanced settings.
    folded_emotion = str(emotion_text or "").casefold().translate(str.maketrans({
        "ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c"
    }))
    emotion_map = (
        (("gergin", "ofkeli", "sinirli", "stres", "gerildim"), ["ambient", "chill", "acoustic"]),
        (("kayg", "endise", "tedirgin", "huzursuz", "panik"), ["ambient", "chill", "classical"]),
        (("odak", "konsantre", "calis", "dikkat"), ["lo-fi", "ambient", "instrumental"]),
        (("mutlu", "neseli", "keyif", "enerjik", "coskulu"), ["pop", "dance", "indie"]),
        (("uzgun", "yorgun", "bitkin", "mutsuz", "keyifsiz"), ["acoustic", "indie", "chill"]),
        (("sakin", "rahat", "huzurlu", "dingin"), ["ambient", "chill", "classical"]),
    )
    mood_terms = next(
        (terms for keywords, terms in emotion_map if any(word in folded_emotion for word in keywords)),
        MOOD_TERMS.get(listening_goal, []),
    )
    mood_queries = []
    for term in mood_terms:
        query = f"genre:{term.replace(' ', '-')}"
        if negative:
            query += " " + negative
        if suffix:
            query += " " + suffix
        mood_queries.append(query)
    mood_queries.extend(artist_queries[:4])
    return preference[:12], list(dict.fromkeys(mood_queries))[:12]


def select_tracks(items: list[dict], excluded_artists: list[str], target_count: int = 50, target_duration_ms: int | None = None) -> list[dict]:
    blocked = {str(item).strip().casefold() for item in excluded_artists if str(item).strip()}
    selected, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        uri, track_id = str(item.get("uri") or ""), str(item.get("id") or "")
        if not uri.startswith("spotify:track:") or not track_id or track_id in seen:
            continue
        if item.get("is_playable") is False or item.get("is_local") is True:
            continue
        artists = item.get("artists") if isinstance(item.get("artists"), list) else []
        names = [str(artist.get("name") or "").strip() for artist in artists if isinstance(artist, dict)]
        if any(name.casefold() in blocked for name in names if name):
            continue
        seen.add(track_id)
        selected.append({
            "id": track_id,
            "uri": uri,
            "name": str(item.get("name") or "Bilinmeyen parça")[:150],
            "artists": names[:8],
            "url": str(item.get("external_urls", {}).get("spotify") or ""),
            "duration_ms": max(0, int(item.get("duration_ms") or 0)),
        })
        if (target_duration_ms is not None and sum(row.get("duration_ms", 0) for row in selected) >= max(300000, int(target_duration_ms))) or len(selected) >= max(1, min(int(target_count), 50)):
            break
    return selected


def _collect_tracks(queries: list[str], client_id: str, client_secret: str, excluded: list[str], target_duration_ms: int = 1800000) -> list[dict]:
    candidates = []
    for query in queries[:12]:
        candidates.extend(_track_search(client_id, client_secret, query))
        selected = select_tracks(candidates, excluded, 50, target_duration_ms)
        if sum(row.get('duration_ms', 0) for row in selected) >= max(300000, int(target_duration_ms)):
            return selected
    return select_tracks(candidates, excluded, target_duration_ms)


def _create_playlist(client_id: str, client_secret: str, name: str, description: str, tracks: list[dict], public: bool) -> dict:
    """Create the playlist on the centrally authorized Spektral Nabız Spotify account."""
    uris = list(dict.fromkeys(str(row.get("uri") or "") for row in tracks[:50]
        if str(row.get("uri") or "").startswith("spotify:track:")))
    if not uris:
        raise SpotifyIntegrationError("Tercihlerle eşleşen oynatılabilir Spotify parçası bulunamadı.")
    playlist = _owner_api("POST", "/me/playlists", client_id, client_secret,
        {"name": name[:100], "description": description[:300], "public": bool(public)})
    playlist_id = str(playlist.get("id") or "")
    if not playlist_id:
        raise SpotifyIntegrationError("Spotify çalma listesi kimliği döndürmedi.")
    _owner_api("POST", f"/playlists/{playlist_id}/items", client_id, client_secret, {"uris": uris})
    url = str(playlist.get("external_urls", {}).get("spotify") or f"https://open.spotify.com/playlist/{playlist_id}")
    return {"name": name, "url": url, "count": len(uris)}


def _num(value) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _heart_profile(metrics: dict | None) -> None:
    records = st.session_state.get("subject_records", [])
    if not isinstance(records, (list, tuple)):
        records = []
    history = []
    for row in records:
        if not isinstance(row, dict) or bool(row.get("Sentetik")):
            continue
        if str(row.get("Ölçüm Geçerliliği") or "").strip().casefold() != "geçerli":
            continue
        bpm = _num(row.get("BPM"))
        if bpm is None:
            continue
        history.append({
            "date": str(row.get("Kayıt Zamanı") or row.get("Sıra") or ""),
            "bpm": bpm,
            "rmssd": _num(row.get("RMSSD (ms)")),
        })
    history.sort(key=lambda row: row["date"])
    history = history[-120:]
    period = st.selectbox(
        "Kişisel kalp profili dönemi",
        ["Son 24 saat", "Son 7 gün", "Son 30 gün", "Son 90 gün", "Tüm kayıtlar"],
        key="sn_music_history_period",
    )
    period_seconds = {
        "Son 24 saat": 24 * 60 * 60,
        "Son 7 gün": 7 * 24 * 60 * 60,
        "Son 30 gün": 30 * 24 * 60 * 60,
        "Son 90 gün": 90 * 24 * 60 * 60,
    }.get(period)
    if period_seconds is not None:
        cutoff = time.time() - period_seconds
        filtered = []
        for item in history:
            try:
                stamp = datetime.fromisoformat(item["date"].replace("Z", "+00:00")).timestamp()
            except (TypeError, ValueError, OverflowError):
                continue
            if stamp >= cutoff:
                filtered.append(item)
        history = filtered
    bpm_vals = [row["bpm"] for row in history]
    hrv_vals = [row["rmssd"] for row in history if row["rmssd"] is not None]
    bpm_base = statistics.median(bpm_vals) if len(bpm_vals) >= 3 else None
    hrv_base = statistics.median(hrv_vals) if len(hrv_vals) >= 3 else None
    current_bpm = _num((metrics or {}).get("bpm"))
    current_hrv = _num((metrics or {}).get("rmssd_ms"))
    one, two, three = st.columns(3)
    one.metric("Kişisel BPM referansı", f"{bpm_base:.1f}" if bpm_base is not None else "Veri birikiyor",
               delta=f"{current_bpm - bpm_base:+.1f} BPM" if current_bpm is not None and bpm_base is not None else None)
    two.metric("Kişisel RMSSD referansı", f"{hrv_base:.1f} ms" if hrv_base is not None else "Veri birikiyor",
               delta=f"{current_hrv - hrv_base:+.1f} ms" if current_hrv is not None and hrv_base is not None else None)
    three.metric("Kullanılabilir geçmiş", f"{len(history)} kayıt")
    if len(history) < 3:
        st.caption("Kişisel referans, en az üç gerçek ve geçerli ölçüm bulunduğunda hesaplanır; bu klinik eşik değildir.")
    if len(history) >= 2:
        figure = go.Figure()
        labels = [row["date"][-16:] for row in history]
        figure.add_trace(go.Scatter(x=labels, y=[row["bpm"] for row in history], mode="lines+markers",
                                    name="BPM", line={"color": "#c4cbd3", "width": 2.3},
                                    marker={"size": 6, "color": "#e5e7eb", "line": {"color": "#7b828b", "width": 1}}))
        hrv = [row for row in history if row["rmssd"] is not None]
        if hrv:
            figure.add_trace(go.Scatter(x=[row["date"][-16:] for row in hrv], y=[row["rmssd"] for row in hrv],
                                        mode="lines+markers", name="RMSSD", yaxis="y2",
                                        line={"color": "#c3c9d0", "width": 2}))
        figure.update_layout(
            height=300, margin={"l": 18, "r": 24, "t": 30, "b": 48},
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0e1115",
            font={"color": "#e5e7eb", "family": "Manrope, Arial, sans-serif", "size": 11},
            hovermode="x unified", legend={"orientation": "h", "y": 1.12, "x": 0},
            xaxis={"gridcolor": "#292e35", "zeroline": False},
            yaxis={"title": "BPM", "gridcolor": "rgba(110,155,195,.14)", "zeroline": False},
            yaxis2={"title": "RMSSD (ms)", "overlaying": "y", "side": "right", "showgrid": False, "zeroline": False},
        )
        st.plotly_chart(figure, width="stretch", config={"displayModeBar": False, "responsive": True})
    else:
        st.info("Kişisel gelişim grafiği, yeterli ölçüm geçmişi oluştuğunda görüntülenir.")


def _profile_data(catalog: dict, liked: list[str], blocked: list[str]) -> dict:
    def rows(ids):
        return [{"id": str(item_id), "name": str(catalog[item_id].get("name") or "")[:120],
                 "genres": list(catalog[item_id].get("genres") or [])[:20]}
                for item_id in ids if item_id in catalog]
    return {
        "version": PROFILE_VERSION,
        "liked_artists": rows(liked),
        "excluded_artists": rows(blocked),
        "liked_genres": list(st.session_state.get("sn_music_liked_genres", [])),
        "excluded_genres": list(st.session_state.get("sn_music_excluded_genres", [])),
        "custom_terms": str(st.session_state.get("sn_music_custom_terms") or "")[:200],
        "language": str(st.session_state.get("sn_music_language") or "Karışık"),
        "list_mode": str(st.session_state.get("sn_music_list_mode") or "Her iki listeyi oluştur"),
        "listening_goal": str(st.session_state.get("sn_music_goal") or "Dengeli"),
        "frequency": str(st.session_state.get("sn_music_frequency") or "Otomatik"),
        "track_count": int(st.session_state.get("sn_music_track_count") or 30),
        "playlist_public": bool(st.session_state.get("sn_music_public", False)),
    }


def _apply_profile(data: dict, catalog: dict) -> None:
    if not isinstance(data, dict) or data.get("version") != PROFILE_VERSION:
        raise ValueError("Tercih profili biçimi veya sürümü desteklenmiyor.")
    for field, key in (("liked_artists", "sn_music_liked_artist_ids"), ("excluded_artists", "sn_music_excluded_artist_ids")):
        rows = data.get(field, [])
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("Sanatçı tercihleri geçersiz.")
        chosen = []
        for row in rows:
            if not isinstance(row, dict) or not row.get("id") or not row.get("name"):
                continue
            artist_id = str(row["id"])[:100]
            catalog[artist_id] = {"id": artist_id, "name": str(row["name"])[:120],
                                  "genres": [str(value)[:60] for value in row.get("genres", [])[:20]],
                                  "url": ""}
            chosen.append(artist_id)
        st.session_state[key] = chosen
    valid = set(GENRES)
    for field, key in (("liked_genres", "sn_music_liked_genres"), ("excluded_genres", "sn_music_excluded_genres")):
        values = data.get(field, [])
        if not isinstance(values, list):
            raise ValueError("Müzik türü tercihleri geçersiz.")
        st.session_state[key] = [value for value in values if value in valid][:len(valid)]
    modes = {"Sanatçı ve tür ağırlıklı", "Dinleme hedefi + tercihlerim", "Her iki listeyi oluştur"}
    goals = set(MOOD_TERMS)
    frequencies = {"Otomatik"} | {f'{row["hz"]} Hz · {row["tag"]}' for row in FREQUENCIES}
    mode, goal, freq = data.get("list_mode"), data.get("listening_goal"), data.get("frequency")
    st.session_state["sn_music_custom_terms"] = str(data.get("custom_terms") or "")[:200]
    st.session_state["sn_music_language"] = data.get("language") if data.get("language") in {"Türkçe", "İngilizce", "Karışık"} else "Karışık"
    st.session_state["sn_music_list_mode"] = mode if mode in modes else "Her iki listeyi oluştur"
    st.session_state["sn_music_goal"] = goal if goal in goals else "Dengeli"
    st.session_state["sn_music_frequency"] = freq if freq in frequencies else "Otomatik"
    try:
        st.session_state["sn_music_track_count"] = max(10, min(50, int(data.get("track_count", 30))))
    except (TypeError, ValueError):
        st.session_state["sn_music_track_count"] = 30
    st.session_state["sn_music_public"] = bool(data.get("playlist_public", False))


def render_personalization_panel(metrics: dict | None = None, recommendation=None, user: dict | None = None) -> None:
    """Duygu ve Spotify tercihlerini merkezî Spektral Nabız hesabında kişiselleştirir."""
    client_id, client_secret, redirect_uri = _config()
    user = user if isinstance(user, dict) else {}
    is_admin = bool(user.get("is_admin"))
    if client_id and client_secret and redirect_uri:
        _owner_setup_callback(client_id, client_secret, redirect_uri, is_admin)

    with st.container(key="sn-spotify-panel"):
        notice = st.session_state.pop("sn_spotify_notice", None)
        if notice:
            (st.success if "başarıyla" in notice.lower() else st.warning)(notice)

        st.markdown("#### Spotify")
        if is_admin and st.session_state.get("sn_spotify_owner_setup_refresh"):
            st.warning("Bu gizli anahtarı yalnızca Streamlit Cloud → Settings → Secrets alanına kaydedin. Depoya veya sohbet mesajlarına koymayın.")
            st.code("SPOTIFY_OWNER_REFRESH_TOKEN = \\\"" + str(st.session_state["sn_spotify_owner_setup_refresh"]) + "\\\"\n" +
                    "SPOTIFY_OWNER_USER_ID = \\\"" + str(st.session_state.get("sn_spotify_owner_setup_user_id") or "") + "\\\"")
        frequency_result = st.session_state.get("zeta_self_report_result") or {}
        frequency_note = ""
        if isinstance(frequency_result, dict) and frequency_result.get("status") == "ok":
            frequency_hz = int(frequency_result.get("hz") or 0)
            frequency_label = str(frequency_result.get("label") or "Duygu bildirimi")
            if frequency_hz > 0:
                frequency_note = f"Frekans referansı: {frequency_hz} Hz ({frequency_label})."
                st.markdown(f"**Frekans referansı · {frequency_hz} Hz**")
                st.caption("Parçalar duygu bildiriminin müzikal temaları ve seçtiğin sanatçıya göre eşleştirilir. Hz değeri Spotify şarkısına eklenmez; ayrı bir ses bileşeni değildir.")
        if not client_id or not client_secret or not redirect_uri:
            st.info("Spotify bağlantısı henüz yapılandırılmamış. Gerekli değerleri Streamlit Secrets bölümünden ekleyin.")
            return

        try:
            connected = bool(_owner_token(client_id, client_secret))
        except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
            connected = False
            st.warning(f"Merkezî Spotify hesabına erişilemedi: {exc}")
        status_col, action_col = st.columns([1.45, 1])
        with status_col:
            st.caption("Bütün listeler Spektral Nabız'ın merkezî Spotify hesabında oluşturulur.")
            st.markdown("**Merkezî hesap hazır**" if connected else "**Merkezî hesap kurulumu bekleniyor**")
        with action_col:
            if connected:
                st.caption("Kullanıcının kendi Spotify hesabını bağlaması gerekmez.")
            elif is_admin:
                st.link_button("Spektral Nabız Spotify hesabını bir kez yetkilendir", _auth_url(client_id, client_secret, redirect_uri), width="stretch")
            else:
                st.caption("Spotify kurulumu proje yöneticisi tarafından tamamlanıyor.")

        catalog = st.session_state.setdefault("sn_music_artist_catalog", {})
        if not isinstance(catalog, dict):
            catalog = {}
            st.session_state["sn_music_artist_catalog"] = catalog

        with st.form("sn_music_artist_search_form", clear_on_submit=False):
            search_col, button_col = st.columns([3, 1])
            with search_col:
                query = st.text_input(
                    "Sanatçı ara", placeholder="Sanatçı adı (ör. Yung Ouzo)",
                    key="sn_music_artist_query_input", label_visibility="collapsed"
                )
            with button_col:
                submitted = st.form_submit_button("Ara", use_container_width=True)

        if submitted:
            cleaned = _query_text(query)
            if len(cleaned) < 2:
                st.warning("En az iki karakter gir.")
            else:
                st.session_state["sn_music_artist_query"] = cleaned
                st.session_state["sn_music_artist_offset"] = 0

        active_query = str(st.session_state.get("sn_music_artist_query") or "")
        if active_query:
            offset = max(0, min(990, int(st.session_state.get("sn_music_artist_offset", 0) or 0)))
            try:
                result = _artist_search(client_id, client_secret, active_query, offset)
                for artist in result:
                    catalog[artist["id"]] = artist
                if result:
                    st.caption(f"{len(result)} sonuç")
                    if len(result) >= 10 or offset > 0:
                        prev_col, next_col = st.columns(2)
                        with prev_col:
                            if st.button("Önceki", key="sn_music_prev", disabled=offset <= 0, use_container_width=True):
                                st.session_state["sn_music_artist_offset"] = max(0, offset - 10)
                                st.rerun()
                        with next_col:
                            if st.button("Sonraki", key="sn_music_next", disabled=len(result) < 10 or offset >= 990, use_container_width=True):
                                st.session_state["sn_music_artist_offset"] = min(990, offset + 10)
                                st.rerun()
                else:
                    st.caption("Sanatçı bulunamadı; farklı yazım dene.")
            except (requests.RequestException, SpotifyIntegrationError) as exc:
                st.warning(str(exc))

        artist_ids = list(catalog)
        label_for = lambda artist_id: str(catalog.get(str(artist_id), {}).get("name") or artist_id)
        liked = st.multiselect(
            "Sanatçıların", options=artist_ids, format_func=label_for,
            key="sn_music_liked_artist_ids", placeholder="Sanatçı seç (birden fazla seçebilirsin)"
        )

        with st.expander("İsteğe bağlı tercihler", expanded=False):
            _heart_profile(metrics)
            st.multiselect(
                "Spotify kataloğundan eklenecek frekans kayıtları",
                options=[int(row["hz"]) for row in FREQUENCIES],
                default=[int(row["hz"]) for row in FREQUENCIES],
                format_func=lambda hz: f"{hz} Hz · {FREQ_BY_HZ.get(int(hz), {}).get('tag', 'Frekans')}",
                key="sn_music_spotify_frequencies",
                help="Spotify'da zaten bulunan ve parça/albüm adında Hz değeri geçen kayıtlar aranır; yeni ses üretilmez.",
            )
            st.selectbox("Müzik yaklaşımı", ["Sakinlik", "Odak", "Enerji", "Dengeli", "Kendi tercihlerim"], key="sn_music_goal")
            st.multiselect("Türler", options=list(GENRES), key="sn_music_liked_genres")
            st.selectbox("Dil", ["Karışık", "Türkçe", "İngilizce"], key="sn_music_language")
            st.text_input("Ek arama sözcükleri", key="sn_music_custom_terms", placeholder="Akustik, melankolik…")
            st.multiselect("Hariç tutulan sanatçılar", options=artist_ids, format_func=label_for, key="sn_music_excluded_artist_ids")
            st.multiselect("Hariç tutulan türler", options=list(GENRES), key="sn_music_excluded_genres")
            st.checkbox("Herkese açık liste", key="sn_music_public", value=False)
            profile = _profile_data(catalog, liked, st.session_state.get("sn_music_excluded_artist_ids", []))
            st.download_button("Tercih profilini indir", json.dumps(profile, ensure_ascii=False, indent=2),
                file_name="spektral_nabiz_muzik_profili.json", mime="application/json", use_container_width=True)
            uploaded = st.file_uploader("Tercih profilini yükle", type=["json"], key="sn_music_profile_upload")
            if uploaded and st.button("Profili uygula", key="sn_music_apply_profile"):
                try:
                    raw = uploaded.getvalue()
                    if len(raw) > MAX_PROFILE_BYTES:
                        raise ValueError("Tercih dosyası çok büyük.")
                    _apply_profile(json.loads(raw.decode("utf-8")), catalog)
                    st.session_state["sn_music_artist_catalog"] = catalog
                    st.success("Tercihler aktarıldı.")
                    st.rerun()
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
                    st.error(f"Profil yüklenemedi: {exc}")

        excluded = st.session_state.get("sn_music_excluded_artist_ids", [])
        blocked = [label_for(item) for item in excluded]
        if st.button("Kişisel Spotify listemi oluştur", key="sn_music_create_playlists",
            type="primary", use_container_width=True, disabled=not bool(connected)):
            preferred, mood = build_query_plan(
                [label_for(item) for item in liked],
                st.session_state.get("sn_music_liked_genres", []),
                st.session_state.get("sn_music_excluded_genres", []),
                str(st.session_state.get("sn_music_goal") or "Dengeli"),
                str(st.session_state.get("sn_music_language") or "Karışık"),
                str(st.session_state.get("sn_music_custom_terms") or ""),
                str(st.session_state.get("zeta_self_report_text") or ""),
            )
            selected_hz = st.session_state.get("sn_music_spotify_frequencies", [row["hz"] for row in FREQUENCIES])
            if not preferred and not mood and not selected_hz:
                st.warning("En az bir sanatçı, tür veya Spotify frekansı seç.")
            else:
                try:
                    with st.spinner("Spotify kataloğundaki frekans kayıtları ve sanatçı parçaları aranıyor…"):
                        frequency_tracks, missing_hz = _frequency_tracks(client_id, client_secret, selected_hz)
                        artist_tracks = []
                        for artist_id in liked[:8]:
                            artist_rows = _track_search(client_id, client_secret, "artist:" + _query_text(label_for(artist_id)))
                            artist_tracks.extend(select_tracks(artist_rows, blocked, target_count=3))
                        mood_tracks = _collect_tracks(mood, client_id, client_secret, blocked, 600000) if mood else []
                        if not artist_tracks and preferred:
                            artist_tracks = select_tracks(_collect_tracks(preferred, client_id, client_secret, blocked, 600000), blocked, target_count=8)
                        tracks = select_tracks(frequency_tracks + artist_tracks + mood_tracks, blocked, target_count=50)
                        if not tracks:
                            raise SpotifyIntegrationError("Spotify kataloğunda seçiminle eşleşen frekans veya müzik kaydı bulunamadı.")
                        duration = sum(int(track.get("duration_ms") or 0) for track in tracks)
                        hz_note = ", ".join(str(int(value)) + " Hz" for value in selected_hz) or "frekans seçilmedi"
                        playlist = _create_playlist(client_id, client_secret,
                            "Spektral Nabız · Kişisel Akış",
                            ("Spotify kataloğundaki frekans kayıtları (" + hz_note + ") ve seçilen sanatçı/müzik tercihlerine göre oluşturuldu. " + frequency_note)[:300],
                            tracks, bool(st.session_state.get("sn_music_public", False)))
                    st.success(f"Listen hazır · {len(tracks)} parça · yaklaşık {duration // 60000} dakika.")
                    st.link_button("Spotify'da çal", playlist["url"], width="stretch")
                    if missing_hz:
                        st.warning("Spotify kataloğunda açıkça eşleşen kayıt bulunamadı: " + ", ".join(str(hz) + " Hz" for hz in missing_hz) + ". Bu frekanslar için sahte kayıt eklenmedi.")
                    if not artist_tracks:
                        st.info("Seçilen sanatçılar için uygun parça bulunamadı; eşleşen frekans ve tür kayıtları kullanıldı.")
                except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
                    st.error(f"Liste oluşturulamadı: {exc}")

