# Spektral Nabız — müzik önerileri

Spektral Nabız müzik alanı Spotify hesabı bağlamaz, Spotify OAuth kullanmaz ve çalma listesi oluşturmaz.

## Nasıl çalışır?

- Sanatçı arama ve şarkı bilgileri herkese açık iTunes müzik kataloğundan alınır.
- Şarkı kartında albüm kapağı, sanatçı adı ve parça adı gösterilir.
- Yeşil Spotify düğmesi, ilgili sanatçı ve şarkı adını Spotify aramasında açar.
- Duygu ile eşleştirilen frekans için katalogda adı açıkça eşleşen bir kayıt bulunursa ayrı bir kapaklı kart gösterilir. Eşleşme bulunmazsa sahte şarkı üretilmez.
- Kullanıcının Spotify hesabını bağlaması, Spotify Client ID/Client Secret veya Premium hesabı gerekmez.

## Yapılandırma

Bu müzik kartı akışı için Streamlit Secrets alanına Spotify OAuth bilgisi eklemek gerekmez. Eski `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI`, `SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` değerleri bu özellik tarafından kullanılmaz. İstersen eski Supabase tablosunu daha sonra ayrıca silebilirsin; uygulama artık ona erişmez.

## Katalog ve bağlantı notu

Şarkı bilgileri herkese açık katalogdan gelir; Spotify düğmesi Spotify'da ilgili arama sorgusunu açar. Bu yöntem, Spotify Web API erişim katmanı kaynaklı 403 hatasını müzik kartı akışından çıkarır. Spotify aramasında sonuçların görünmesi ve parçanın çalınabilmesi Spotify'ın kendi hizmetine ve kullanıcının cihaz/hesap durumuna bağlıdır.
