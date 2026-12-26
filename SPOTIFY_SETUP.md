# Spotify entegrasyonu kurulumu

Bu entegrasyon Spotify Web API ile geniş sanatçı kataloğunda arama yapar ve kullanıcı onayıyla kişisel çalma listeleri oluşturur.

## 1. Spotify Developer uygulaması

1. Spotify Developer Dashboard'da bir uygulama oluşturun. Uygulama sahibinin Spotify Premium hesabı olması gerekir.
2. Redirect URI olarak tam olarak https://spektralnabiz.streamlit.app ekleyin. Yerel testte loopback istisnası olarak http://127.0.0.1:8501 adresini ekleyebilirsiniz. `localhost` kullanmayın.
3. Client ID ve Client Secret değerlerini alın.
4. Spotify Developer Dashboard ve Streamlit Secrets içindeki Redirect URI değerlerinin birebir aynı olduğundan emin olun.

Özel alan adı kullanılıyorsa Redirect URI olarak o alan adını kullanın.

## 2. Streamlit Cloud Secrets

Streamlit Cloud → uygulama → Settings → Secrets bölümüne şu yeni anahtarları ekleyin:

SPOTIFY_CLIENT_ID = "..."

SPOTIFY_CLIENT_SECRET = "..."

SPOTIFY_REDIRECT_URI = "https://spektralnabiz.streamlit.app"

Client Secret değerini GitHub'a, kaynak dosyalara veya tarayıcı tarafındaki JavaScript'e koymayın.


## 3. Spotify erişim katmanı ve kullanıcı sınırı

Spotify Developer Dashboard'da uygulamanın **Web API tier** değerini kontrol edin. Personal tier kişisel ve ticari olmayan deneme içindir; uygulama sahibi Spotify Premium kullanıcısı olmalı ve uygulama sahibi dışında en fazla beş Spotify hesabı User Management allowlist'ine eklenebilir. Allowlist'te olmayan hesaplar OAuth onayı verse bile API çağrılarında 403 alır.

Spektral Nabız'ı jüri/son kullanıcıların geniş biçimde kullanacağı herkese açık bir Spotify entegrasyonu olarak sunmak için Personal tier yeterli değildir. Spotify Business tier başvurusu, kayıtlı işletme doğrulaması (KYB) ve Spotify onayı gerekir. Onay alınmadan bu sınırları aşmaya çalışmayın; uygulama bu durumda Spotify özelliklerini yalnızca yetkili test hesaplarında çalıştırabilir.

## 4. İzinler

Spotify hesabı bağlantısı yalnızca çalma listesi oluşturmak için playlist-modify-private ve playlist-modify-public izinlerini ister. Sanatçı araması sunucudaki Client Credentials akışıyla yapılır. Kullanıcı token'ları kod deposuna yazılmaz.

## 5. Tercih profili ve saklama

Müzik tercihleri mevcut Streamlit oturumunda tutulur. Firebase ve veri altyapısı korunacağı için bu sürümde tercihler buluta yazılmaz. Oturumlar arasında kullanmak için Analiz sayfasındaki JSON dışa aktarma/içe aktarma özelliğini kullanın.

## 6. Spotify API sınırları

Sanatçı araması sayfa başına en fazla 10 sonuç gösterir ve offset ile sonraki sayfaya geçer. Parça aramaları da API'nin 10 sonuç sınırına uyar. Hız sınırı (429) yanıtında Retry-After bilgisi gösterilir. Spotify `QUOTA_EXCEEDED` döndürürse uygulama otomatik tekrar yapmaz; kota penceresinin yenilenmesini bekleyin.

Spotify çalma listesi oluşturma POST /me/playlists, listeye parça ekleme POST /playlists/{id}/items uç noktasını kullanır.

## 7. Frekans ve bilimsel sınırlar

Spotify şarkılarına yapay Hz tonu eklenmez ve parçalara doğrulanmamış frekans etiketi atanmaz. Spektral Nabız frekans önerisini ayrı bir deneysel ses katmanı olarak gösterir. BPM/HRV, kullanıcının ölçüm geçmişiyle karşılaştırılır; EKG tek başına öznel duyguyu belirlemez veya tıbbi tanı oluşturmaz.
