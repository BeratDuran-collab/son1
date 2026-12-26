import pytest

from music_personalization import (
    _signed_oauth_state,
    _valid_oauth_state,
    build_query_plan,
    select_tracks,
)


def test_query_plan_respects_preferences_and_exclusions():
    preferred, mood = build_query_plan(
        ["Murda", "Yung Ouzo"],
        ["Rap / Hip-Hop", "Pop"],
        ["Pop"],
        "Odak",
        "Türkçe",
        "akustik",
    )
    assert any("artist:Murda" in query for query in preferred)
    assert any("genre:rap" in query for query in preferred)
    assert not any(query.split(" NOT ", 1)[0] == "genre:pop" for query in preferred)
    assert any("NOT genre:pop" in query for query in preferred)
    assert any("lo-fi" in query for query in mood)
    assert all(len(query) < 300 for query in preferred + mood)


def test_select_tracks_deduplicates_and_excludes_artists():
    rows = [
        {"id": "1", "uri": "spotify:track:1", "artists": [{"name": "Allowed"}]},
        {"id": "2", "uri": "spotify:track:2", "artists": [{"name": "Blocked"}]},
        {"id": "1", "uri": "spotify:track:1", "artists": [{"name": "Allowed"}]},
        {"id": "3", "uri": "spotify:track:3", "artists": [{"name": "Allowed"}], "is_playable": False},
    ]
    result = select_tracks(rows, ["Blocked"], 10)
    assert [row["id"] for row in result] == ["1"]


def test_select_tracks_caps_requested_limit():
    rows = [{"id": str(i), "uri": f"spotify:track:{i}", "artists": []} for i in range(60)]
    assert len(select_tracks(rows, [], 999)) == 50



def test_select_tracks_targets_real_duration_and_keeps_track_cap():
    rows = [
        {
            "id": str(i),
            "uri": f"spotify:track:{i}",
            "artists": [{"name": "Artist"}],
            "duration_ms": 210000,
        }
        for i in range(20)
    ]
    result = select_tracks(rows, [], 50, 30 * 60 * 1000)
    assert sum(row["duration_ms"] for row in result) >= 30 * 60 * 1000
    assert len(result) <= 50


def test_signed_oauth_state_survives_session_independent_validation():
    state = _signed_oauth_state("test-client-secret")
    assert _valid_oauth_state(state, "test-client-secret")
    assert not _valid_oauth_state(state, "different-secret")
    assert not _valid_oauth_state("invalid", "test-client-secret")



def test_query_plan_uses_self_reported_emotion_as_primary_mood():
    _, mood = build_query_plan(
        ["Murda"],
        [],
        [],
        "Enerji",
        emotion_text="Şu anda gergin ve öfkeli hissediyorum",
    )
    assert any("ambient" in query or "chill" in query for query in mood)
    assert not any("genre:edm" in query for query in mood)


def test_query_plan_falls_back_to_optional_goal_without_emotion():
    _, mood = build_query_plan(
        ["Yung Ouzo"],
        [],
        [],
        "Odak",
        emotion_text="",
    )
    assert any("lo-fi" in query for query in mood)


def test_create_playlist_uses_central_account_and_adds_only_track_uris(monkeypatch):
    calls = []
    responses = [
        {"id": "playlist-123", "external_urls": {"spotify": "https://open.spotify.com/playlist/playlist-123"}},
        {},
    ]

    def fake_owner_api(method, endpoint, client_id, client_secret, body=None):
        calls.append((method, endpoint, body))
        return responses.pop(0)

    monkeypatch.setattr("music_personalization._owner_api", fake_owner_api)
    result = __import__("music_personalization")._create_playlist(
        "client", "secret", "Test playlist", "Test description",
        [{"uri": "spotify:track:one"}, {"uri": "spotify:track:two"},
         {"uri": "not-a-track"}, {"uri": "spotify:track:one"}],
        False,
    )

    assert calls[0][0:2] == ("POST", "/me/playlists")
    assert calls[0][2]["public"] is False
    assert calls[1] == ("POST", "/playlists/playlist-123/items", {"uris": ["spotify:track:one", "spotify:track:two"]})
    assert result["count"] == 2
    assert result["url"].endswith("playlist-123")


def test_create_playlist_rejects_empty_track_list():
    import pytest
    from music_personalization import SpotifyIntegrationError, _create_playlist

    with pytest.raises(SpotifyIntegrationError):
        _create_playlist("client", "secret", "Empty", "No tracks", [], False)


def test_frequency_tracks_only_include_explicit_hz_catalog_matches(monkeypatch):
    from music_personalization import _frequency_tracks
    rows = [
        {"id": "a", "uri": "spotify:track:a", "name": "396 Hz Meditation"},
        {"id": "b", "uri": "spotify:track:b", "name": "Relaxing Meditation"},
        {"id": "c", "uri": "spotify:track:c", "name": "396Hz Deep Tone"},
    ]
    monkeypatch.setattr("music_personalization._track_search", lambda *args: rows)
    found, missing = _frequency_tracks("client", "secret", [396, 432])
    assert [row["id"] for row in found] == ["a", "c"]
    assert missing == [432]



def test_oauth_state_contains_random_nonce_and_rejects_tampering():
    from music_personalization import _signed_oauth_state, _valid_oauth_state

    first = _signed_oauth_state("client-secret")
    second = _signed_oauth_state("client-secret")
    assert first != second
    assert _valid_oauth_state(first, "client-secret")
    assert not _valid_oauth_state(first, "wrong-secret")
    changed = ("A" if first[-1] != "A" else "B") + first[1:]
    assert not _valid_oauth_state(changed, "client-secret")


def test_spotify_owner_store_encrypts_before_persisting(monkeypatch):
    import spotify_owner_store as store

    saved = {}

    class FakeResponse:
        ok = True
        status_code = 201

        def json(self):
            return [{
                "owner_user_id": saved["owner_user_id"],
                "refresh_token_encrypted": saved["refresh_token_encrypted"],
            }]

    monkeypatch.setattr(store, "_settings", lambda: ("https://example.supabase.co", "service-role"))
    monkeypatch.setattr(store.requests, "post", lambda *args, **kwargs: (
        saved.update(kwargs["json"]) or FakeResponse()
    ))
    monkeypatch.setattr(store.requests, "get", lambda *args, **kwargs: FakeResponse())

    store.save_owner_credentials("sensitive-refresh-token", "spotify-user-123", "client-secret")

    assert saved["refresh_token_encrypted"] != "sensitive-refresh-token"
    assert "sensitive-refresh-token" not in saved["refresh_token_encrypted"]
    assert store.load_owner_credentials("client-secret") == {
        "refresh_token": "sensitive-refresh-token",
        "user_id": "spotify-user-123",
    }


def test_spotify_owner_store_fails_closed_without_supabase(monkeypatch):
    import spotify_owner_store as store

    monkeypatch.setattr(store, "_secret", lambda name: "")
    assert store.storage_is_configured() is False
    with pytest.raises(store.SpotifyOwnerStoreError):
        store.load_owner_credentials("client-secret")



def test_itunes_track_fallback_keeps_cover_and_spotify_search_link(monkeypatch):
    from music_personalization import _itunes_track_rows

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"results": [{
                "trackId": 42,
                "trackName": "Örnek Şarkı",
                "artistName": "Yung Ouzo",
                "collectionName": "Örnek Albüm",
                "artworkUrl100": "https://example.test/100x100bb.jpg",
                "trackTimeMillis": 180000,
            }]}

    monkeypatch.setattr("music_personalization.requests.get", lambda *args, **kwargs: FakeResponse())
    rows = _itunes_track_rows('artist:"Yung Ouzo"')
    assert rows[0]["name"] == "Örnek Şarkı"
    assert rows[0]["artists"][0]["name"] == "Yung Ouzo"
    assert rows[0]["album"]["images"][0]["url"].endswith("600x600bb.jpg")
    assert rows[0]["external_urls"]["spotify"].startswith("https://open.spotify.com/search/")


def test_frequency_tracks_accept_public_catalog_rows_without_spotify_uri(monkeypatch):
    from music_personalization import _frequency_tracks

    rows = [
        {"id": "itunes-1", "name": "334 Hz Tone", "album": {"name": "Deep Sound"}},
        {"id": "itunes-2", "name": "334Hz Meditation", "album": {"name": "Ambient"}},
    ]
    monkeypatch.setattr("music_personalization._track_search", lambda *args: rows)
    found, missing = _frequency_tracks("client", "secret", [334])
    assert [row["id"] for row in found] == ["itunes-1", "itunes-2"]
    assert missing == []
