# Spektral Nabız | ZETA

ESP32 + AD8232 EKG telemetrisi, oturum bazlı EKG analizi, görsel uyaran deney kayıtları ve Zeta metin/ses arayüzünü içeren Streamlit uygulaması.

## 1. Yerelde çalıştırma

Python 3.10–3.12 önerilir.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Uygulama giriş ekranında Firebase yapılandırması yoksa kontrollü hata gösterir; secrets olmadan kimlik doğrulama ve bulut veri erişimi çalışmaz. Test sinyali, gerçek sensör verisi değildir.

## 2. Streamlit Community Cloud

1. Bu deponun kök dizininde `app.py` ve `requirements.txt` bulunmalıdır.
2. GitHub deposunu Streamlit Community Cloud'a bağlayın ve ana dosya olarak `app.py` seçin.
3. Streamlit Cloud → App → Settings → Secrets alanına `.streamlit/secrets.toml.example` dosyasındaki gerçek değerleri TOML olarak girin. Örnek dosyadaki `YOUR_...` metinlerini gerçek bilgilerle değiştirin.
4. `secrets.toml`, API anahtarı, parola veya cihaz kimlik bilgilerini GitHub'a yüklemeyin.

## 3. Firebase Authentication / Google OAuth

Firebase Console → Authentication → Sign-in method bölümünde **Email/Password** yöntemini etkinleştirin. Google girişi için ayrıca **Google** sağlayıcısını etkinleştirin. Gmail üzerinden 6 haneli doğrulama kodu kullanacaksanız `AUTH_SIGNING_SECRET` değerini en az 32 karakterlik rastgele özel anahtarla değiştirin (ör. `python -c "import secrets; print(secrets.token_urlsafe(48))"`). Bu özel anahtar yoksa kod doğrulaması açılmaz; uygulama Firebase e-posta doğrulama bağlantısına geri döner. Firebase Web API Key, HMAC imzalama anahtarı olarak kullanılmaz.

Google Cloud Console'da web OAuth Client ID oluşturun. Authorized JavaScript origins alanına aşağıdakileri ekleyin:

- `https://spektralnabiz.streamlit.app`
- `http://localhost:8501`

Aynı web client ID'yi Streamlit Secrets içindeki `GOOGLE_OAUTH_CLIENT_ID` alanına yazın. Firebase Google sağlayıcısında da ilgili web client ID'nin doğru olduğundan emin olun. Google OAuth, GIS ID token'ını Firebase `accounts:signInWithIdp` REST uç noktasına değiştirir; Google sağlayıcısı Firebase Console'da etkin değilse buton doğrulama hatası verir.

## 4. Firebase Realtime Database kuralları ve cihaz hesabı

`firebase_database.rules.json` dosyasındaki kuralları Firebase Realtime Database → Rules alanına uygulayın. Varsayılan erişim kapalıdır.

1. Firebase Authentication'da ESP32 için ayrı, yalnızca cihazda kullanılacak bir e-posta/şifre hesabı oluşturun.
2. Bu hesabın Firebase UID değerini `device_accounts/grup1` kaydına string olarak yazın.
3. Uygulamaya giriş yapacak her kullanıcı için kendi UID alanında `project_members/{USER_UID}/grup1 = true` kaydını yetkili Firebase Console yöneticisi olarak oluşturun.
4. Kullanıcı kimliği veya cihaz parolasını uygulama koduna ya da GitHub deposuna eklemeyin. Cihaz hesabına yalnızca gerekli erişim verin.

Örnek veri yapısı:

```json
{
  "device_accounts": { "grup1": "ESP32_DEVICE_FIREBASE_UID" },
  "project_members": {
    "APP_USER_FIREBASE_UID": { "grup1": true }
  },
  "device_streams": {
    "grup1": {
      "son_veri": {
        "fs": 250,
        "seq": 1760000001,
        "timestamp": 1760000001,
        "samples": [2048, 2052, 2070]
      },
      "packets": {
        "1760000001": {
          "fs": 250,
          "seq": 1760000001,
          "timestamp": 1760000001,
          "samples": [2048, 2052, 2070]
        }
      }
    }
  }
}
```

Bu örnekteki örnek değerler yalnızca şema gösterimidir. Gerçek `samples` paketi firmware'den gelir. Kullanıcı, yalnızca kendisine `project_members` içinde atanmış grupları okuyabilir; cihaz hesabı yalnızca UID eşleştirmesi yapılan gruba yazabilir.

## 5. ESP32 + AD8232 + OLED kurulumu

Firmware: `firmware/esp32_ad8232_oled_firebase.ino`

Arduino IDE'de ESP32 Arduino core 3.x ve şu kütüphaneleri kurun:

- ArduinoJson 7.x
- Adafruit GFX Library
- Adafruit SSD1306

Varsayılan bağlantı:

| Modül pini | ESP32 |
|---|---|
| AD8232 OUT | GPIO34 (ADC1) |
| AD8232 3.3V | 3V3 |
| AD8232 GND | GND |
| AD8232 LO+ / LO- | GPIO26 / GPIO27 (opsiyonel; firmware'de kapalı) |
| OLED SDA / SCL | GPIO21 / GPIO22 |

Önce `firmware/secrets.h.example` dosyasını aynı klasörde `secrets.h` adıyla kopyalayın ve Wi-Fi, Firebase Web API Key, Realtime Database URL, cihaz hesabı e-posta/şifresi ile `SN_GROUP_ID` değerlerini doldurun. `secrets.h` `.gitignore` içindedir; gerçek cihaz anahtarlarını GitHub'a yüklemeyin. Varsayılan `SN_GROUP_ID`, uygulamanın `grup1` varsayılanıyla aynıdır. Firmware 250 Hz örnek alır ve 250 örnekten oluşan bir saniyelik paketi hem `/device_streams/{GROUP_ID}/son_veri` (son paket) hem de `/device_streams/{GROUP_ID}/packets/{seq}` (sıralı geçmiş) yollarına yazar. Sıralı geçmiş, uygulama yenilenirken aradaki paketlerin kaybolmasını azaltır; yaklaşık 180 saniyelik pencere tutulur. OLED, cihaz bağlantı ve örnekleme durumunu gösterir. Uygulama aynı `GROUP_ID` değerini kullanır.

Firmware TLS sertifika doğrulaması için ESP32'nin yerleşik Mozilla CA paketini kullanır. Bu nedenle güncel ESP32 Arduino core gerekir; sertifika doğrulamasını kapatan `setInsecure()` kullanılmaz. HTTPS el sıkışması için cihaz saati NTP ile eşitlenir.

**Elektriksel güvenlik:** EKG elektrotları kişiye bağlıyken sistemi şebeke elektriğine bağlı bir bilgisayar/şarj cihazına doğrudan bağlamayın. Batarya ile beslenen, elektriksel olarak izole edilmiş bir prototip kullanın. Donanım tıbbi cihaz değildir ve tanı/tedavi amacıyla kullanılmamalıdır.

## 6. Görsel uyaran deney akışı

Sol menüdeki **Görsel Uyaran Deneyi** sayfasında P01–P30 kodları ve dört koşul bulunur: nötr baseline, sakin doğa, odak/görev, yüksek tempo. Kayıt süresi en az 60 saniyedir; bu süre kısa kayıtların HRV olarak yanlış sunulmasını azaltmak içindir. Uygulama canlı örnekleri tamponlar, BPM/HRV kalite kontrolünü çalıştırır, katılımcının öznel duygu/valans/uyarılma bildirimini kaydeder. Özet `subject_records` alanına, ham örnekler ise kullanıcının kendi `experiment_sessions` alanına yazılır. Ham veriler sayfadan CSV olarak da indirilebilir. Donanım bağlı değilken sayfadaki **Simülasyon modu** ile sentetik EKG akışını gösterebilirsiniz; bu kayıtlar `DEMO` koduyla ve `Sentetik=true` etiketiyle saklanır, gerçek katılımcı verisi olarak değerlendirilmemelidir.

Bu sayfa **teknik deney kayıt akışıdır**; TÜBİTAK, MEB, okul yönetimi, etik kurul, veli/vasi izni veya bilgilendirilmiş gönüllü olurunun yerine geçmez. Katılımcı kimliği yerine kod kullanın ve gerçek veri toplamadan önce proje danışmanınızla gerekli izinleri tamamlayın.

## 7. Zeta, ElevenLabs ve otomatik araştırma

- Zeta metin komutları ve sohbeti ElevenLabs API anahtarı olmadan da çalışabilir; ses yanıtında tarayıcı SpeechSynthesis yedeği kullanılır.
- Doğal Türkçe TTS için API anahtarını Zeta panelindeki ses ayarına girerek yalnızca o oturumda kullanabilir veya `ELEVENLABS_API_KEY` ve `ELEVENLABS_VOICE_ID` alanlarını Streamlit Secrets'e tanımlayabilirsiniz. Oturumdaki anahtar Firebase'e veya tarayıcı depolamasına yazılmaz; çıkışta temizlenir. Ses testi Zeta panelinde bulunur.
- Tarayıcı mikrofonu için HTTPS, mikrofon izni ve desteklenen bir tarayıcı gerekir. İki alkışla uyandırma tarayıcı mikrofon akışında çalışır. Web Speech API bazı tarayıcılarda çevrimiçi tarayıcı hizmetine ihtiyaç duyabilir.
- İsteğe bağlı yerel Whisper için `pip install -r requirements-voice-local.txt` çalıştırın ve `ZETA_LOCAL_STT = "true"` ayarlayın. Bu özellik düşük RAM'li cihazlarda yavaş olabilir.
- Zeta'nın doğal dil yanıtı için `ANTHROPIC_API_KEY`; güncel web araştırması için Brave veya Tavily anahtarı önerilir. Anahtar yoksa uygulama sağlayıcı eksikliğini bildirir; model/arama yanıtını taklit etmez.

## 8. Bilimsel sınırlar

EKG/kalp hızı değişkenliği tek başına kişinin mutluluk, üzüntü, kaygı gibi öznel duygularını kesin biçimde belirleyemez. Kural tabanlı sınıflandırma fizyolojik uyarılma eğilimi için kaba bir prototip göstergesidir; eğitilmiş ve bağımsız doğrulanmış bir model değildir. Frekans/müzik önerileri deneysel öneridir, klinik etki iddiası veya tedavi değildir. `models/emotion_classifier.joblib` bulunmadığında sistem yedek sınıflandırıcıyla çalışır; gerçek model için etiketli veri, eğitim ve ayrı doğrulama gerekir.

## 9. Testler

```bash
python -m unittest discover -s tests -v
```

Streamlit Cloud, Firebase, Google OAuth, ElevenLabs ve fiziksel ESP32/AD8232 uçtan uca bağlantısı ilgili gerçek hesaplar, anahtarlar, tarayıcı izinleri ve donanımla ayrıca doğrulanmalıdır.
