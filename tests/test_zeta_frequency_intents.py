from zeta_nlu import parse

def test_zeta_explains_emotion_frequency_spotify_open():
    assert parse("Duyguma göre çıkan 396 Hz kaydını Spotify'da aç").name == "explain_site"

def test_zeta_does_not_offer_artist_or_playlist_personalization():
    assert parse("Sevdiğim sanatçıları seçmek istiyorum").name == "unknown"
    assert parse("Kişisel müzik listemi oluştur").name == "unknown"
