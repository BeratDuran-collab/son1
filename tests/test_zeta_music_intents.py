from zeta_nlu import parse


def test_zeta_recognizes_spotify_connection_request():
    assert parse("Zeta Spotify hesabımı bağla").name == "explain_site"


def test_zeta_recognizes_personal_playlist_request():
    assert parse("Kişisel müzik listemi oluştur").name == "explain_site"


def test_zeta_recognizes_artist_preference_request():
    assert parse("Sevdiğim sanatçıları seçmek istiyorum").name == "explain_site"
