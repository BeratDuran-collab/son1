"""Spotify catalog search, playlist creation and per-session personalization."""
from __future__ import annotations

import json
import math
import os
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
    if response.status_code in (401, 403):
        raise SpotifyIntegrationError(
            "Spotify erişimi reddedildi (401/403). Spotify Personal uygulamasında "
            "uygulama sahibinin Premium hesabı ve kullanıcının Developer Dashboard "
            "User Management izin listesinde olması gerekir. Ayrıca gerekli liste izinlerini "
            "ve uygulamanın erişim katmanını kontrol edin."
        )
    if response.status_code == 404:
        raise SpotifyIntegrationError("Spotify kataloğunda bu kayıt bulunamadı.")
    err = data.get("error", {})
    message = err.get("message", "") if isinstance(err, dict) else str(err or "")
    raise SpotifyIntegrationError(f"Spotify API hatası (HTTP {response.status_code}): {str(message)[:160] or 'İstek tamamlanamadı.'}")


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


def _auth_callback(client_id: str, client_secret: str, redirect_uri: str) -> None:
    try:
        code = st.query_params.get("code")
        returned_state = st.query_params.get("state")
        auth_error = st.query_params.get("error")
    except Exception:
        return
    if not code and not auth_error:
        return
    if auth_error:
        st.session_state["sn_spotify_notice"] = "Spotify bağlantısı tamamlanmadı veya iptal edildi."
        _clear_callback_params()
        return
    expected = str(st.session_state.get("sn_spotify_state") or "")
    if not expected or not returned_state or not secrets.compare_digest(expected, str(returned_state)):
        st.session_state["sn_spotify_notice"] = "Spotify güvenlik doğrulaması başarısız. Lütfen yeniden bağlanın."
        _clear_callback_params()
        return
    try:
        response = requests.post(
            TOKEN_URL,
            auth=(client_id, client_secret),
            data={"grant_type": "authorization_code", "code": str(code), "redirect_uri": redirect_uri},
            timeout=(4, 12),
        )
        data = _payload(response)
        _check_response(response, data)
        access = str(data.get("access_token") or "")
        refresh = str(data.get("refresh_token") or "")
        if not access or not refresh:
            raise SpotifyIntegrationError("Spotify kullanıcı token yanıtı eksik.")
        st.session_state["sn_spotify_user_token"] = {
            "access_token": access,
            "refresh_token": refresh,
            "expires_at": time.time() + max(60, int(data.get("expires_in") or 3600)) - 60,
        }
        st.session_state["sn_spotify_notice"] = "Spotify hesabı başarıyla bağlandı."
    except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
        st.session_state["sn_spotify_notice"] = f"Spotify bağlantısı başarısız: {exc}"
    finally:
        st.session_state.pop("sn_spotify_state", None)
        _clear_callback_params()


def _auth_url(client_id: str, redirect_uri: str) -> str:
    state = secrets.token_urlsafe(32)
    st.session_state["sn_spotify_state"] = state
    query = urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
        "state": state,
        "show_dialog": "false",
    })
    return AUTHORIZE_URL + "?" + query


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
    return access


def _user_token(client_id: str, client_secret: str) -> str | None:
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
        if "yetkilendirmesi reddedildi" not in str(exc).lower():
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
) -> tuple[list[str], list[str]]:
    """Build bounded Spotify search queries using explicit preferences."""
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
    mood_terms = MOOD_TERMS.get(listening_goal, [])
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


def select_tracks(items: list[dict], excluded_artists: list[str], target_count: int) -> list[dict]:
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
        })
        if len(selected) >= max(1, min(int(target_count), 50)):
            break
    return selected


def _collect_tracks(queries: list[str], client_id: str, client_secret: str, excluded: list[str], count: int) -> list[dict]:
    candidates = []
    for query in queries[:12]:
        candidates.extend(_track_search(client_id, client_secret, query))
        selected = select_tracks(candidates, excluded, count)
        if len(selected) >= count:
            return selected
    return select_tracks(candidates, excluded, count)


def _create_playlist(client_id: str, client_secret: str, name: str, description: str, tracks: list[dict], public: bool) -> dict:
    if not tracks:
        raise SpotifyIntegrationError("Tercihlerle eşleşen oynatılabilir parça bulunamadı.")
    playlist = _user_api(
        "POST", "/me/playlists", client_id, client_secret,
        {"name": name[:100], "description": description[:300], "public": bool(public)},
    )
    playlist_id = str(playlist.get("id") or "")
    if not playlist_id:
        raise SpotifyIntegrationError("Spotify çalma listesi kimliği döndürmedi.")
    uris = [row["uri"] for row in tracks[:50] if row.get("uri")]
    _user_api("POST", f"/playlists/{playlist_id}/items", client_id, client_secret, {"uris": uris})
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
                                    name="BPM", line={"color": "#78b5e7", "width": 2.3},
                                    marker={"size": 6, "color": "#dceaf7", "line": {"color": "#2e6d9f", "width": 1}}))
        hrv = [row for row in history if row["rmssd"] is not None]
        if hrv:
            figure.add_trace(go.Scatter(x=[row["date"][-16:] for row in hrv], y=[row["rmssd"] for row in hrv],
                                        mode="lines+markers", name="RMSSD", yaxis="y2",
                                        line={"color": "#d7e0e9", "width": 2}))
        figure.update_layout(
            height=300, margin={"l": 18, "r": 24, "t": 30, "b": 48},
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#091321",
            font={"color": "#dce6f2", "family": "Manrope, Arial, sans-serif", "size": 11},
            hovermode="x unified", legend={"orientation": "h", "y": 1.12, "x": 0},
            xaxis={"gridcolor": "rgba(110,155,195,.14)", "zeroline": False},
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


def render_personalization_panel(metrics: dict | None = None, recommendation=None) -> None:
    """The panel is rendered inside the existing Analysis page."""
    st.markdown("## Kişisel Kalp ve Müzik Profili")
    st.caption("Kayıtlı ölçümlerinizi kendi geçmişinizle karşılaştırın; müzik tercihlerinizi seçin ve Spotify'da kişisel listeler oluşturun.")
    with st.container(border=True):
        st.markdown("### Kişisel kalp profili")
        _heart_profile(metrics)

    client_id, client_secret, redirect_uri = _config()
    if client_id and client_secret and redirect_uri:
        _auth_callback(client_id, client_secret, redirect_uri)

    notice = st.session_state.pop("sn_spotify_notice", None)
    if notice:
        (st.success if "başarıyla" in notice.lower() else st.warning)(notice)

    with st.container(border=True):
        st.markdown("### Spotify sanatçı ve müzik tercihleri")
        st.caption("Sanatçıları Spotify kataloğunda arayın; sonuçları sayfalar halinde keşfedin. Tek bir sabit sanatçı listesiyle sınırlı değilsiniz.")
        if not client_id or not client_secret:
            st.warning("Sanatçı araması ve çalma listeleri için Spotify uygulama anahtarlarını Streamlit Secrets alanına ekleyin.")
            st.code('SPOTIFY_CLIENT_ID = "..."' + "\n" + 'SPOTIFY_CLIENT_SECRET = "..."' + "\n" + 'SPOTIFY_REDIRECT_URI = "https://spektralnabiz.streamlit.app"', language="toml")
        if client_id and client_secret and not redirect_uri:
            st.warning("Spotify hesabı bağlamak için SPOTIFY_REDIRECT_URI de gereklidir.")

        if client_id and client_secret and redirect_uri:
            connected = _user_token(client_id, client_secret)
            if connected:
                st.success("Spotify hesabınız bağlı.")
                if st.button("Spotify bağlantısını kes", key="sn_music_disconnect"):
                    st.session_state.pop("sn_spotify_user_token", None)
                    st.rerun()
            else:
                st.info("Sanatçı araması uygulama kataloğu üzerinden yapılır. Liste oluşturmak için Spotify hesabınızı ayrıca bağlayın.")
                st.link_button("Spotify hesabını bağla", _auth_url(client_id, redirect_uri), width="stretch")

        catalog = st.session_state.setdefault("sn_music_artist_catalog", {})
        if not isinstance(catalog, dict):
            catalog = {}
            st.session_state["sn_music_artist_catalog"] = catalog

        with st.form("sn_music_artist_search_form", clear_on_submit=False):
            query = st.text_input("Sanatçı ara", placeholder="Örn. Murda, Yanguzo, Sezen Aksu, The Weeknd…", key="sn_music_artist_query_input")
            submitted = st.form_submit_button("Spotify kataloğunda ara", use_container_width=True, disabled=not bool(client_id and client_secret))
        if submitted:
            cleaned = _query_text(query)
            if len(cleaned) < 2:
                st.warning("Arama için en az iki karakter girin.")
            else:
                st.session_state["sn_music_artist_query"] = cleaned
                st.session_state["sn_music_artist_offset"] = 0

        active_query = str(st.session_state.get("sn_music_artist_query") or "")
        if active_query and client_id and client_secret:
            offset = max(0, min(990, int(st.session_state.get("sn_music_artist_offset", 0) or 0)))
            try:
                result = _artist_search(client_id, client_secret, active_query, offset)
                for artist in result:
                    catalog[artist["id"]] = artist
                if len(catalog) > MAX_CATALOG_ITEMS:
                    keep = list(catalog)[-MAX_CATALOG_ITEMS:]
                    catalog = {key: catalog[key] for key in keep}
                    st.session_state["sn_music_artist_catalog"] = catalog
                if result:
                    st.caption(f"{active_query} · {offset + 1}–{offset + len(result)}. sonuçlar")
                    shown = st.columns(min(5, len(result)))
                    for index, artist in enumerate(result[:5]):
                        with shown[index]:
                            st.caption(artist["name"])
                            if artist.get("url"):
                                st.link_button("Spotify'da aç", artist["url"], width="stretch")
                    previous, next_page = st.columns(2)
                    with previous:
                        if st.button("Önceki 10 sanatçı", key="sn_music_prev", disabled=offset <= 0, width="stretch"):
                            st.session_state["sn_music_artist_offset"] = max(0, offset - 10)
                            st.rerun()
                    with next_page:
                        if st.button("Sonraki 10 sanatçı", key="sn_music_next", disabled=len(result) < 10 or offset >= 990, width="stretch"):
                            st.session_state["sn_music_artist_offset"] = min(990, offset + 10)
                            st.rerun()
                else:
                    st.info("Bu arama için sanatçı bulunamadı. Farklı bir yazım deneyin.")
            except (requests.RequestException, SpotifyIntegrationError) as exc:
                st.warning(str(exc))

        artist_ids = list(catalog)
        label_for = lambda artist_id: str(catalog.get(str(artist_id), {}).get("name") or artist_id)
        liked_col, excluded_col = st.columns(2)
        with liked_col:
            liked = st.multiselect("Sevdiğim sanatçılar", options=artist_ids, format_func=label_for,
                                   key="sn_music_liked_artist_ids", help="Birden fazla sanatçı seçebilir, yeni aramalarla kataloğu genişletebilirsiniz.")
        with excluded_col:
            excluded_artist_ids = st.multiselect("Önerilerde istemediğim sanatçılar", options=artist_ids, format_func=label_for,
                                                 key="sn_music_excluded_artist_ids")

        genre_col, blocked_genre_col = st.columns(2)
        with genre_col:
            liked_genres = st.multiselect("Sevdiğim müzik türleri", options=list(GENRES), key="sn_music_liked_genres")
        with blocked_genre_col:
            excluded_genres = st.multiselect("Hariç tutulacak türler", options=list(GENRES), key="sn_music_excluded_genres")
        st.text_input("Özel tür veya arama kelimeleri", key="sn_music_custom_terms", placeholder="Anadolu rock, synth-pop, melankolik, akustik…")
        choice_col, sound_col = st.columns(2)
        with choice_col:
            st.radio("Çalma listesi düzeni", ["Sanatçı ve tür ağırlıklı", "Dinleme hedefi + tercihlerim", "Her iki listeyi oluştur"],
                     key="sn_music_list_mode")
            st.selectbox("Dinleme hedefi", list(MOOD_TERMS), key="sn_music_goal")
            st.selectbox("Müzik dili", ["Karışık", "Türkçe", "İngilizce"], key="sn_music_language")
        with sound_col:
            frequency_options = ["Otomatik"] + [f'{row["hz"]} Hz · {row["tag"]}' for row in FREQUENCIES]
            st.selectbox("Ayrı deneysel ses frekansı", frequency_options, key="sn_music_frequency",
                         help="Bu frekans Spotify parçasına eklenmez; ayrı ses katmanıdır.")
            st.slider("Hedef parça sayısı", 10, 50, 30, 5, key="sn_music_track_count")
            st.checkbox("Çalma listesi herkese açık olsun", key="sn_music_public", value=False)

        automatic_hz = getattr(recommendation, "hz", None)
        selected_frequency = str(st.session_state.get("sn_music_frequency") or "Otomatik")
        if selected_frequency == "Otomatik":
            selected_hz = int(automatic_hz) if automatic_hz is not None else None
        else:
            try:
                selected_hz = int(selected_frequency.split(" ", 1)[0])
            except (ValueError, TypeError):
                selected_hz = None
        if selected_hz in FREQ_BY_HZ:
            st.info(f"Bu ölçüm için seçilen deneysel ses katmanı: {selected_hz} Hz · {FREQ_BY_HZ[selected_hz]['tag']}. Spotify şarkısının frekansı değildir.")
        else:
            st.caption("Otomatik frekans önerisi için yeterli ve geçerli EKG analizi gerekir.")

        payload = _profile_data(catalog, liked, excluded_artist_ids)
        download_col, upload_col = st.columns(2)
        with download_col:
            st.download_button("Tercih profilini indir", json.dumps(payload, ensure_ascii=False, indent=2),
                               file_name="spektral_nabiz_muzik_profili.json", mime="application/json", use_container_width=True)
        with upload_col:
            uploaded = st.file_uploader("Tercih profilini yükle", type=["json"], key="sn_music_profile_upload")
            if uploaded and st.button("Profili uygula", key="sn_music_apply_profile"):
                try:
                    raw = uploaded.getvalue()
                    if len(raw) > MAX_PROFILE_BYTES:
                        raise ValueError("Tercih dosyası izin verilen boyuttan büyük.")
                    imported = json.loads(raw.decode("utf-8"))
                    _apply_profile(imported, catalog)
                    st.session_state["sn_music_artist_catalog"] = catalog
                    st.success("Tercih profili bu oturuma aktarıldı.")
                    st.rerun()
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
                    st.error(f"Profil yüklenemedi: {exc}")

        create_disabled = not bool(client_id and client_secret and redirect_uri and st.session_state.get("sn_spotify_user_token"))
        if st.button("Spotify çalma listelerini oluştur", key="sn_music_create_playlists", type="primary",
                     use_container_width=True, disabled=create_disabled):
            names = [label_for(item) for item in liked]
            blocked_names = [label_for(item) for item in excluded_artist_ids]
            pref, mood = build_query_plan(
                names, liked_genres, excluded_genres, str(st.session_state.get("sn_music_goal") or "Dengeli"),
                str(st.session_state.get("sn_music_language") or "Karışık"),
                str(st.session_state.get("sn_music_custom_terms") or ""),
            )
            mode = st.session_state.get("sn_music_list_mode", "Her iki listeyi oluştur")
            plans = []
            if mode in ("Sanatçı ve tür ağırlıklı", "Her iki listeyi oluştur"):
                plans.append(("Spektral Nabız · Favorilerim", pref))
            if mode in ("Dinleme hedefi + tercihlerim", "Her iki listeyi oluştur"):
                plans.append(("Spektral Nabız · Dinleme hedefim", mood))
            count = int(st.session_state.get("sn_music_track_count") or 30)
            public = bool(st.session_state.get("sn_music_public", False))
            if not names and not liked_genres and not st.session_state.get("sn_music_custom_terms"):
                st.error("En az bir sanatçı, müzik türü veya özel arama kelimesi seçin.")
            else:
                try:
                    completed = []
                    with st.spinner("Spotify kataloğunda parçalar aranıyor ve listeniz hazırlanıyor…"):
                        for title, queries in plans:
                            if not queries:
                                st.warning(f"{title}: bu liste için arama tercihi bulunamadı.")
                                continue
                            tracks = _collect_tracks(queries, client_id, client_secret, blocked_names, count)
                            if not tracks:
                                st.warning(f"{title}: tercihlerinize uyan parça bulunamadı.")
                                continue
                            desc = "Spektral Nabız müzik tercihleriyle oluşturulmuştur. Frekans önerileri bağımsız deneysel ses katmanıdır."
                            completed.append(_create_playlist(client_id, client_secret, title, desc, tracks, public))
                    if completed:
                        st.success(f"{len(completed)} çalma listesi Spotify hesabınıza eklendi.")
                        for row in completed:
                            st.markdown(
                                f'<a class="sn-spotify-result" href="{row["url"]}" target="_blank" rel="noopener noreferrer">'
                                f'<span>{row["name"]}</span><small>{row["count"]} parça · Spotify’da aç</small></a>',
                                unsafe_allow_html=True,
                            )
                    else:
                        st.warning("Liste oluşturulamadı. Seçimlerinizi veya Spotify bağlantınızı kontrol edin.")
                except (requests.RequestException, SpotifyIntegrationError, TypeError, ValueError) as exc:
                    st.error(f"Spotify liste işlemi tamamlanamadı: {exc}")

        st.caption("Sanatçı adları ve katalog bağlantıları Spotify tarafından sağlanır. Katalog sonuçlarını Spotify'da açarak görüntüleyebilirsiniz.")
        st.caption("Sanatçı ve tür tercihleri bu sürümde oturumda tutulur. Kalıcı kişisel kayıt için Firebase yapısını değiştirmemek adına profilinizi indirip daha sonra yeniden yükleyebilirsiniz.")
        st.caption("EKG tek başına duygu belirlemez. Frekans eşleştirmeleri deneysel ses önerileridir; tıbbi tanı veya tedavi amacı taşımaz.")
