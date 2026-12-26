from music_personalization import build_query_plan, select_tracks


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
