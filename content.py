"""Sitedeki bilgilendirme metinleri ve Zeta'nın sunum metinleri (tek kaynak).

Bilimsel ifadeler bilinçli olarak temkinli yazılmıştır: kanıt düzeyi belirtilir,
kesin tedavi/duygu-tanı iddiası yapılmaz. Kaynakça bağlantıları doğrudan yayıncı/akademik kayıt sayfalarına yönlendirilir.
"""
from __future__ import annotations

# ------------------------------------------------------------------ Frekanslar
# role: projedeki deneysel hipotez rolü (kanıtlanmış etki DEĞİL)
FREQUENCIES = [
    {"hz": 174, "claim": "Popüler “Solfej” literatüründe gerginlik ve fiziksel rahatlama ile ilişkilendirilir.",
     "science": "Bu frekansa özgü fizyolojik etki gösteren hakemli bir çalışma bilinmemektedir. Düşük perdeli, yavaş ve öngörülebilir sesler genel olarak sakinleştirici algılanabilir; bu etki frekansın kendisinden çok ses karakterine ve kişisel tercihe bağlıdır.",
     "role": "Yüksek uyarılma durumunda ‘düşük perdeli rahatlatıcı uyaran’ hipotezi olarak test edilir.", "tag": "Düşük perde"},
    {"hz": 396, "claim": "Popüler anlatımda korku ve suçluluk duygularının azaltılmasıyla ilişkilendirilir.",
     "science": "Özgül duygusal etkisini destekleyen kontrollü kanıt yoktur. Kaygıda kanıt, daha çok yavaş müzik, ritmik/öngörülebilir sesler ve yavaş nefes egzersizleri için bildirilmiştir.",
     "role": "Gerginlik/kaygı eğilimi gösteren kayıtlarda alternatif uyaran olarak denenir.", "tag": "Gerginlik"},
    {"hz": 432, "claim": "Popüler anlatımda “doğal akort” olarak tanıtılır.",
     "science": "432 Hz'nin 440 Hz'den daha sakinleştirici veya sağlık açısından üstün olduğunu söylemek için bu kaynakça tek başına yeterli değildir. Projede iki akort seçeneği deneysel uyaran olarak karşılaştırılır; sonuçlar katılımcı verisiyle değerlendirilmelidir.",
     "role": "Dinlenik/sakin durum için karşılaştırmalı deneysel uyaran olarak kullanılır.", "tag": "Sakinlik"},
    {"hz": 528, "claim": "Popüler anlatımda “dönüşüm / onarım” frekansı olarak anılır.",
     "science": "Bu frekansa özgü DNA onarımı veya tedavi etkisi iddiası kaynaklarla doğrulanmamaktadır. 528 Hz bu projede yalnızca deneysel ses uyaranıdır; etkisi ölçüm ve katılımcı geri bildirimiyle sınanmalıdır.",
     "role": "Deneysel ses uyaranı olarak karşılaştırılır; özel bir biyolojik etki varsayılmaz.", "tag": "Enerji"},
    {"hz": 639, "claim": "Popüler anlatımda ilişkiler ve uyumla ilişkilendirilir.",
     "science": "Sosyal bağ veya ilişki üzerine özgül etkisine dair bilimsel kanıt yoktur. Müziğin sosyal ve duygusal bağlamı, tek bir saf tonun etkisinden daha belirleyicidir.",
     "role": "Heyecanlı/enerjik ancak dengeli durumda ‘uyumlu, orta perdeli’ uyaran olarak denenir.", "tag": "Uyum"},
    {"hz": 741, "claim": "Popüler anlatımda zihinsel berraklık ve ifade ile ilişkilendirilir.",
     "science": "Bilişsel performansı artırdığına dair özgül kanıt yoktur. Yüksek perdeli sürekli tonlar bazı kişilerde rahatsız edici bulunabilir; ses seviyesi düşük tutulmalıdır.",
     "role": "Odak/görev aşamasında ‘uyarıcı, yüksek perdeli’ uyaran olarak denenir.", "tag": "Odak"},
]
FREQ_BY_HZ = {f["hz"]: f for f in FREQUENCIES}

FREQUENCY_GENERAL = (
    "Frekans önerileri bu projede kanıtlanmış bir tedavi değil, EKG ile sınanan deneysel bir hipotezdir. "
    "“Solfej frekansları” (174, 396, 432, 528, 639, 741 Hz) adıyla dolaşan eşleştirmelerin kökeni popüler literatürdür; "
    "bu frekansların belirli duyguları değiştirdiğini gösteren güçlü, tekrarlanmış ve hakemli bir kanıt bulunmamaktadır. "
    "Buna karşılık literatürde daha iyi desteklenen etkiler vardır: yavaş ve öngörülebilir müzik stres göstergelerini azaltabilir "
    "(de Witte ve ark., 2020), dakikada yaklaşık 6 nefes hızındaki yavaş solunum kalp hızı değişkenliğini artırabilir "
    "(Zaccaro ve ark., 2018; Lehrer ve Gevirtz, 2014) ve binaural vuruşlar kaygı üzerinde küçük ila orta düzeyde etki gösterebilir "
    "(Garcia-Argibay ve ark., 2019), ancak sonuçlar çalışmalar arasında tutarsızdır. "
    "Projemiz tam olarak bu soruyu inceler: belirli ses uyaranları sırasında BPM, SDNN ve RMSSD gibi göstergeler anlamlı biçimde değişiyor mu?"
)

# ------------------------------------------------------------------ Zeta sunum metinleri
ZETA_SELF = (
    "Ben Zeta, Spektral Nabız projesinin sesli asistanıyım. Siteyi yönetmeye yardımcı olurum: canlı EKG akışını başlatıp durdurabilir, "
    "test sinyalini açıp kapatabilir, sayfalar arasında gezdirebilir, ölçümü kaydedip sonraki veriye geçebilir, geçmiş raporları açabilir "
    "ve ölçüm sonuçlarını açıklayıp günlük yaşam önerileri sunabilirim. Analiz alanında duygu bildiriminizi, sevdiğiniz sanatçıyı ve müzik hedefinizi aynı Zeta akışında kullanarak tek bir Spotify listesi hazırlamanıza yardımcı olurum. Sanatçı arama, tür/dil tercihleri, hariç tutma ve kayıtlı tercih profili seçeneklerini de açıklayabilirim. Doğal Türkçe komutları anlamaya çalışırım. "
    "Önemli bir not: Ben tıbbi tanı koymam; önerilerim araştırma prototipinin deneysel çıktılarıdır."
)
ZETA_SITE = (
    "Spektral Nabız, TÜBİTAK 2204-A kapsamında geliştirilen bir araştırma prototipidir. Elektrotlardan alınan sinyal AD8232 EKG modülünden geçer; ESP32 ile örneklenip veri tabanı üzerinden siteye aktarılır. "
    "Site bu sinyalden R tepelerini bulur, kalp atış hızını ve kalp hızı değişkenliğini hesaplar; "
    "ölçüm geçerliyse fizyolojik göstergeleri değerlendirir; kullanıcı ayrıca kendi duygu durumunu serbest metinle bildirir. Analiz ekranındaki müzik alanı, seçilen sanatçı ve müzik tercihleriyle tek bir Spotify listesi oluşturur. Liste yaklaşık 30 dakikayı hedefler; süre katalogdaki uygun parçaların uzunluğuna bağlıdır. 174–741 Hz saf tonları Spotify şarkılarının içine eklenmez; ayrı deneysel uyaranlardır. "
    "Amaç, ses frekanslarının kalp atış hızı ve kalp hızı değişkenliği üzerindeki etkisini EKG ile nesnel biçimde incelemek ve buna dayalı öneriler sunmaktır."
)
ZETA_PURPOSE = (
    "Sitenin amacı, kişinin fizyolojik tepkilerini EKG üzerinden nesnel olarak ölçmek ve bu ölçümlere "
    "dayanarak fizyolojik değerlendirme ve kişiselleştirilmiş müzik deneyimi sunmaktır. Kullanıcı kendi duygu bildirimini ve sevdiği sanatçıları girer; sistem tek bir Spotify listesi hazırlar. Saf ton frekansları Spotify kataloğuna parça olarak eklenmez. Temel soru şudur: belirli ses uyaranları sırasında kalp hızı "
    "ve kalp hızı değişkenliği anlamlı biçimde değişiyor mu? Proje, tedavi iddiasında bulunmaz; hipotezleri veriyle sınar."
)
ZETA_RUN = (
    "Site Python ve Streamlit ile çalışır; kullanıcı girişi Firebase Authentication ile e-posta doğrulaması üzerinden yapılır. "
    "Ölçüm kayıtları kullanıcıya özel olarak Firebase Realtime Database'de saklanır. Sinyal işleme NumPy ile yapılır; grafikler Plotly ile çizilir. "
    "Zeta serbest sohbette Anthropic API'sini, sorularda otomatik web araştırmasını ve yerel proje dokümanlarında hafif kelime tabanlı RAG yapısını kullanır; "
    "konuşma tanımada tarayıcı SpeechRecognition, isteğe bağlı olarak yerel faster-whisper yedeği bulunur. İlgisiz sorulara EKG özeti aktarılmaz. "
    "Bu yapı tamamen çevrimdışı/yerel değildir ve dış API kullanımı açıkça belirtilmelidir."
)
ZETA_PIPELINE = (
    "Veri hattı şöyle işler: elektrotlardan alınan sinyal AD8232 EKG modülünün analog çıkışına gelir. ESP32 bu sinyali ADC1 girişinden örnekler; OLED ekranda cihaz/bağlantı durumunu gösterir. "
    "Örnekleri, örnekleme frekansı, sıra numarası ve zaman damgasıyla birlikte Firebase Realtime Database'e yazar. "
    "Site bu paketi okur, sıra numarasına bakarak yalnızca yeni paketleri tampona ekler, taban çizgisini temizler, R tepelerini bulur, "
    "RR aralıklarını çıkarır ve BPM, SDNN ile RMSSD değerlerini hesaplar. Ölçüm geçerliyse sonuç, öneri motoruna aktarılır."
)
ZETA_TEAM_NOTE = "Detaylı görev tanımları sitenin en altında da yer almaktadır."
ZETA_BOTH = ZETA_SELF + " " + ZETA_SITE
ZETA_HELP = (
    "Şunları yapabilirim: test sinyalini açıp kapatmak, canlı akışı ve yumuşatmayı yönetmek, veriyi çekmek, sayfalar arasında gezdirmek, "
    "grup adını ayarlamak, ölçümü kaydedip sonraki veriye geçmek, kayıtları sıfırlamak, EKG sonucuna göre öneri vermek, "
    "kişisel müzik akışını yönetmek, duygu bildirimi ile sanatçı tercihlerinin nasıl aynı alanda kullanıldığını anlatmak, Spotify hesabını bağlamayı ve yaklaşık 30 dakikalık tek liste oluşturmayı açıklamak; kendimi, siteyi, araştırma yöntemini ve deneysel frekansların sınırlarını açıklamak; ölçüm değerlerinizi, nefes ve günlük yaşam önerilerini söylemek. Farklı kelimelerle söyleyebilirsiniz; niyetinizi anlamaya çalışırım."
)

# ------------------------------------------------------------------ Sayfa metinleri
HARDWARE_MD = """
### Donanım katmanı
| Bileşen | Görev |
|---|---|
| **AD8232 EKG modülü** | Elektrotlardan gelen düşük seviyeli EKG sinyalini analog ön uçta şartlandırır ve analog çıkışını ESP32'ye verir. |
| **ESP32** | AD8232 çıkışını ADC1 kanalından örnekler, Wi-Fi ile veri tabanına gönderir. |
| **OLED ekran** | ESP32 üzerinden cihaz/bağlantı ve ölçüm durumunu gösterir; EKG analizinin kaynağı değildir. |

**ESP32 notu:** Wi-Fi etkinken ADC2 kanalları kullanılamaz; EKG girişi için **ADC1** pinleri (GPIO 32–39) tercih edilmelidir.
ESP32 ADC'si doğrusal olmayan bölgelere sahiptir; mutlak mV doğruluğu yerine R tepesi zamanlaması önemli olduğundan bu prototip için kabul edilebilir, ancak genlik yorumu yapılmamalıdır.

### Gerçek veri yolu
**Elektrotlar → AD8232 analog çıkışı → ESP32 ADC1 → Wi-Fi/Firebase → Streamlit ön işleme ve analiz.** OLED, cihaz üzerindeki durum bilgisini gösterir. Firmware kaynak kodu `firmware/esp32_ad8232_oled_firebase.ino` konumundadır; pin bağlantısı ve örnekleme zamanlaması fiziksel donanımla doğrulanmalıdır.

### Örnekleme frekansı ve zaman çözünürlüğü
250 Hz'de iki örnek arası 4 ms'dir. RMSSD gibi milisaniye düzeyindeki ölçümler için zaman çözünürlüğü 100 Hz'e göre iyileşir.
HRV çalışmalarında genellikle **en az 250 Hz** önerilir. Bu uygulama, R tepesi konumunu parabolik interpolasyonla örnek-altı çözünürlüğe getirerek hatayı azaltır; yine de mümkünse 250 Hz ve üzerinde örnekleme önerilir.

### Veri paketi biçimi
Uygulama Firebase'den şu alanları okur: `samples` (örnek listesi), `fs` (Hz), `seq` (sıra numarası), `timestamp`.
Aynı `seq` değeri iki kez eklenmez; `seq` yoksa paket içeriğinin özeti ile tekrar ayıklanır.

### Ön işleme zinciri
1. **Kalite kontrolü:** örnek sayısı, düz sinyal (temassızlık), ADC kırpılması (0/4095 rayları), aşırı tekrar eden uç değerler.
2. **Taban çizgisi giderme:** ~0,6 sn'lik hareketli ortalama çıkarılır (solunum ve elektrot kaymasını bastırır).
3. **Hafif yumuşatma:** ~25 ms'lik pencere ile yüksek frekanslı gürültü azaltılır.
4. **Polarite düzeltme:** elektrotlar ters bağlandıysa sinyal çevrilir.
5. **R tepesi bulma:** uyarlanabilir eşik (%40) ve 300 ms'den kısa aralıkları engelleyen kural; T dalgası/gürültü kaynaklı küçük tepeler elenir.
6. **RR aralıkları:** 300–2000 ms dışı ve medyandan >%20 sapanlar artefakt sayılır; ardışık farklar yalnızca iki komşu RR de geçerliyse hesaplanır.
7. **Raporlama:** BPM her geçerli kayıtta; SDNN/RMSSD yalnızca ≥60 sn, ≥20 geçerli RR ve artefakt oranı ≤%30 ise raporlanır.

> **Güvenlik:** Uygulama eski `/gruplar/{group_id}` yolunu yalnızca admin oturumlarında dener. Firebase Realtime Database kuralları bu yolu ayrıca yalnızca üç geliştiricinin UID’sine açmalıdır; ESP32 yazma iznini herkese açık bırakmayın.
"""

SCIENCE_MD = """
### 1. Araştırma sorusu ve hipotez
**Araştırma sorusu:** Farklı sesleri dinlemek, kalp atış hızında veya atımlar arasındaki zaman farklarında değişim oluşturuyor mu?
**Beklentimiz (H1):** Yavaş ve düşük sesli uyaranlarda kalp hızı düşebilir ve atımlar arasındaki değişkenlik artabilir. **H0:** Ses koşulları arasında anlamlı bir fark oluşmaz.
Bu proje bir **hipotez sınama prototipidir**; hiçbir frekansın tedavi edici olduğunu iddia etmez.

### 2. Yöntem (önerilen protokol)
- Sakin ortam, oturur pozisyon, ölçüm öncesi en az 5 dk dinlenme; kafein/egzersiz sonrası ölçüm alınmaz.
- Ölçüm öncesinde **Dinlenme (baseline)** koşulu standartlaştırılmalı; ölçümler aynı ortam, pozisyon ve kayıt süresiyle tekrarlanmalıdır.
- Her aşama için en az **60 sn** (tercihen daha uzun) kayıt; hareket ve konuşma minimumda tutulur. Koşul sonunda katılımcı öznel duygu, valans ve uyarılma bildirimini verir.
- Ses seviyesi düşük ve sabit tutulur; işitme güvenliği için yüksek ses uygulanmaz.

### 3. Ölçümler
- **EKG ve R tepesi:** Kalbin elektriksel aktivitesi; R tepesi QRS kompleksinin en belirgin tepesidir.
- **RR aralığı ve BPM:** Ardışık R tepeleri arası süre; BPM = 60000 / RR(ms).
- **SDNN:** Normal atımlar arası aralıkların standart sapması; toplam değişkenliği yansıtır. Standart değerlendirme 5 dk veya 24 saatlik kayıtlarla yapılır (Task Force, 1996); daha kısa kayıtlarda doğrudan karşılaştırılamaz.
- **RMSSD:** Ardışık RR farklarının karekök ortalaması; ağırlıklı olarak parasempatik (vagal) modülasyonu yansıtır ve ~60 sn'lik ultra-kısa kayıtlarda göreli olarak kararlıdır (Shaffer & Ginsberg, 2017; Muñoz ve ark., 2015).
- **Referans aralıklar (sağlıklı yetişkin, kısa kayıt):** yaklaşık RMSSD 42 ms (19–75) ve SDNN 50 ms (32–93) (Nunan ve ark., 2010). Yaş, cinsiyet, kondisyon ve ölçüm koşulları değeri belirgin etkiler; bu değerler bireysel tanı eşiği değildir.

### 4. “Duygu durumu” çıkarımı ve sınırı
Düşük dinlenme HRV'si ile stres/kaygı ve zayıf duygu düzenlemesi arasında ilişki bildirilmiştir (Thayer & Lane, 2000). Ancak otonom sinir sistemi örüntüleri **duyguya özgü değildir**; öfke, kaygı, heyecan veya fiziksel eforun EKG izleri çakışabilir (Kreibig, 2010).
Bu nedenle uygulamadaki “durum etiketleri” (ör. *yüksek uyarılma*, *sakin*) **fizyolojik uyarılma düzeyine** dayalı kaba eğilim tahminleridir; kişinin öznel duygusunun ölçüsü değildir. Bilimsel kullanımda öznel ölçeklerle (ör. anket) birlikte değerlendirilmelidir.

### 5. Sınırlılıklar
- Otomatik R tepesi bulma yöntemi klinik olarak doğrulanmamıştır; referans EKG ile karşılaştırma gerekir.
- Hareket artefaktı, elektrot teması, düşük örnekleme frekansı ve kısa kayıt süresi sonuçları etkiler.
- Küçük örneklem ve kontrol grubu eksikliği genellenebilirliği sınırlar; uyaran sırası dengelenmeli, mümkünse sahte (placebo) uyaran koşulu eklenmelidir.
- Bu uygulama tıbbi tanı, teşhis veya tedavi amacı taşımaz.

### 6. Etik ve veri koruma
Katılımcılardan **bilgilendirilmiş onam** alınmalı, reşit olmayanlar için veli onayı alınmalıdır. 6698 sayılı KVKK kapsamında sağlık verisi **özel nitelikli kişisel veridir**:
bu nedenle gerçek ad yerine **kod veya takma ad** (ör. “Grup 1”, “K-07”) kullanılması, yalnızca gerekli veri toplanması ve verilerin erişim kontrollü saklanması önerilir.


"""



SCIENCE_MD += """
### 7. Güncel kişiselleştirilmiş müzik akışı
Analiz ekranında Zeta, katılımcının kendi kelimeleriyle yazdığı duygu bildirimini alır. Bu bildirim öznel veridir; EKG'den otomatik duygu tanısı çıkarıldığı anlamına gelmez. Kullanıcı Spotify kataloğunda sevdiği sanatçıları seçebilir; isteğe bağlı tür, dil ve hariç tutma tercihleri ayrıntılı ayarlarda bulunur. Sistem, sanatçı tercihleriyle seçilen dinleme hedefine uygun parçaları tek bir çalma listesinde dengeli biçimde birleştirir ve yaklaşık 30 dakikalık toplam süreyi hedefler. Süre, Spotify kataloğunda bulunan oynatılabilir parçaların gerçek sürelerine bağlıdır.

Spotify kataloğundaki ticari parçaların içine 174, 396, 432, 528, 639 veya 741 Hz saf tonları gömülmez. Bu frekanslar Spotify parçası ya da Spotify çalma listesi öğesi değildir; projede ayrı deneysel ses uyaranları olarak değerlendirilir. Bir frekans etiketi, tek başına bilimsel etkinlik veya tedavi kanıtı sayılmaz.

### 8. Kişisel hesap bağlantısı ve veri sınırı
Spotify bağlantısı OAuth yetkilendirmesiyle kurulur. Uygulama, liste oluşturma için kullanıcının açık izniyle gerekli çalma listesi kapsamlarını ister. Kullanıcının Spotify şifresi Spektral Nabız tarafından alınmaz. Spotify Developer erişim katmanları uygulama sahibi ve test kullanıcıları bakımından ek kısıtlar getirebilir; her kullanıcının erişebileceği genel kullanıma açık bir hizmet olduğu varsayılmamalıdır. Bu sürümde Spotify erişim/yenileme tokenı Streamlit oturumunda tutulur; oturum tamamen yenilendiğinde veya yeni cihazdan girildiğinde yeniden yetkilendirme gerekebilir. Kalıcı kullanıcı token kasası ve çoklu cihaz eşitlemesi bu sürümde bulunmaz. Kullanıcı parolası uygulamaya alınmaz.
"""

# Kaynakça: yalnızca kullanıcının sağladığı sekiz kaynak. Künye bilgisi URL'den doğrulanamıyorsa uydurulmaz.
REFERENCES_MD = """### 7. Kaynakça
1. PubMed Central. (Yayın kaydı: PMC11427882). Akademik makale. <https://pmc.ncbi.nlm.nih.gov/articles/PMC11427882/>
2. Balaji, S., Plonka, N., Atkinson, M., Muthu, M., Ragulskis, M., Vainoras, A. ve McCraty, R. (2025). *Heart rate variability biofeedback in a global study of the most common coherence frequencies and the impact of emotional states.* Scientific Reports, 15. <https://www.nature.com/articles/s41598-025-87729-7>
3. PubMed Central. (Yayın kaydı: PMC8950456). Akademik makale. <https://pmc.ncbi.nlm.nih.gov/articles/PMC8950456/>
4. Turkish Journal of Intensive Care. Makale kaydı (ID: 567). <https://turkishjic.org/article/view/567>
5. International Journal of Human Sciences. Makale PDF kaydı (makale no: 6108). <https://www.j-humansciences.com/index.php/IJHS/article/download/6108/3441/24623>
6. PubMed Central. (Yayın kaydı: PMC8727633). Akademik makale. <https://pmc.ncbi.nlm.nih.gov/articles/PMC8727633/>
7. Harvard Health Publishing. (30 Mart 2021). *Tuning in: How music may affect your heart.* <https://www.harvardhealth.org/heart-health/tuning-in-how-music-may-affect-your-heart>
8. DergiPark. Akademik makale PDF kaydı (dosya no: 620804). <https://dergipark.org.tr/tr/download/article-file/620804>

**Not:** PMC, dergi ve DergiPark bağlantıları makalenin yayıncı/akademik kayıtlarına yönelir. Başlık, yazar veya sayfa bilgisi doğrudan doğrulanamadığı kayıtlarda tahmini künye yazılmamıştır. Kaynakların dili yayınlandıkları özgün dildir; Türkçe olmayan yayınlar Türkçe olarak yayımlanmış gibi gösterilmez.
"""
SCIENCE_MD += "\n\n" + REFERENCES_MD


SCIENCE_MD += """


### 9. Güncel kullanıcı deneyimi ve doğrulama kapsamı
Analiz ekranında Zeta, kullanıcının kendi kelimeleriyle yazdığı duygu bildirimini ve EKG'den elde edilen fizyolojik ölçüm özetini aynı akışta sunar. Duygu bildirimi öznel veridir; EKG sinyalinden kişinin duygusu doğrudan belirlenmez. Kullanıcı, sevdiği Spotify sanatçılarını seçerek tek bir kişisel çalma listesi oluşturabilir. Duygu metni, müzik arama sorgularının ruh hâline uygun yönünü belirlemeye yardımcı olur; sanatçı tercihleriyle bulunan parçalar aynı listede dengeli biçimde birleştirilir. Sistem yaklaşık 30 dakikalık listeyi hedefler; süre, katalogda bulunan uygun parçaların gerçek uzunluğuna bağlıdır.

Kullanıcı arayüzünde duygu bildirimi, Zeta değerlendirmesi ve müzik kişiselleştirmesi tek bir ana kartta tutulur. Ayrıntılı tür, dil, hariç tutma ve profil içe/dışa aktarma ayarları isteğe bağlı alanda yer alır. Frekans uyaranları müzik listesine veya Spotify parçalarının içine eklenmez; bilimsel notlarda deneysel uyaran olarak ayrı açıklanır.

Mevcut prototipin bağlantı ve veri akışı, tek bir gönüllü/arkadaş üzerinde yapılan ön denemeyle kontrol edilmiştir. Bu ön deneme geniş katılımlı bir deney, klinik doğrulama veya genellenebilir sonuç çalışması değildir. Daha kapsamlı değerlendirmeler için farklı katılımcılar, tekrarlı ölçümler, standartlaştırılmış koşullar ve etik/onam süreçleri gerekir.

Spotify OAuth erişim bilgileri bu sürümde uygulama oturumunda tutulur. Oturum tamamen sona erdiğinde veya farklı cihazdan giriş yapıldığında yeniden Spotify yetkilendirmesi gerekebilir. Kalıcı çoklu cihaz hesap eşitlemesi bu sürümün doğrulanmış bir özelliği değildir. Spotify parolası uygulama tarafından alınmaz.
"""

FREQ_INTRO_MD = (
    "Aşağıdaki frekanslar, popüler literatürde “Solfej frekansları” olarak geçen değerlerdir. Bu proje onları **tedavi aracı olarak değil, "
    "EKG ile sınanacak deneysel uyaranlar olarak** kullanır. Her frekans için üç şey ayrı tutulur: popüler iddia, bilimsel durum ve projedeki rol."
)
EVIDENCE_BOX_MD = """
**Kanıt düzeyi daha yüksek olan etkenler:**
- **Yavaş nefes** (~6 nefes/dk, ≈0,1 Hz): HRV'yi artırabilir (Lehrer & Gevirtz, 2014; Zaccaro ve ark., 2018).
- **Yavaş, öngörülebilir müzik:** stres göstergelerinde azalma bildirilir (de Witte ve ark., 2020).
- **Binaural vuruşlar:** kaygıda küçük–orta etki, sonuçlar tutarsız (Garcia-Argibay ve ark., 2019); stereo kulaklık gerekir.

**İşitme güvenliği:** Saf tonları düşük ses seviyesinde dinleyin; rahatsızlık, kulak çınlaması veya baş dönmesi olursa durdurun.
"""
