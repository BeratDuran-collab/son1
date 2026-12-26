import pytest

from music_personalization import (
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
