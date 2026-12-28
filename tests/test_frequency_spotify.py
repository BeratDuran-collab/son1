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
