# AğNöbet · Yapay zekâ ve tehdit doğrulama gösterimi

## Windows’ta açılış

1. **Agnobet-Professional-SOC-AI-Threat-Detection-Windows.zip** arşivini kısa bir yerel yola çıkarın. **Agnobet-Professional-SOC.cmd** dosyasını açın. Konsoldaki yerel adresi Edge veya Chrome ile açın. Windows 11 x64 üzerinde canlı yakalama için Wireshark, TShark, Dumpcap ve çalışan Npcap gerekir. Paket Node.js ve Python’u içerir. LightGBM, Microsoft Visual C++ x64 çalışma zamanı kitaplıklarını kullanır.
2. Orijinal SOC giriş ekranına kullanıcı adı **admin** ve konsoldaki ilgili parola ile girin. Parolalar her başlatmada yenilenir. **analyst** rolü ağ gözlemlerine ve model laboratuvarına erişebilir. Yakalamayı yönetici başlatır ve durdurur.

## Gerçek Wi-Fi gözlemi

1. **Canlı Ağ İzleme** bölümünde etkin Wi-Fi bağdaştırıcısını seçin. Yetkili olduğunuz trafikte onay kutusunu işaretleyip **Yakalamayı Başlat** düğmesine basın.
2. Bu bilgisayarda izinli, olağan bir sayfa açın. Paket ve bayt sayısını, hızları ve protokol dağılımını gösterin. Aktif bağlantı tablosunda bir zaman damgasını seçin. Sayfanın altındaki ayrıntıda maskelenmiş uçları, ilk gözlem yönünü, gidiş/dönüş paket ve IP bayt sayaçlarını görün.
3. **Yakalamayı Durdur** düğmesine basın. Yakalama 60 saniye veya 100.000 paket sınırında da kapanır. Diskte PCAP tutulmaz. Bu bölüm analiz edilmemiş gözlem gösterir. Modelin servis ve bağlantı semantiği doğrulanamadığı için Wi-Fi verisinden ML tahmini üretilmez.

## Gerçek tahmin ve kayıtlı eğitim kanıtı

1. **Yapay Zekâ Laboratuvarı** bölümünde **flow-bro-2026.11.1** ve **http_exchange** örneğini seçin. **Tahmin çalıştır** düğmesine basın. Gerçek LightGBM ağırlıkları, kalibre edilmiş skor, karar eşiği, ham marj, TreeSHAP, işlem süresi ve kanıt kimliği aynı ekranda görünür. Örnek, tekrarlanabilir sentetik özellik girdisidir. **attack** çıktısının tehdit türü belirsizdir.
2. Aynı örneği yeniden çalıştırın. İşçi hazırsa doğrulanmış model bellekte yeniden kullanılır. Ardından **flow-csv-2026.11.1** ve **unanswered_tcp** ile ikili modelin **benign** sonucunu gösterin. Yakın zamanda kaydedilen tahminler aynı laboratuvarda görünür.
3. **Eğitim kanıtı** bölümünde eğitim tarihi, seed, parametreler, ayrım büyüklüğü ve en iyi iterasyonu gösterin. Tarihsel eğitimde iterasyon başına loss kaydı bulunamadı. Bu aday mevcut modelleri kullanır.
4. **Model değerlendirmesi** bölümünde Ocak tarihli test matrisi, dengeli doğruluk ve PR-AUC’u gösterin. Tekil görülmemiş vektörlerin ölçümleri, yinelenen veya geliştirme bölümleriyle ortak özelliklere sahip satırların etkisini anlamaya yardım eder.

## Çevrimdışı tehdit doğrulama

**Tehdit Doğrulama Laboratuvarı → Doğrulamayı Çalıştır** düğmesi seçili model ve örneği gerçekten yeniden çalıştırır. Beklenen ve gözlenen ikili sınıfı, skoru, PASS/FAIL durumunu, fixture hash’ini ve kanıt kimliğini karşılaştırın.

Ocak tablosunda **DoS**, **Reconnaissance**, **Exploits** ve **Fuzzers** gibi veri seti etiketlerini gösterin. Yanlarındaki **benign / attack** sayıları modelin ikili sonuçlarıdır. DoS satırının bulunması DDoS doğrulaması sağlamaz. Veri setinin bu ayrımında ayrı DDoS etiketi yoktur. Akademik veri pakete dahil edilmez. Ağ üzerinde tehdit trafiği üretilmez. [UNSW-NB15 yayıncı bilgisi ve beş akademik atıf](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

- Moustafa ve Slay, UNSW-NB15 ağ saldırısı tespit veri seti, MilCIS 2015.
- Moustafa ve Slay, UNSW-NB15 ve KDD99 istatistiksel değerlendirmesi, 2016.
- Moustafa ve diğerleri, karmaşık ağlarda anormallik tespiti için geometrik alan analizi, 2017.
- Moustafa ve diğerleri, saldırı tespiti için otomatik ilişkilendirme ve elips sınırları, 2017.
- Sarhan ve diğerleri, ML tabanlı saldırı tespiti için NetFlow veri kümeleri, 2020.

## SOC ve güvenli kapanış

**Genel Bakış**, **Tespitler**, **Olaylar**, **Sensörler** ve **Yörünge** görünümlerini açın. Yörünge’de **İllüstratif küre** moduna geçebilirsiniz. Yerel profil kalıcı üretim SOC geçmişine bağlanmaz. Tarihsel kanıtlar, çevrimdışı doğrulama ve canlı IP gözlemleri kendi kaynaklarıyla gösterilir.

**Canlı Ağ İzleme → Windows adayını kapat** düğmesini veya konsolda **Ctrl+C** kullanın. Yerel uygulama ve aktif yakalama kapanır. Bağımsız ikinci Windows bilgisayarındaki kurulum ve fiziksel Android tablet doğrulaması bu teslim kapsamında ölçülmedi.
