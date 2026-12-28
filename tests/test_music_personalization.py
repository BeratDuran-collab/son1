import pytest

from music_personalization import (
    build_query_plan,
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


def test_frequency_tracks_only_include_explicit_hz_catalog_matches(monkeypatch):
    from music_personalization import _frequency_tracks
    rows = [
        {"id": "a", "uri": "spotify:track:a", "name": "396 Hz Meditation"},
        {"id": "b", "uri": "spotify:track:b", "name": "Relaxing Meditation"},
        {"id": "c", "uri": "spotify:track:c", "name": "396Hz Deep Tone"},
    ]
    monkeypatch.setattr("music_personalization._itunes_track_rows", lambda query: rows)
    found, missing = _frequency_tracks("client", "secret", [396, 432])
    assert [row["id"] for row in found] == ["a", "c"]
    assert missing == [432]



def test_itunes_track_fallback_keeps_cover_without_fake_spotify_track_link(monkeypatch):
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
    from music_personalization import _spotify_track_page_url
    assert _spotify_track_page_url(rows[0]) == ""


def test_frequency_tracks_accept_public_catalog_rows_without_spotify_uri(monkeypatch):
    from music_personalization import _frequency_tracks

    rows = [
        {"id": "itunes-1", "name": "334 Hz Tone", "album": {"name": "Deep Sound"}},
        {"id": "itunes-2", "name": "334Hz Meditation", "album": {"name": "Ambient"}},
    ]
    monkeypatch.setattr("music_personalization._itunes_track_rows", lambda query: rows)
    found, missing = _frequency_tracks("client", "secret", [334])
    assert [row["id"] for row in found] == ["itunes-1", "itunes-2"]
    assert missing == []


def test_artist_search_uses_public_catalog_without_spotify_credentials(monkeypatch):
    from music_personalization import _artist_search

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"results": [{
                "artistId": 123,
                "artistName": "Yung Ouzo",
                "primaryGenreName": "Hip-Hop/Rap",
            }]}

    monkeypatch.setattr("music_personalization.requests.get", lambda *args, **kwargs: FakeResponse())
    _artist_search.clear()
    rows = _artist_search("", "", "Yung Ouzo", 0)
    assert rows[0]["name"] == "Yung Ouzo"
    assert rows[0]["id"] == "itunes-123"
    assert rows[0]["url"].startswith("https://open.spotify.com/search/")


def test_collect_tracks_keeps_public_catalog_rows_without_spotify_uri(monkeypatch):
    from music_personalization import _collect_tracks

    rows = [
        {"id": "itunes-1", "name": "One", "artists": [{"name": "Artist"}]},
        {"id": "itunes-2", "name": "Two", "artists": [{"name": "Artist"}]},
    ]
    monkeypatch.setattr("music_personalization._track_search", lambda *args: rows)
    result = _collect_tracks(["artist:Artist"], "", "", [], 0)
    assert [row["id"] for row in result] == ["itunes-1", "itunes-2"]



def test_track_search_uses_spotify_catalog_directly_for_every_result(monkeypatch):
    from music_personalization import _track_search

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"tracks": {"items": [
                {
                    "id": "spotify123456789",
                    "name": "Şarkı Bir",
                    "artists": [{"name": "Yung Ouzo"}],
                    "external_urls": {"spotify": "https://open.spotify.com/track/spotify123456789"},
                    "album": {"images": []},
                },
                {
                    "id": "spotify987654321",
                    "name": "Şarkı İki",
                    "artists": [{"name": "Yung Ouzo"}],
                    "external_urls": {"spotify": "https://open.spotify.com/track/spotify987654321"},
                    "album": {"images": []},
                },
            ]}}

    monkeypatch.setattr("music_personalization._spotify_access_token", lambda *args: "test-token")
    monkeypatch.setattr("music_personalization.requests.get", lambda *args, **kwargs: FakeResponse())
    _track_search.clear()

    result = _track_search("client-id", "client-secret", "artist:Yung Ouzo")
    assert len(result) == 2
    assert all(row["catalog_source"] == "spotify" for row in result)
    assert all(row["spotify_id"] == row["id"] for row in result)
    assert all(row["external_urls"]["spotify"].startswith("https://open.spotify.com/track/") for row in result)


def test_track_search_uses_public_catalog_when_spotify_returns_no_results(monkeypatch):
    from music_personalization import _track_search

    monkeypatch.setattr("music_personalization._spotify_access_token", lambda *args: "test-token")

    class EmptySpotifyResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"tracks": {"items": []}}

    class ItunesResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"results": [{
                "trackId": 42,
                "trackName": "Örnek Şarkı",
                "artistName": "Yung Ouzo",
                "collectionName": "Örnek Albüm",
                "artworkUrl100": "https://example.test/100x100bb.jpg",
            }]}

    monkeypatch.setattr("music_personalization.requests.get", lambda url, **kwargs:
                        EmptySpotifyResponse() if "api.spotify.com" in url else ItunesResponse())
    monkeypatch.setattr("music_personalization._spotify_match_track", lambda *args: None)
    _track_search.clear()
    rows = _track_search("client-id", "client-secret", 'artist:"Yung Ouzo"')

    assert len(rows) == 1
    assert rows[0]["name"] == "Örnek Şarkı"
    assert rows[0]["catalog_source"] == "public_catalog"
    assert rows[0]["spotify_search_uri"].startswith("spotify:search:")
    assert "Yung%20Ouzo" in rows[0]["spotify_search_uri"]


def test_track_search_retries_clean_query_without_spotify_field_filters(monkeypatch):
    from music_personalization import _track_search

    calls = []

    class FakeResponse:
        def __init__(self, query):
            self.query = query

        def raise_for_status(self):
            return None

        def json(self):
            if self.query == 'artist:"Yung Ouzo"':
                return {"tracks": {"items": []}}
            return {"tracks": {"items": [{
                "id": "spotify12345678901234567890",
                "name": "Örnek Şarkı",
                "artists": [{"name": "Yung Ouzo"}],
                "external_urls": {"spotify": "https://open.spotify.com/track/spotify12345678901234567890"},
                "album": {"images": []},
            }]}}

    monkeypatch.setattr("music_personalization._spotify_access_token", lambda *args: "test-token")

    def fake_get(url, params=None, **kwargs):
        calls.append(params["q"])
        return FakeResponse(params["q"])

    monkeypatch.setattr("music_personalization.requests.get", fake_get)
    _track_search.clear()
    rows = _track_search("client-id", "client-secret", 'artist:"Yung Ouzo"')
    assert len(rows) == 1
    assert calls[0] == 'artist:"Yung Ouzo"'
    assert calls[1] == "Yung Ouzo"


def test_spotify_match_rejects_same_title_from_different_artist(monkeypatch):
    from music_personalization import _spotify_match_track

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"tracks": {"items": [{
                "id": "wrong",
                "name": "Örnek Şarkı",
                "artists": [{"name": "Başka Sanatçı"}],
                "external_urls": {"spotify": "https://open.spotify.com/track/wrong"},
            }]}}

    monkeypatch.setattr("music_personalization._spotify_access_token", lambda *args: "test-token")
    monkeypatch.setattr("music_personalization.requests.get", lambda *args, **kwargs: FakeResponse())
    _spotify_match_track.clear()

    assert _spotify_match_track("client-id", "client-secret", "Örnek Şarkı", "Yung Ouzo") is None

def test_spotify_app_deep_link_targets_exact_track_and_artist():
    from music_personalization import _spotify_search_uri

    uri = _spotify_search_uri("Örnek Şarkı", "Yung Ouzo")
    assert uri.startswith("spotify:search:")
    assert "track%3A" in uri
    assert "artist%3A" in uri
    assert "Yung%20Ouzo" in uri



def test_spotify_track_page_url_never_returns_search_link():
    from music_personalization import _spotify_track_page_url

    assert _spotify_track_page_url({"id": "itunes-42", "external_urls": {
        "spotify": "https://open.spotify.com/search/Yung%20Ouzo"
    }}) == ""
    assert _spotify_track_page_url({"id": "spotify123"}) == "https://open.spotify.com/track/spotify123"
    assert _spotify_track_page_url({"spotify_id": "spotify456"}) == "https://open.spotify.com/track/spotify456"


def test_spotify_match_retries_plain_query_and_accepts_minor_title_variation(monkeypatch):
    from music_personalization import _spotify_match_track

    calls = []

    class FakeResponse:
        def __init__(self, query):
            self.query = query

        def raise_for_status(self):
            return None

        def json(self):
            if len(calls) < 2:
                return {"tracks": {"items": []}}
            return {"tracks": {"items": [{
                "id": "spotify123456789",
                "name": "Ornek Sarki (Remastered)",
                "artists": [{"name": "Yung Ouzo"}],
                "external_urls": {"spotify": "https://open.spotify.com/track/spotify123456789"},
            }]}}

    monkeypatch.setattr("music_personalization._spotify_access_token", lambda *args: "test-token")

    def fake_get(url, params=None, **kwargs):
        calls.append(params["q"])
        return FakeResponse(params["q"])

    monkeypatch.setattr("music_personalization.requests.get", fake_get)
    _spotify_match_track.clear()
    match = _spotify_match_track("client-id", "client-secret", "Örnek Şarkı", "Yung Ouzo")
    assert match is not None
    assert match["id"] == "spotify123456789"
    assert len(calls) == 3


def test_personalized_recommendations_fall_back_to_plain_artist_name(monkeypatch):
    from music_personalization import _collect_personalized_tracks

    calls = []

    def fake_collect(queries, client_id, client_secret, excluded, target_duration_ms):
        calls.append(list(queries))
        if queries == ["Yung Ouzo"]:
            return [{"id": "itunes-42", "name": "Örnek Şarkı",
                     "artists": [{"name": "Yung Ouzo"}]}]
        return []

    monkeypatch.setattr("music_personalization._collect_tracks", fake_collect)
    rows = _collect_personalized_tracks(
        ["Yung Ouzo"], ['artist:"Yung Ouzo"'], ["genre:indie"], "", ""
    )

    assert len(rows) == 1
    assert rows[0]["name"] == "Örnek Şarkı"
    assert calls[0] == ['artist:"Yung Ouzo"']
    assert calls[1] == ["Yung Ouzo"]


def test_personalized_recommendations_do_not_require_heart_history(monkeypatch):
    from music_personalization import _collect_personalized_tracks

    monkeypatch.setattr(
        "music_personalization._collect_tracks",
        lambda queries, *args: [
            {"id": "spotify123456789", "name": "Örnek Şarkı",
             "artists": [{"name": "Yung Ouzo"}]}
        ],
    )
    rows = _collect_personalized_tracks(
        ["Yung Ouzo"], [], ["genre:indie"], "", ""
    )
    assert rows


def test_track_collection_checks_more_than_twelve_selected_artist_queries(monkeypatch):
    from music_personalization import _collect_tracks

    searched = []

    def fake_search(client_id, client_secret, query):
        searched.append(query)
        return [{"id": f"track-{len(searched)}", "name": "Song",
                 "artists": [{"name": query}]}]

    monkeypatch.setattr("music_personalization._track_search", fake_search)
    queries = [f'artist:"Artist {index}"' for index in range(15)]
    rows = _collect_tracks(queries, "", "", [], 0)

    assert searched == queries
    assert len(rows) == 15
