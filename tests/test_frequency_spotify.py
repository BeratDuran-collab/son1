from frequency_spotify import _frequency_tracks, _spotify_track_open_uri

def test_frequency_tracks_only_include_explicit_hz_catalog_matches(monkeypatch):
    rows = [
        {"id":"itunes-a","name":"396 Hz Meditation","artists":[{"name":"Artist A"}],"album":{"name":"Single","images":[]}},
        {"id":"itunes-b","name":"Relaxing Meditation","artists":[{"name":"Artist B"}],"album":{"name":"Single","images":[]}},
        {"id":"itunes-c","name":"396Hz Deep Tone","artists":[{"name":"Artist C"}],"album":{"name":"Single","images":[]}},
    ]
    monkeypatch.setattr("frequency_spotify._itunes_track_rows",lambda query:rows)
    monkeypatch.setattr("frequency_spotify._spotify_match_track",lambda *args:None)
    found,missing=_frequency_tracks("","",[396,432])
    assert [row["id"] for row in found]==["itunes-a","itunes-c"]
    assert missing==[432]

def test_frequency_track_opens_only_real_spotify_track_uri():
    assert _spotify_track_open_uri({"id":"1234567890abcdef"})=="spotify:track:1234567890abcdef"
    assert _spotify_track_open_uri({"id":"itunes-42"})==""
    assert _spotify_track_open_uri({})==""

def test_itunes_catalog_rows_build_valid_spotify_search_url(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [{
                    "trackId": 123,
                    "trackName": "396 Hz Meditation",
                    "artistName": "Artist A",
                    "collectionName": "Single",
                    "artworkUrl100": "https://example.com/100x100bb.jpg",
                    "trackTimeMillis": 180000,
                }]
            }

    monkeypatch.setattr("frequency_spotify.requests.get", lambda *args, **kwargs: FakeResponse())
    from frequency_spotify import _itunes_track_rows

    rows = _itunes_track_rows("396 Hz")
    assert len(rows) == 1
    assert rows[0]["external_urls"]["spotify"] == (
        "https://open.spotify.com/search/Artist%20A%20396%20Hz%20Meditation"
    )
    assert rows[0]["id"] == "itunes-123"
