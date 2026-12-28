"""Duygu bildirimiyle eşleşen deneysel frekans kayıtlarını Spotify'da açma."""
from __future__ import annotations
import html
import re
import requests
import streamlit as st

def _spotify_search_url(query: str) -> str:
    """Build a populated Spotify web-search URL for an unresolved catalog candidate."""
    from urllib.parse import quote
    clean_query = str(query or "").strip()
    if not clean_query:
        return ""
    return "https://open.spotify.com/search/" + quote(clean_query, safe="")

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

def _spotify_search_uri(title: str, artist: str) -> str:
    """Deep-link the Spotify app to a track-and-artist search, not its home screen."""
    from urllib.parse import quote
    query = f"track:{str(title or '').strip()} artist:{str(artist or '').strip()}".strip()
    return "spotify:search:" + quote(query, safe="")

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

def render_frequency_spotify_panel() -> None:
    """Yalnızca duygu bildirimiyle eşleşen deneysel frekans kayıtlarını göster."""
    result = st.session_state.get("zeta_self_report_result") or {}
    if not isinstance(result, dict) or result.get("status") != "ok":
        return
    try:
        frequency_hz = int(result.get("hz") or 0)
    except (TypeError, ValueError, OverflowError):
        return
    if frequency_hz <= 0:
        return
    try:
        client_id = str(st.secrets.get("SPOTIFY_CLIENT_ID", "") or "").strip()
        client_secret = str(st.secrets.get("SPOTIFY_CLIENT_SECRET", "") or "").strip()
    except Exception:
        client_id, client_secret = "", ""
    if st.session_state.get("sn_frequency_loaded_for") != frequency_hz:
        try:
            found, missing = _frequency_tracks(client_id, client_secret, [frequency_hz])
            st.session_state["sn_frequency_tracks"] = found
            st.session_state["sn_frequency_missing"] = missing
            st.session_state["sn_frequency_error"] = ""
            st.session_state["sn_frequency_loaded_for"] = frequency_hz
        except (requests.RequestException, TypeError, ValueError) as exc:
            st.session_state["sn_frequency_error"] = str(exc)
            st.session_state["sn_frequency_tracks"] = []
            st.session_state["sn_frequency_missing"] = [frequency_hz]
            st.session_state["sn_frequency_loaded_for"] = frequency_hz
    st.markdown("""
    <style>
    .sn-track-artist{font-weight:750;color:#f1f3f5;font-size:14px;line-height:1.25}
    .sn-track-title{color:#c7cdd4;font-size:13px;margin-top:3px;line-height:1.3}
    .sn-track-divider{height:1px;background:linear-gradient(90deg,#68717c55,#d5dbe222,transparent);margin:9px 0}
    .sn-track-cover{width:68px;height:68px;object-fit:cover;border-radius:8px;display:block}
    .sn-track-cover-fallback{width:68px;height:68px;border-radius:8px;background:linear-gradient(145deg,#343b44,#11151a);display:grid;place-items:center;color:#cbd2da;font-size:28px}
    .sn-spotify-open{display:flex;align-items:center;justify-content:center;gap:7px;background:#1ed760;color:#071008!important;border-radius:999px;padding:8px 10px;text-decoration:none!important;font-weight:800;font-size:12px;white-space:nowrap;transition:transform .15s ease,background .15s ease}
    .sn-spotify-open:hover{background:#35e879;transform:translateY(-1px);color:#071008!important}
    .sn-spotify-open svg{width:21px;height:21px;flex:0 0 21px}
    </style>""", unsafe_allow_html=True)
    st.markdown(f"**Duygu frekansın · {frequency_hz} Hz**")
    st.caption("Kendi duygu bildiriminle eşleştirilen deneysel frekans. Katalogda bu değeri açıkça belirten kayıtlar gösterilir.")
    if st.session_state.get("sn_frequency_error"):
        st.info("Spotify frekans kataloğuna şu anda ulaşılamıyor. Biraz sonra yeniden deneyin.")
    tracks = st.session_state.get("sn_frequency_tracks", [])
    if tracks:
        for index, track in enumerate(tracks):
            _spotify_track_card(track, f"frequency_{frequency_hz}_{index}_{track.get('id', 'x')}")
    elif st.session_state.get("sn_frequency_missing"):
        st.info(f"Müzik kataloğunda {frequency_hz} Hz adıyla açıkça eşleşen kayıt bulunamadı.")
