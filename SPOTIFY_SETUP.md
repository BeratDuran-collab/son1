# Spotify entegrasyonu kurulumu

Bu entegrasyon Spotify Web API ile geniş sanatçı kataloğunda arama yapar ve kullanıcı onayıyla kişisel çalma listeleri oluşturur.

## 1. Spotify Developer uygulaması

1. Spotify Developer Dashboard'da bir uygulama oluşturun.
2. Redirect URI olarak tam olarak https://spektralnabiz.streamlit.app ekleyin. Yerel testte http://localhost:8501 adresini de ekleyebilirsiniz.
3. Client ID ve Client Secret değerlerini alın.
4. Spotify Developer Dashboard ve Streamlit Secrets içindeki Redirect URI değerlerinin birebir aynı olduğundan emin olun.

Özel alan adı kullanılıyorsa Redirect URI olarak o alan adını kullanın.

## 2. Streamlit Cloud Secrets

Streamlit Cloud → uygulama → Settings → Secrets bölümüne şu yeni anahtarları ekleyin:

SPOTIFY_CLIENT_ID = "..."

SPOTIFY_CLIENT_SECRET = "..."

SPOTIFY_REDIRECT_URI = "https://spektralnabiz.streamlit.app"

Client Secret değerini GitHub'a, kaynak dosyalara veya tarayıcı tarafındaki JavaScript'e koymayın.

## 3. İzinler

Spotify hesabı bağlantısı yalnızca çalma listesi oluşturmak için playlist-modify-private ve playlist-modify-public izinlerini ister. Sanatçı araması sunucudaki Client Credentials akışıyla yapılır. Kullanıcı token'ları kod deposuna yazılmaz.

## 4. Tercih profili ve saklama

Müzik tercihleri mevcut Streamlit oturumunda tutulur. Firebase ve veri altyapısı korunacağı için bu sürümde tercihler buluta yazılmaz. Oturumlar arasında kullanmak için Analiz sayfasındaki JSON dışa aktarma/içe aktarma özelliğini kullanın.

## 5. Spotify API sınırları

Sanatçı araması sayfa başına en fazla 10 sonuç gösterir ve offset ile sonraki sayfaya geçer. Parça aramaları da API'nin 10 sonuç sınırına uyar. İstek sınırlaması yanıtı alınırsa uygulama Retry-After bilgisini kullanıcıya gösterir.

Spotify çalma listesi oluşturma POST /me/playlists, listeye parça ekleme POST /playlists/{id}/items uç noktasını kullanır.

## 6. Frekans ve bilimsel sınırlar

Spotify şarkılarına yapay Hz tonu eklenmez ve parçalara doğrulanmamış frekans etiketi atanmaz. Spektral Nabız frekans önerisini ayrı bir deneysel ses katmanı olarak gösterir. BPM/HRV, kullanıcının ölçüm geçmişiyle karşılaştırılır; EKG tek başına öznel duyguyu belirlemez veya tıbbi tanı oluşturmaz.
