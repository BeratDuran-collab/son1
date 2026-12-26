# Spotify entegrasyonu — merkezî Spektral Nabız hesabı

Kullanıcılar kendi Spotify hesaplarını bağlamaz. Playlist oluşturma yetkisi yalnızca proje ekibinin merkezî Spektral Nabız Spotify hesabına aittir. Kullanıcı tercihleri uygulamada kalır; playlist merkezî hesaba yazılır ve bağlantısı kullanıcıya gösterilir.

## 1. Spotify Developer uygulaması

1. Spotify Developer Dashboard'da uygulamayı açın: https://developer.spotify.com/dashboard
2. Redirect URI olarak tam olarak `https://spektralnabiz.streamlit.app` ekleyin.
3. Client ID ve Client Secret değerlerini alın.
4. Dashboard ve Streamlit Secrets içindeki Redirect URI birebir aynı olmalıdır.

## 2. Firebase'den bağımsız, kalıcı token deposu (Supabase)

Spotify refresh token Streamlit oturum belleğinde tutulmaz ve ekranda gösterilmez. Kalıcı saklama için ayrı bir Supabase projesi kullanılır; **Firebase projesine, kurallarına veya EKG yollarına hiçbir istek gönderilmez.**

1. https://supabase.com adresinden bir proje oluşturun (ücretsiz plan yeterli olabilir; kullanım sınırları Supabase'e bağlıdır).
2. Projenin **SQL Editor** alanını açın.
3. Depodaki `SPOTIFY_SUPABASE_SETUP.sql` dosyasının tamamını SQL Editor'e yapıştırıp çalıştırın. Bu, yalnızca `spotify_owner_credentials` tablosunu oluşturur ve RLS'yi etkinleştirir. Anon/authenticated kullanıcılar için erişim politikası oluşturulmaz.
4. Supabase **Project Settings → API** alanından Project URL ve `service_role` anahtarını alın. `service_role` anahtarını herkese açık paylaşmayın.
5. Streamlit Cloud → uygulama → Settings → Secrets alanına aşağıdaki değerleri ekleyin:

```toml
SPOTIFY_CLIENT_ID = "..."
SPOTIFY_CLIENT_SECRET = "..."
SPOTIFY_REDIRECT_URI = "https://spektralnabiz.streamlit.app"
SUPABASE_URL = "https://PROJECT_REF.supabase.co"
SUPABASE_SERVICE_ROLE_KEY = "..."
```

Refresh token Supabase'e gönderilmeden önce sunucu tarafında şifrelenir. Şifreleme anahtarı Spotify Client Secret'tan türetilir; token kaynak koduna, tarayıcıya, GitHub'a veya sohbet mesajına yazılmaz. Client Secret değiştirilirse merkezî Spotify hesabını yeniden yetkilendirmek gerekir. Supabase service role anahtarı yalnızca Streamlit Secrets'te kalmalıdır.

## 3. Merkezî Spotify hesabını bir kez yetkilendirme

1. Spektral Nabız'da proje yöneticisi/admin hesabıyla giriş yapın.
2. Analiz sayfasındaki Spotify alanında **Spektral Nabız Spotify hesabını bir kez yetkilendir** bağlantısına basın.
3. Spotify giriş ekranında merkezî Spektral Nabız Spotify hesabıyla giriş yapıp izinleri onaylayın.
4. Uygulamaya döndüğünüzde refresh token ve hesap kimliği otomatik olarak Supabase tablosuna şifreli kaydedilir. Token hiçbir zaman ekranda gösterilmez veya elle kopyalanmaz.
5. Spotify alanında **Merkezî hesap hazır** görünmelidir.

Gerekli izinler `playlist-modify-private` ve `playlist-modify-public` kapsamlarıdır. Refresh token şifreli olarak Supabase'te tutulur. Token iptal edilir veya Spotify'ın belirlediği yenileme süresi biterse admin hesabıyla yetkilendirmeyi tekrarlayın.

## 4. Playlist içeriği

- Kullanıcı 174, 396, 432, 528, 639 ve/veya 741 Hz seçeneklerini seçebilir.
- Uygulama Spotify kataloğunda arama yapar; yalnızca parça adı veya albüm adında seçilen Hz değeri açıkça bulunan mevcut kayıtları ekler.
- Spotify kataloğunda bulunmayan frekans için sahte kayıt veya yapay ses oluşturulmaz; kullanıcıya hangi Hz kayıtlarının bulunamadığı bildirilir.
- Seçilen sanatçı başına birkaç parça aranır; tür ve duygu tercihleri ek müzik seçimini destekler.
- Playlist merkezî Spektral Nabız hesabında oluşturulur ve **Spotify'da çal** bağlantısı gösterilir.
- Dinleyicinin kendi Spotify hesabını uygulamaya bağlaması gerekmez. Spotify bağlantısının açılması/oynatılması Spotify hesabı ve uygulaması gerektirir; Free hesapta reklam ve oynatma kısıtları Spotify tarafından belirlenir.

## 5. Erişim katmanı ve Premium konusu

Dinleyicinin kendi Spotify hesabını uygulamaya bağlamaması, Spotify Developer erişim şartlarını ortadan kaldırmaz. Spotify Personal erişimi Premium hesapla ilişkilidir ve uygulama erişim/allowlist sınırlarına tabidir. Bu nedenle merkezî hesapta playlist oluşturmanın Premium gerektirmeyeceği garanti edilemez. Daha geniş son kullanıcı erişimi Spotify'ın onayladığı uygun erişim katmanına bağlıdır.

Resmî belgeler:
- https://developer.spotify.com/personal
- https://developer.spotify.com/documentation/web-api/reference/create-playlist
- https://developer.spotify.com/documentation/web-api/concepts/refresh-tokens

## 6. API davranışı

Playlist oluşturma `POST /me/playlists`, parça ekleme `POST /playlists/{playlist_id}/items` uç noktalarını kullanır. Kullanıcı tokenı tarayıcıya gönderilmez; merkezî token yalnızca Streamlit sunucusunda çözülür ve Spotify API çağrıları için kullanılır. Kalıcı şifreli kayıt Supabase'tedir; Firebase'e dokunulmaz.