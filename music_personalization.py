"""Public music-catalog search and per-session personalized song recommendations."""
from __future__ import annotations

import html
import math
import re
import statistics
import time
from datetime import datetime

import numpy as np
import plotly.graph_objects as go
import requests
import streamlit as st
from content import FREQ_BY_HZ, FREQUENCIES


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


def _spotify_search_url(query: str) -> str:
    """Build a Spotify web search URL for the exact artist/title query."""
    from urllib.parse import quote
    return "https://open.spotify.com/search/" + quote(str(query or "").strip(), safe="")


def _spotify_search_uri(title: str, artist: str) -> str:
    """Deep-link the Spotify app to a track-and-artist search, not its home screen."""
    from urllib.parse import quote
    query = f"track:{str(title or '').strip()} artist:{str(artist or '').strip()}".strip()
    return "spotify:search:" + quote(query, safe="")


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
    clean = _re.sub(r'\b(?:NOT\s+)?genre\s*:', " ", clean, flags=_re.IGNORECASE)
    clean = _re.sub(r'\bartist\s*:', " ", clean, flags=_re.IGNORECASE)
    clean = _re.sub(r'\bNOT\b', " ", clean, flags=_re.IGNORECASE)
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


def _frequency_tracks(client_id: str, client_secret: str, frequencies: list[int]) -> tuple[list[dict], list[int]]:
    """Find real catalog recordings whose title or album explicitly names a frequency."""
    found, missing, seen = [], [], set()
    for hz in list(dict.fromkeys(int(value) for value in frequencies if int(value) > 0))[:8]:
        pattern = re.compile(rf"(?<!\d){hz}\s*hz(?![a-z])", re.IGNORECASE)
        candidates = _itunes_track_rows(f"{hz} Hz")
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
                if client_id and client_secret:
                    artists = item.get("artists") if isinstance(item.get("artists"), list) else []
                    artist = str(artists[0].get("name") or "") if artists and isinstance(artists[0], dict) else ""
                    try:
                        match = _spotify_match_track(client_id, client_secret, str(item.get("name") or ""), artist)
                    except (requests.RequestException, TypeError, ValueError):
                        match = None
                    if isinstance(match, dict):
                        spotify_url = (match.get("external_urls") or {}).get("spotify")
                        if spotify_url or match.get("id"):
                            item = dict(item)
                            spotify_id = str(match.get("id") or "")
                            item["external_urls"] = {"spotify": str(spotify_url or f"https://open.spotify.com/track/{spotify_id}")}
                            item["spotify_id"] = spotify_id
                            item["uri"] = str(match.get("uri") or (f"spotify:track:{spotify_id}" if spotify_id else ""))
                            item["catalog_source"] = "spotify_resolved"
                exact.append(item)
            if len(exact) >= 2:
                break
        if exact:
            found.extend(exact)
        else:
            missing.append(hz)
    return found, missing


@st.cache_data(ttl=600, show_spinner=False)
def _artist_search(client_id: str, client_secret: str, query: str, offset: int) -> list[dict]:
    """Search the public artist catalog; no Spotify login or developer token is required."""
    rows = _itunes_artist_rows(query)
    start = max(0, int(offset))
    return rows[start:start + 10]


@st.cache_data(ttl=3500, show_spinner=False)
def _spotify_access_token(client_id: str, client_secret: str) -> str:
    """Get an app-only Spotify token for public catalog search; never expose secrets client-side."""
    response = requests.post(
        "https://accounts.spotify.com/api/token",
        auth=(str(client_id), str(client_secret)),
        data={"grant_type": "client_credentials"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=(4, 12),
    )
    response.raise_for_status()
    payload = response.json()
    token = str(payload.get("access_token") or "") if isinstance(payload, dict) else ""
    if not token:
        raise ValueError("Spotify access token yanıtı boş.")
    return token


def _normalized_match_text(value: str) -> str:
    import unicodedata
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


@st.cache_data(ttl=3600, show_spinner=False)
def _spotify_match_track(client_id: str, client_secret: str, title: str, artist: str) -> dict | None:
    """Resolve a display candidate to a verified Spotify track using resilient queries."""
    from difflib import SequenceMatcher

    clean_title = str(title or "").strip()
    clean_artist = str(artist or "").strip()
    if not clean_title or not clean_artist:
        return None

    token = _spotify_access_token(client_id, client_secret)
    headers = {"Authorization": f"Bearer {token}"}
    # Spotify search can return empty results for quoted field filters. Try a
    # field-filtered query and a plain phrase query, then deduplicate by track ID.
    queries = [
        f'track:{clean_title} artist:{clean_artist}',
        f'"{clean_title}" "{clean_artist}"',
        f'{clean_title} {clean_artist}',
    ]
    candidates_by_id = {}
    for search_query in queries:
        response = requests.get(
            "https://api.spotify.com/v1/search",
            params={"q": search_query, "type": "track", "market": "TR", "limit": 20},
            headers=headers,
            timeout=(4, 12),
        )
        response.raise_for_status()
        payload = response.json()
        tracks = payload.get("tracks", {}).get("items", []) if isinstance(payload, dict) else []
        for candidate in tracks if isinstance(tracks, list) else []:
            if isinstance(candidate, dict) and candidate.get("id"):
                candidates_by_id[str(candidate["id"])] = candidate
        if candidates_by_id:
            # More queries are still useful when the first response has weak matches.
            continue

    wanted_title = _normalized_match_text(clean_title)
    wanted_artist = _normalized_match_text(clean_artist)
    ranked = []
    for candidate in candidates_by_id.values():
        candidate_title = _normalized_match_text(candidate.get("name") or "")
        candidate_artists = [
            _normalized_match_text(item.get("name") or "")
            for item in candidate.get("artists", [])
            if isinstance(item, dict)
        ]
        if not candidate_title or not candidate_artists:
            continue
        title_score = SequenceMatcher(None, wanted_title, candidate_title).ratio()
        artist_scores = [
            SequenceMatcher(None, wanted_artist, name).ratio()
            for name in candidate_artists if name
        ]
        artist_match = any(
            wanted_artist == name
            or wanted_artist in name
            or name in wanted_artist
            or score >= 0.78
            for name, score in zip(candidate_artists, artist_scores)
        )
        # Spotify often appends edition labels (Remastered, Radio Edit) to
        # the same title. Accept normalized containment as well as close scores.
        title_match = (
            title_score >= 0.84
            or wanted_title in candidate_title
            or candidate_title in wanted_title
        )
        if artist_match and title_match:
            ranked.append((title_score * 0.75 + max(artist_scores, default=0) * 0.25, candidate))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1]


def _spotify_track_page_url(track: dict) -> str:
    """Return only a direct Spotify track URL; never return a search destination."""
    if not isinstance(track, dict):
        return ""
    external = track.get("external_urls") if isinstance(track.get("external_urls"), dict) else {}
    url = str(external.get("spotify") or "").strip()
    track_id = str(track.get("spotify_id") or track.get("id") or "").strip()
    if url.startswith("https://open.spotify.com/track/"):
        return url.split("?", 1)[0]
    if track_id and not track_id.startswith("itunes-") and re.fullmatch(r"[A-Za-z0-9]{10,}", track_id):
        return f"https://open.spotify.com/track/{track_id}"
    return ""

def _spotify_track_open_uri(track: dict) -> str:
    """Return Spotify's native track URI so Android opens the exact song, not Search."""
    if not isinstance(track, dict):
        return ""
    track_id = str(track.get("spotify_id") or track.get("id") or "").strip()
    if track_id.startswith("itunes-") or not re.fullmatch(r"[A-Za-z0-9]{10,}", track_id):
        return ""
    return f"spotify:track:{track_id}"


@st.cache_data(ttl=300, show_spinner=False)
def _track_search(client_id: str, client_secret: str, query: str) -> list[dict]:
    """Search Spotify first, then use public catalog candidates with safe Spotify destinations."""
    query_text = str(query or "").strip()
    found, seen = [], set()
    if client_id and client_secret:
        try:
            token = _spotify_access_token(client_id, client_secret)
            headers = {"Authorization": f"Bearer {token}"}
            plain_query = re.sub(r'\b(?:NOT\s+)?genre\s*:', " ", query_text, flags=re.IGNORECASE)
            plain_query = re.sub(r'\bartist\s*:', " ", plain_query, flags=re.IGNORECASE)
            plain_query = re.sub(r'\bNOT\b', " ", plain_query, flags=re.IGNORECASE)
            plain_query = " ".join(plain_query.replace('"', " ").split())
            search_queries = list(dict.fromkeys(item for item in (query_text, plain_query) if item))
            for search_query in search_queries:
                try:
                    response = requests.get(
                        "https://api.spotify.com/v1/search",
                        params={"q": search_query, "type": "track", "market": "TR", "limit": 50},
                        headers=headers,
                        timeout=(4, 12),
                    )
                    response.raise_for_status()
                    payload = response.json()
                except (requests.RequestException, TypeError, ValueError):
                    continue
                tracks = payload.get("tracks", {}).get("items", []) if isinstance(payload, dict) else []
                for track in tracks if isinstance(tracks, list) else []:
                    if not isinstance(track, dict):
                        continue
                    track_id = str(track.get("id") or "").strip()
                    if not track_id or track_id in seen:
                        continue
                    direct_url = _spotify_track_page_url(track)
                    if not direct_url:
                        continue
                    row = dict(track)
                    row["external_urls"] = dict(row.get("external_urls") or {})
                    row["external_urls"]["spotify"] = direct_url
                    row["spotify_id"] = track_id
                    row["catalog_source"] = "spotify"
                    found.append(row)
                    seen.add(track_id)
                if len(found) >= 24:
                    break
        except (requests.RequestException, TypeError, ValueError):
            # A temporary Spotify API failure should not suppress public catalog results.
            pass
    if found:
        return found[:24]

    # Public catalog fallback: keep song cards visible even when Spotify search is empty.
    try:
        public_rows = _itunes_track_rows(query_text)
    except (requests.RequestException, TypeError, ValueError):
        return []
    resolved = []
    for candidate in public_rows[:24]:
        if not isinstance(candidate, dict):
            continue
        artists = candidate.get("artists") if isinstance(candidate.get("artists"), list) else []
        artist = str(artists[0].get("name") or "").strip() if artists and isinstance(artists[0], dict) else ""
        title = str(candidate.get("name") or "").strip()
        if not title or not artist:
            continue
        row = dict(candidate)
        if client_id and client_secret:
            try:
                match = _spotify_match_track(client_id, client_secret, title, artist)
            except (requests.RequestException, TypeError, ValueError):
                match = None
            if isinstance(match, dict):
                track_id = str(match.get("id") or "").strip()
                direct_url = _spotify_track_page_url(match)
                if track_id and direct_url:
                    row = dict(match)
                    row["spotify_id"] = track_id
                    row["external_urls"] = dict(row.get("external_urls") or {})
                    row["external_urls"]["spotify"] = direct_url
                    row["catalog_source"] = "spotify_resolved"
                    resolved.append(row)
                    continue
        # Do not pretend an iTunes ID is a Spotify track ID. This fallback search
        # includes both title and artist so it never opens an empty search screen.
        row["spotify_search_uri"] = _spotify_search_uri(title, artist)
        row["catalog_source"] = "public_catalog"
        resolved.append(row)
    return resolved[:24]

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


def _collect_tracks(queries: list[str], client_id: str, client_secret: str, excluded: list[str], target_duration_ms: int = 1800000) -> list[dict]:
    """Collect displayable catalog tracks without requiring Spotify track URIs."""
    candidates, seen = [], set()
    blocked = {str(name).strip().casefold() for name in excluded if str(name).strip()}
    for query in queries:
        for row in _track_search(client_id, client_secret, query):
            if not isinstance(row, dict):
                continue
            track_id = str(row.get("id") or "")
            artists = row.get("artists") if isinstance(row.get("artists"), list) else []
            names = [str(item.get("name") or "").strip() for item in artists if isinstance(item, dict)]
            if not track_id or track_id in seen or any(name.casefold() in blocked for name in names):
                continue
            seen.add(track_id)
            candidates.append(row)
            if len(candidates) >= 24:
                return candidates
    return candidates



def _collect_personalized_tracks(
    artist_names: list[str],
    preferred_queries: list[str],
    mood_queries: list[str],
    client_id: str,
    client_secret: str,
) -> list[dict]:
    """Try structured preferences first, then plain artist names, then mood fallback.

    The heart-history panel is informational; song retrieval must work without
    any BPM/RMSSD records.
    """
    groups = []
    structured = list(dict.fromkeys(
        [f'artist:"{_query_text(name)}"' for name in artist_names if _query_text(name)]
        + [str(query).strip() for query in preferred_queries if str(query).strip()]
    ))
    plain_artists = list(dict.fromkeys(
        _query_text(name) for name in artist_names if _query_text(name)
    ))
    for group in (structured, plain_artists, mood_queries):
        if group and group not in groups:
            groups.append(group)

    gathered = []
    seen = set()
    for queries in groups:
        try:
            rows = _collect_tracks(queries, client_id, client_secret, [], 0)
        except Exception:
            # A failed query group must not prevent the next fallback group.
            continue
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            track_id = str(row.get("spotify_id") or row.get("id") or "").strip()
            if not track_id or track_id in seen:
                continue
            seen.add(track_id)
            gathered.append(row)
            if len(gathered) >= 24:
                return gathered[:24]
        if gathered:
            return gathered[:24]
    return gathered[:24]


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


def _spotify_track_card(track: dict, key: str) -> None:
    """Render a verified Spotify track with a native Streamlit link control."""
    album = track.get("album") if isinstance(track.get("album"), dict) else {}
    images = album.get("images") if isinstance(album.get("images"), list) else []
    image_url = str(images[0].get("url") or "") if images and isinstance(images[0], dict) else ""
    artists = track.get("artists") if isinstance(track.get("artists"), list) else []
    artist_names = [str(row.get("name") or "") for row in artists if isinstance(row, dict) and row.get("name")]
    artist_label = ", ".join(artist_names) or "Bilinmeyen sanatçı"
    title = str(track.get("name") or "Bilinmeyen parça")
    track_id = str(track.get("spotify_id") or track.get("id") or "").strip()
    url = _spotify_track_open_uri(track)
    is_direct_spotify_track = bool(url)
    if not url:
        url = str(track.get("spotify_search_uri") or _spotify_search_uri(title, artist_label))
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
            # Exact Spotify IDs open the track; unresolved public-catalog rows
            # open a prefilled title+artist search instead of a blank page.
            label = "Spotify'da aç" if is_direct_spotify_track else "Spotify'da ara"
            safe_url = html.escape(url, quote=True)
            safe_label = html.escape(label)
            spotify_icon = (
                '<svg viewBox="0 0 24 24" role="img" aria-label="Spotify" '
                'xmlns="http://www.w3.org/2000/svg">'
                '<circle cx="12" cy="12" r="12" fill="#071008"/>'
                '<path d="M5.2 9.1c4.5-1.35 9.7-.92 13.45 1.32" '
                'fill="none" stroke="#1ed760" stroke-width="1.8" stroke-linecap="round"/>'
                '<path d="M6.1 12.15c3.85-1.05 8.05-.65 11.25 1.2" '
                'fill="none" stroke="#1ed760" stroke-width="1.65" stroke-linecap="round"/>'
                '<path d="M7 15.05c3.05-.78 6.2-.45 8.95.98" '
                'fill="none" stroke="#1ed760" stroke-width="1.5" stroke-linecap="round"/>'
                '</svg>'
            )
            st.markdown(
                f"<a class='sn-spotify-open' href='{safe_url}' target='_blank' "
                f"rel='noopener noreferrer'>{spotify_icon}<span>{safe_label}</span></a>",
                unsafe_allow_html=True,
            )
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

    try:
        client_id = str(st.secrets.get("SPOTIFY_CLIENT_ID", "") or "").strip()
        client_secret = str(st.secrets.get("SPOTIFY_CLIENT_SECRET", "") or "").strip()
    except Exception:
        client_id, client_secret = "", ""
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
    .sn-spotify-open{display:flex;align-items:center;justify-content:center;gap:7px;background:#1ed760;color:#071008!important;border-radius:999px;padding:8px 11px;text-decoration:none!important;font-weight:800;font-size:12px;white-space:nowrap;transition:transform .15s ease,background .15s ease}
    .sn-spotify-open:hover{background:#35e879;transform:translateY(-1px);color:#071008!important}
    .sn-spotify-open svg{width:21px;height:21px;flex:0 0 21px}
    div[data-testid="stButton"] button[kind="secondary"]{border-radius:999px!important}
    @media(max-width:560px){.sn-track-artist{font-size:12px}.sn-track-title{font-size:11px}.sn-track-cover,.sn-track-cover-fallback{width:62px;height:62px}}
    </style>
    <div class="sn-music-panel-anchor"></div>
    """, unsafe_allow_html=True)

    st.markdown("#### Kişiselleştirilmiş müzik")
    st.caption("Sanatçılarını ve müzik tercihlerini seç. Spotify eşleşmesi bulunan şarkılar doğrudan kendi parça sayfasını açar; arama ekranına yönlendiren bağlantı gösterilmez.")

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
        except (requests.RequestException, ValueError):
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
            artist_names = [
                str(catalog.get(str(item), {}).get("name") or "")
                for item in selected_ids
            ]
            preferred, mood = build_query_plan(
                artist_names,
                st.session_state.get("sn_music_liked_genres", []), [],
                str(st.session_state.get("sn_music_goal") or "Dengeli"),
                str(st.session_state.get("sn_music_language") or "Karışık"),
                str(st.session_state.get("sn_music_custom_terms") or ""),
                str(st.session_state.get("zeta_self_report_text") or ""),
            )
            with st.spinner("Seçtiğin sanatçı ve müzik tercihlerine uygun şarkılar aranıyor…"):
                gathered = _collect_personalized_tracks(
                    artist_names, preferred, mood, client_id, client_secret
                )
            st.session_state["sn_music_recommended_tracks"] = gathered[:24]
            st.session_state["sn_music_recommendation_error"] = ""
            st.session_state["sn_music_recommendation_attempted"] = True
        except Exception:
            st.session_state["sn_music_recommendation_error"] = (
                "Müzik önerisi oluşturulurken katalog bağlantısında beklenmeyen bir hata oluştu. "
                "Biraz sonra yeniden deneyin."
            )
            st.session_state["sn_music_recommended_tracks"] = []
            st.session_state["sn_music_recommendation_attempted"] = True
        st.rerun()

    recommendation_error = st.session_state.get("sn_music_recommendation_error")
    if recommendation_error:
        st.info(f"Şu anda öneri alınamadı: {recommendation_error}")
    tracks = st.session_state.get("sn_music_recommended_tracks", [])
    if tracks:
        st.markdown("**Sana önerilen şarkılar**")
        for index, track in enumerate(tracks):
            _spotify_track_card(track, f"track_{index}_{track.get('id', 'x')}")
    elif "sn_music_recommended_tracks" in st.session_state and not recommendation_error:
        st.info("Bu tercihlerle eşleşen parça bulunamadı. Sanatçı adını veya müzik türünü değiştirip yeniden deneyebilirsin.")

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
            except requests.RequestException as exc:
                st.session_state["sn_music_frequency_error"] = str(exc)
                st.session_state["sn_music_frequency_tracks"] = []
                st.session_state["sn_music_frequency_loaded_for"] = frequency_hz
        st.markdown(f"**Frekans önerisi · {frequency_hz} Hz**")
        st.caption("Bu değer duygu bildiriminle eşleştirilen deneysel frekans önerisidir. Katalogda adıyla eşleşen kayıt bulunursa kapak ve Spotify bağlantısıyla gösterilir.")
        frequency_error = st.session_state.get("sn_music_frequency_error")
        if frequency_error:
            st.info(f"Frekans kaydı şu anda bulunamadı: {frequency_error}")
        frequency_tracks = st.session_state.get("sn_music_frequency_tracks", [])
        if frequency_tracks:
            for index, track in enumerate(frequency_tracks):
                _spotify_track_card(track, f"frequency_{index}_{track.get('id', 'x')}")
        elif st.session_state.get("sn_music_frequency_missing"):
            st.info(f"Müzik kataloğunda {frequency_hz} Hz adıyla eşleşen bir kayıt bulunamadı.")
