# Spektral Nabız — müzik önerileri

Spektral Nabız müzik alanı kullanıcının Spotify hesabını bağlamaz ve çalma listesi oluşturmaz. Yalnızca herkese açık katalog verilerini aramak için Spotify Web API'nin Client Credentials akışını kullanır.

## Nasıl çalışır?

- Sanatçı ve şarkı gösterim bilgileri, albüm kapağı dâhil, herkese açık iTunes kataloğundan alınır.
- Spotify Client ID ve Client Secret mevcutsa uygulama her önerilen parça için Spotify kataloğunda sanatçı + şarkı adı eşleşmesi arar.
- Güvenilir eşleşme bulunduğunda yeşil Spotify düğmesi gerçek Spotify parça sayfasına gider: `https://open.spotify.com/track/...`.
- Eşleşme bulunamazsa veya Spotify API geçici olarak erişilemezse uygulama ilgili şarkı/sanatçı aramasına geri döner; yanlış bir parçayı kesin eşleşme gibi göstermez.
- Spotify kullanıcı girişi, kullanıcı izni, Premium üyelik veya çalma listesi oluşturma akışı bu özellikte kullanılmaz.

## Streamlit Secrets

Aşağıdaki anahtarlar Streamlit Cloud → Manage app → Settings → Secrets alanında tanımlı olmalıdır:

```toml
SPOTIFY_CLIENT_ID = "..."
SPOTIFY_CLIENT_SECRET = "..."
```

Client Secret yalnızca Streamlit sunucu tarafında kullanılır; tarayıcıya gönderilmez. Uygulama Client Credentials akışıyla herkese açık arama/katalog verisine erişir. Access token önbelleğe alınır ve süresi dolmadan yeniden istenmez.

## Sınırlar

Spotify API arama sonuçları her zaman birebir doğru eşleşme sağlamayabilir. Uygulama bu nedenle hem parça adını hem sanatçıyı kontrol eder; yeterince yakın eşleşme yoksa arama bağlantısını kullanır. Spotify bağlantısının açılması, parçanın otomatik çalacağı anlamına gelmez; çalma işlemi Spotify uygulamasında kullanıcı tarafından başlatılır.
