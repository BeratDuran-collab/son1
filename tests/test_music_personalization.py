from music_personalization import (
    _signed_oauth_state,
    _valid_oauth_state,
    build_query_plan,
    select_tracks,
)


def test_query_plan_respects_preferences_and_exclusions():
    preferred, mood = build_query_plan(
        ["Murda", "Yanguzo"],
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
        ["Yanguzo"],
        [],
        [],
        "Odak",
        emotion_text="",
    )
    assert any("lo-fi" in query for query in mood)
