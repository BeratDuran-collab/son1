"""Spotify catalog search, playlist creation and per-session personalization."""
from __future__ import annotations

import base64
import hashlib
import html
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
            "Spotify katalog isteği 403 ile reddedildi. Bu, Spotify Developer uygulamasının "
            "erişim katmanı veya uygulama erişim ayarlarıyla ilgili olabilir. "
            "Bu ekranda kullanıcı Spotify hesabı bağlamaz ve playlist oluşturulmaz; "
            "uygulamanın katalog arama erişimi Spotify Developer Dashboard üzerinden kontrol edilmelidir."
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
    expected_state = st.session_state.pop("sn_spotify_oauth_state", None)
    if (not state or not expected_state
            or not secrets.compare_digest(str(state), str(expected_state))
            or not _valid_oauth_state(str(state), client_secret)):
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
        from spotify_owner_store import save_owner_credentials
        save_owner_credentials(refresh, owner_id, client_secret)
        st.session_state.pop("sn_spotify_owner_setup_refresh", None)
        st.session_state.pop("sn_spotify_owner_setup_user_id", None)
        st.session_state["sn_spotify_notice"] = "Merkezî Spotify hesabı başarıyla doğrulandı ve güvenli depoya kaydedildi. Artık token kopyalamanız gerekmiyor."
    except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
        st.session_state["sn_spotify_notice"] = "Merkezî Spotify kurulumu başarısız: " + str(exc)
    finally:
        _clear_callback_params()

def _owner_token(client_id: str, client_secret: str) -> str | None:
    """Return an access token for the centrally configured Spektral Nabız Spotify account."""
    cached = st.session_state.get("sn_spotify_owner_token")
    if isinstance(cached, dict) and cached.get("access_token") and float(cached.get("expires_at") or 0) > time.time() + 45:
        return str(cached["access_token"])
    from spotify_owner_store import SpotifyOwnerStoreError, load_owner_credentials, save_owner_credentials
    try:
        credentials = load_owner_credentials(client_secret)
    except SpotifyOwnerStoreError as exc:
        raise SpotifyIntegrationError(str(exc)) from exc
    if not credentials:
        return None
    refresh = credentials["refresh_token"]
    response = requests.post(TOKEN_URL, auth=(client_id, client_secret),
        data={"grant_type": "refresh_token", "refresh_token": refresh}, timeout=(4, 12))
    data = _payload(response)
    _check_response(response, data)
    access = str(data.get("access_token") or "")
    if not access:
        raise SpotifyIntegrationError("Merkezî Spotify erişim anahtarı yenilenemedi.")
    profile = _api("GET", "/me", access)
    expected_id = credentials["user_id"]
    if str(profile.get("id") or "") != expected_id:
        raise SpotifyIntegrationError("Spotify yetkilendirmesi beklenen Spektral Nabız hesabına ait değil.")
    rotated_refresh = str(data.get("refresh_token") or "")
    if rotated_refresh and rotated_refresh != refresh:
        save_owner_credentials(rotated_refresh, expected_id, client_secret)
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
        pattern = re.compile(rf"(?<!\d){hz}\s*hz(?![a-z])", re.IGNORECASE)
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
        selected, local_seen = [], set()
        for item in exact:
            track_id = str(item.get("id") or "")
            if track_id and track_id not in local_seen:
                local_seen.add(track_id)
                selected.append(item)
            if len(selected) >= 2:
                break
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


def _spotify_search_url(query: str) -> str:
    from urllib.parse import quote
    return "https://open.spotify.com/search/" + quote(str(query or "").strip(), safe="")


def _itunes_artist_rows(query: str) -> list[dict]:
    """Public catalog fallback so artist discovery still works without Spotify API access."""
    response = requests.get(
        "https://itunes.apple.com/search",
        params={"term": query, "entity": "musicArtist", "limit": 50, "country": "TR"},
        timeout=(4, 12),
    )
    response.raise_for_status()
    data = response.json()
    rows = data.get("results", []) if isinstance(data, dict) else []
    result = []
    for row in rows if isinstance(rows, list) else []:
        name = str(row.get("artistName") or "").strip() if isinstance(row, dict) else ""
        artist_id = str(row.get("artistId") or "") if isinstance(row, dict) else ""
        if not name or not artist_id:
            continue
        result.append({
            "id": "itunes-" + artist_id,
            "name": name[:120],
            "genres": [str(row.get("primaryGenreName") or "")[:60]] if row.get("primaryGenreName") else [],
            "url": _spotify_search_url(name),
            "catalog_source": "public_catalog",
        })
    return result


def _itunes_track_rows(query: str) -> list[dict]:
    """Return artwork-backed catalog matches with a Spotify search destination."""
    import re as _re
    clean = str(query or "")
    clean = _re.sub(r'\\b(?:NOT\\s+)?genre\\s*:', " ", clean, flags=_re.IGNORECASE)
    clean = _re.sub(r'\\bartist\\s*:', " ", clean, flags=_re.IGNORECASE)
    clean = clean.replace('"', " ").replace("'", " ").strip()
    response = requests.get(
        "https://itunes.apple.com/search",
        params={"term": clean, "entity": "song", "limit": 25, "country": "TR"},
        timeout=(4, 12),
    )
    response.raise_for_status()
    data = response.json()
    rows = data.get("results", []) if isinstance(data, dict) else []
    result = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("trackId"):
            continue
        name = str(row.get("trackName") or "").strip()
        artist = str(row.get("artistName") or "").strip()
        if not name or not artist:
            continue
        artwork = str(row.get("artworkUrl100") or row.get("artworkUrl60") or "")
        if artwork:
            artwork = artwork.replace("100x100bb", "600x600bb").replace("60x60bb", "600x600bb")
        result.append({
            "id": "itunes-" + str(row["trackId"]),
            "name": name[:150],
            "artists": [{"name": artist}],
            "album": {"name": str(row.get("collectionName") or ""), "images": [{"url": artwork}] if artwork else []},
            "external_urls": {"spotify": _spotify_search_url(f"{artist} {name}")},
            "duration_ms": int(row.get("trackTimeMillis") or 0),
            "catalog_source": "public_catalog",
        })
    return result


@st.cache_data(ttl=600, show_spinner=False)
def _artist_search(client_id: str, client_secret: str, query: str, offset: int) -> list[dict]:
    try:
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
    except (requests.RequestException, SpotifyIntegrationError):
        rows = _itunes_artist_rows(query)
        start = max(0, int(offset))
        return rows[start:start + 10]


@st.cache_data(ttl=300, show_spinner=False)
def _track_search(client_id: str, client_secret: str, query: str) -> list[dict]:
    try:
        token = _app_token(client_id, client_secret)
        data = _api(
            "GET", "/search", token,
            params={"q": query, "type": "track", "limit": 10, "offset": 0, "market": "TR"},
        )
        rows = data.get("tracks", {}).get("items", [])
        return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    except (requests.RequestException, SpotifyIntegrationError):
        return _itunes_track_rows(query)


def _clear_callback_params() -> None:
    for key in ("code", "state", "error", "error_description"):
        try:
            if key in st.query_params:
                del st.query_params[key]
        except Exception:
            pass


def _signed_oauth_state(client_secret: str) -> str:
    timestamp = str(int(time.time())).encode("ascii")
    nonce = secrets.token_urlsafe(24).encode("ascii")
    message = timestamp + b"." + nonce
    signature = hmac.new(client_secret.encode("utf-8"), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(message + b"." + signature).decode("ascii").rstrip("=")


def _valid_oauth_state(value: str, client_secret: str) -> bool:
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        timestamp_raw, nonce, signature = raw.split(b".", 2)
        age = time.time() - int(timestamp_raw.decode("ascii"))
        message = timestamp_raw + b"." + nonce
        expected = hmac.new(client_secret.encode("utf-8"), message, hashlib.sha256).digest()
        return bool(nonce) and -30 <= age <= 600 and hmac.compare_digest(signature, expected)
    except (ValueError, TypeError, UnicodeError):
        return False


def _auth_url(client_id: str, client_secret: str, redirect_uri: str) -> str:
    state = _signed_oauth_state(client_secret)
    st.session_state["sn_spotify_oauth_state"] = state
    query = urlencode({'client_id': client_id, 'response_type': 'code', 'redirect_uri': redirect_uri,
        'scope': SCOPES, 'state': state, 'show_dialog': 'true'})
    return AUTHORIZE_URL + '?' + query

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
            "album": item.get("album") if isinstance(item.get("album"), dict) else {},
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


def _spotify_track_card(track: dict, key: str) -> None:
    """Render one Spotify catalog track with its own album artwork and direct link."""
    album = track.get("album") if isinstance(track.get("album"), dict) else {}
    images = album.get("images") if isinstance(album.get("images"), list) else []
    image_url = str(images[0].get("url") or "") if images and isinstance(images[0], dict) else ""
    artists = track.get("artists") if isinstance(track.get("artists"), list) else []
    artist_names = [str(row.get("name") or "") for row in artists if isinstance(row, dict) and row.get("name")]
    artist_label = ", ".join(artist_names) or "Bilinmeyen sanatçı"
    title = str(track.get("name") or "Bilinmeyen parça")
    url = str(track.get("external_urls", {}).get("spotify") or "")
    if not url:
        track_id = str(track.get("id") or "")
        url = f"https://open.spotify.com/track/{track_id}" if track_id else ""
    image_col, detail_col, action_col = st.columns([0.82, 3.5, 1.55], vertical_alignment="center")
    with image_col:
        if image_url:
            st.markdown(
                f"<img class='sn-track-cover' src='{html.escape(image_url, quote=True)}' alt='Albüm kapağı'/>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown("<div class='sn-track-cover-fallback'>♪</div>", unsafe_allow_html=True)
    with detail_col:
        st.markdown(f"<div class='sn-track-artist'>{html.escape(artist_label)}</div><div class='sn-track-title'>{html.escape(title)}</div>", unsafe_allow_html=True)
        album_name = str(album.get("name") or "")
        if album_name and album_name.casefold() != title.casefold():
            st.caption(album_name)
    with action_col:
        if url:
            st.link_button("Spotify'da aç", url, key=f"sn_spotify_open_{key}", width="stretch")
    st.markdown("<div class='sn-track-divider'></div>", unsafe_allow_html=True)


def _add_artist_selection(artist: dict) -> None:
    selected = st.session_state.setdefault("sn_music_liked_artist_ids", [])
    catalog = st.session_state.setdefault("sn_music_artist_catalog", {})
    artist_id = str(artist.get("id") or "")
    if artist_id and artist_id not in selected:
        catalog[artist_id] = artist
        selected.append(artist_id)
    st.session_state["sn_music_artist_query_input"] = ""


def _remove_artist_selection(artist_id: str) -> None:
    selected = st.session_state.setdefault("sn_music_liked_artist_ids", [])
    st.session_state["sn_music_liked_artist_ids"] = [value for value in selected if str(value) != str(artist_id)]


def render_personalization_panel(metrics: dict | None = None, recommendation=None, user: dict | None = None) -> None:
    """Kişisel tercihleri ve Spotify katalog önerilerini mevcut Analiz alanında gösterir."""
    import html

    client_id, client_secret, _redirect_uri = _config()
    user = user if isinstance(user, dict) else {}

    st.markdown("""
    <style>
    div[data-testid="stVerticalBlock"]:has(> div [data-testid="stMarkdown"] .sn-music-panel-anchor) {
      border:1px solid #59616b;border-radius:15px;
    }
    .sn-track-artist{font-weight:750;color:#f1f3f5;font-size:14px;line-height:1.25}
    .sn-track-title{color:#c7cdd4;font-size:13px;margin-top:3px;line-height:1.3}
    .sn-track-divider{height:1px;background:linear-gradient(90deg,#68717c55,#d5dbe222,transparent);margin:9px 0}
    .sn-track-cover{width:76px;height:76px;object-fit:cover;border-radius:8px;display:block}
    .sn-track-cover-fallback{width:76px;height:76px;border-radius:8px;background:linear-gradient(145deg,#343b44,#11151a);display:grid;place-items:center;color:#cbd2da;font-size:30px}
    .sn-artist-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid #626b76;border-radius:999px;padding:5px 10px;margin:3px;background:linear-gradient(145deg,#252a30,#111418);color:#edf0f3;font-size:12px}
    div[data-testid="stLinkButton"] a{background:#1ed760!important;color:#071008!important;border:0!important;border-radius:999px!important;font-weight:750!important;min-height:34px!important;padding:5px 12px!important;white-space:nowrap!important}
    div[data-testid="stLinkButton"] a:hover{background:#28ed70!important;color:#071008!important;transform:translateY(-1px)}
    div[data-testid="stButton"] button[kind="secondary"]{border-radius:999px!important}
    @media(max-width:560px){.sn-track-artist{font-size:12px}.sn-track-title{font-size:11px}.sn-track-cover,.sn-track-cover-fallback{width:62px;height:62px}}
    </style>
    <div class="sn-music-panel-anchor"></div>
    """, unsafe_allow_html=True)

    notice = st.session_state.pop("sn_spotify_notice", None)
    if notice:
        (st.success if "başarıyla" in notice.lower() else st.warning)(notice)

    st.markdown("#### Kişiselleştirilmiş müzik")
    st.caption("Sanatçılarını ve müzik tercihlerini seç. Şarkılar kendi kapak görselleriyle gösterilir; Spotify kataloğuna erişilemediğinde herkese açık müzik kataloğundan eşleşme aranır ve Spotify arama sayfası açılır.")

    if not client_id or not client_secret:
        st.warning("Spotify kataloğu henüz yapılandırılmamış. SPOTIFY_CLIENT_ID ve SPOTIFY_CLIENT_SECRET değerlerini Streamlit Secrets alanında kontrol edin.")
        return

    catalog = st.session_state.setdefault("sn_music_artist_catalog", {})
    if not isinstance(catalog, dict):
        catalog = {}
        st.session_state["sn_music_artist_catalog"] = catalog
    selected_ids = st.session_state.setdefault("sn_music_liked_artist_ids", [])
    if not isinstance(selected_ids, list):
        selected_ids = []
        st.session_state["sn_music_liked_artist_ids"] = selected_ids

    st.markdown("**Sevdiğin sanatçıları ara**")
    query = st.text_input(
        "Sanatçı ara", placeholder="Örn. Yung Ouzo yazmaya başla…",
        key="sn_music_artist_query_input", label_visibility="collapsed"
    )
    cleaned = _query_text(query)
    previous_query = st.session_state.get("sn_music_artist_last_query", "")
    if cleaned != previous_query:
        st.session_state["sn_music_artist_last_query"] = cleaned
        st.session_state["sn_music_artist_offset"] = 0
        st.session_state["sn_music_artist_search_rows"] = []
    if len(cleaned) >= 2:
        try:
            offset = int(st.session_state.get("sn_music_artist_offset", 0))
            results = _artist_search(client_id, client_secret, cleaned, offset)
            accumulated = st.session_state.get("sn_music_artist_search_rows", [])
            known = {str(row.get("id")) for row in accumulated if isinstance(row, dict)}
            accumulated.extend(row for row in results if str(row.get("id")) not in known)
            st.session_state["sn_music_artist_search_rows"] = accumulated
            if accumulated:
                st.caption("Sanatçı eşleşmeleri · seçmek için dokun")
                for index, artist in enumerate(accumulated):
                    artist_id = str(artist.get("id") or "")
                    name = str(artist.get("name") or "Sanatçı")
                    genres = ", ".join(artist.get("genres") or [])[:90]
                    col_name, col_action = st.columns([4, 1.2], vertical_alignment="center")
                    with col_name:
                        st.markdown(f"**{html.escape(name)}**")
                        if genres:
                            st.caption(html.escape(genres))
                    with col_action:
                        if artist_id in selected_ids:
                            st.button("Eklendi", key=f"sn_artist_added_{artist_id}", disabled=True, use_container_width=True)
                        else:
                            st.button("＋ Ekle", key=f"sn_artist_add_{artist_id}", on_click=_add_artist_selection, args=(artist,), use_container_width=True)
                if len(results) == 10:
                    if st.button("Daha fazla sanatçı göster", key="sn_artist_more", use_container_width=True):
                        st.session_state["sn_music_artist_offset"] = offset + 10
                        st.rerun()
            else:
                st.caption("Bu aramada sanatçı bulunamadı. Yazımı veya arama terimini kontrol et.")
        except (requests.RequestException, SpotifyIntegrationError, ValueError):
            st.info("Sanatçı kataloğuna şu anda ulaşılamıyor. Biraz sonra yeniden deneyebilirsin.")
    elif query:
        st.caption("Arama sonuçları için en az iki karakter yaz.")

    st.markdown("**Seçtiklerin**")
    if selected_ids:
        for artist_id in list(selected_ids):
            artist = catalog.get(str(artist_id), {})
            artist_name = str(artist.get("name") or artist_id)
            chip_col, remove_col = st.columns([5, 0.55], vertical_alignment="center")
            with chip_col:
                st.markdown(f"<span class='sn-artist-chip'>{html.escape(artist_name)}</span>", unsafe_allow_html=True)
            with remove_col:
                st.button("×", key=f"sn_artist_remove_{artist_id}", help=f"{artist_name} tercihini kaldır", on_click=_remove_artist_selection, args=(str(artist_id),), use_container_width=True)
    else:
        st.caption("Henüz sanatçı seçmedin. Arama sonuçlarından eklediklerin burada kalır.")

    with st.expander("Müzik ve kalp profili tercihleri", expanded=False):
        _heart_profile(metrics)
        st.selectbox("Müzik yaklaşımı", ["Sakinlik", "Odak", "Enerji", "Dengeli", "Kendi tercihlerim"], key="sn_music_goal")
        st.multiselect("Müzik türleri", options=list(GENRES), key="sn_music_liked_genres")
        st.selectbox("Dil", ["Karışık", "Türkçe", "İngilizce"], key="sn_music_language")
        st.text_input("Ek arama sözcükleri", key="sn_music_custom_terms", placeholder="Akustik, melankolik…")

    if st.button("Kişisel önerilerimi getir", key="sn_music_get_recommendations", type="primary", use_container_width=True):
        try:
            gathered = []
            with st.spinner("Spotify kataloğunda seçtiğin sanatçıların şarkıları aranıyor…"):
                for artist_id in selected_ids[:8]:
                    artist_name = str(catalog.get(str(artist_id), {}).get("name") or "")
                    if not artist_name:
                        continue
                    rows = _track_search(client_id, client_secret, f'artist:"{_query_text(artist_name)}"')
                    gathered.extend(rows[:5])
                preferred, mood = build_query_plan(
                    [str(catalog.get(str(item), {}).get("name") or "") for item in selected_ids],
                    st.session_state.get("sn_music_liked_genres", []), [],
                    str(st.session_state.get("sn_music_goal") or "Dengeli"),
                    str(st.session_state.get("sn_music_language") or "Karışık"),
                    str(st.session_state.get("sn_music_custom_terms") or ""),
                    str(st.session_state.get("zeta_self_report_text") or ""),
                )
                if mood and not gathered:
                    gathered.extend(_collect_tracks(mood, client_id, client_secret, [], 480000))
            deduped = {}
            for row in gathered:
                if isinstance(row, dict) and row.get("id"):
                    deduped[str(row["id"])] = row
            st.session_state["sn_music_recommended_tracks"] = list(deduped.values())[:24]
            frequency_result = st.session_state.get("zeta_self_report_result") or {}
            frequency_hz = int(frequency_result.get("hz") or 0) if isinstance(frequency_result, dict) and frequency_result.get("status") == "ok" else 0
            if frequency_hz > 0:
                frequency_tracks, frequency_missing = _frequency_tracks(client_id, client_secret, [frequency_hz])
                st.session_state["sn_music_frequency_tracks"] = frequency_tracks
                st.session_state["sn_music_frequency_missing"] = frequency_missing
                st.session_state["sn_music_frequency_error"] = ""
            st.session_state["sn_music_recommendation_error"] = ""
        except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
            st.session_state["sn_music_recommendation_error"] = str(exc)
            st.session_state["sn_music_recommended_tracks"] = []
        st.rerun()

    recommendation_error = st.session_state.get("sn_music_recommendation_error")
    if recommendation_error:
        st.error(f"Spotify önerileri alınamadı: {recommendation_error}")
    tracks = st.session_state.get("sn_music_recommended_tracks", [])
    if tracks:
        st.markdown("**Sana önerilen şarkılar**")
        for index, track in enumerate(tracks):
            _spotify_track_card(track, f"track_{index}_{track.get('id', 'x')}")

    frequency_result = st.session_state.get("zeta_self_report_result") or {}
    frequency_hz = int(frequency_result.get("hz") or 0) if isinstance(frequency_result, dict) and frequency_result.get("status") == "ok" else 0
    if frequency_hz > 0:
        if st.session_state.get("sn_music_frequency_loaded_for") != frequency_hz:
            try:
                found, missing = _frequency_tracks(client_id, client_secret, [frequency_hz])
                st.session_state["sn_music_frequency_tracks"] = found
                st.session_state["sn_music_frequency_missing"] = missing
                st.session_state["sn_music_frequency_error"] = ""
                st.session_state["sn_music_frequency_loaded_for"] = frequency_hz
            except (requests.RequestException, SpotifyIntegrationError) as exc:
                st.session_state["sn_music_frequency_error"] = str(exc)
                st.session_state["sn_music_frequency_tracks"] = []
                st.session_state["sn_music_frequency_loaded_for"] = frequency_hz
        st.markdown(f"**Frekans önerisi · {frequency_hz} Hz**")
        st.caption("Bu değer duygu bildiriminle eşleştirilen deneysel öneridir. Eşleşen kayıt varsa kapağıyla gösterilir; Spotify düğmesi ilgili aramayı açar.")
        frequency_error = st.session_state.get("sn_music_frequency_error")
        if frequency_error:
            st.error(f"Frekans araması başarısız: {frequency_error}")
        frequency_tracks = st.session_state.get("sn_music_frequency_tracks", [])
        if frequency_tracks:
            for index, track in enumerate(frequency_tracks):
                _spotify_track_card(track, f"frequency_{index}_{track.get('id', 'x')}")
        elif st.session_state.get("sn_music_frequency_missing"):
            st.info(f"Spotify kataloğunda {frequency_hz} Hz adıyla eşleşen mevcut kayıt bulunamadı.")
