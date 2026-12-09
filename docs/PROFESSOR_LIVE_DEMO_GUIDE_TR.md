# AğNöbet · Windows hoca gösterimi

## Başlatma

1. **Agnobet-Professional-SOC-Live-Monitoring-Windows.zip** dosyasının tamamını yerel bir klasöre çıkarın. Windows 11 x64, Edge veya Chrome ve canlı yakalama için **C:/Program Files/Wireshark** altında Wireshark ile çalışan Npcap gerekir. Pakette Node.js ve Python bulunur. LightGBM, Microsoft Visual C++ x64 çalışma zamanı kitaplıklarına ihtiyaç duyar.
2. **Agnobet-Professional-SOC.cmd** dosyasını açın. Konsol açık kalır. Tarayıcı açılmazsa konsoldaki yerel adresi kullanın.
3. Orijinal giriş formuna kullanıcı adı olarak **admin** ve konsoldaki ilgili parola ile girin. Parolalar her başlatmada yenilenir. **analyst** rolü gözlem ve model laboratuvarına erişebilir. Yakalama yöneticinin başlatma ve durdurma yetkisindedir.

## Canlı Wi-Fi

1. **Canlı Ağ İzleme** bölümünü açın. TShark ve Npcap durumu ile bu bilgisayarın kablosuz bağdaştırıcısı görünür. Bağdaştırıcıyı seçin ve yetkiniz varsa onay kutusunu işaretleyin.
2. **Yakalamayı Başlat** düğmesine basın. Bu bilgisayardaki bir tarayıcı sekmesinde yetkili olduğunuz bir sayfayı açın veya yenileyin. Paket sayısı ile son beş saniyenin paket ve bayt hızlarını inceleyin.
3. Son paketlerin veya aktif bağlantıların zaman damgasını seçin. Ayrıntıda maskelenmiş kaynak ve hedef IP kimlikleri, portlar, taşıma protokolü ve çerçeve boyutu bulunur. Trafik yoksa sayaç sıfırda kalır.
4. **Yakalamayı Durdur** düğmesine basın. Durum ve sayaç durduğunda son ölçüm kısa süre görünür. Yakalama 60 saniye veya 100.000 paket sınırına ulaşırsa kendiliğinden durur. Dosyaya PCAP yazılmaz. Çıkış ve uygulamanın kapanışı aktif yakalamayı da sonlandırır.

Gözlemler analiz edilmemiş IP paketleridir. Bu Windows profilinde Suricata ve Zeek kapalıdır. Modelin beklediği çift yönlü akış sayaçları ve servis semantiği mevcut olmadığından Wi-Fi paketleri modele gönderilmez.

## Model tahmini, eğitim ve değerlendirme

1. **Yapay Zekâ Laboratuvarı** bölümünde **flow-bro-2026.11.1** modelini seçin. Model metninin, kalibrasyonun, manifestin ve değerlendirme raporunun SHA-256 değerlerini açabilirsiniz.
2. Veri kaynağında **http_exchange** veya **unanswered_tcp** örneğini seçin. Bunlar paket içermeyen, tekrarlanabilir sentetik özellik girdileridir. Girdi önizlemesindeki **agnobet-flow-v1** alanlarını inceleyin ve **Tahmin çalıştır** düğmesine basın. Windows işlemi paketteki gerçek model ağırlıklarından tahmin üretir.
3. Kalibre edilmiş saldırı olasılığını, ham marjı, karar eşiğini, model hash’ini, süreyi ve TreeSHAP katkılarını okuyun. **attack**, eğitimdeki sınıf adıdır ve bir araştırma tahminini ifade eder. Sonuç, zaman damgası ve kaynak etiketiyle yerel profilde **model-evidence.json** dosyasına kaydedilir. En güncel 32 tahmin tutulur.
4. **Eğitim kanıtı** bölümünde eğitim zamanı, en iyi iterasyon, eğitim süresi, ayarlar ve veri ayrımlarını gösterin. Orijinal eğitimin iterasyon başına loss geçmişi ve yazılım sürüm kaydı bulunamadı. Bu sürüm önceden eğitilmiş modelleri kullanır.
5. **Model değerlendirmesi** bölümünde Ocak test verisinde yeniden hesaplanan sonuçları, karışıklık matrisini ve sınıf başına ölçümleri gösterin. Şubat geliştirme bölümlerindeki özellik vektörleriyle çakışmalar ayrı ölçülür. İkinci tablo, hiçbir geliştirme bölümünde görülmeyen ve test içinde yalnız bir kez görülen vektörler için hesaplanır. UNSW-NB15, AğNöbet’in çalıştığı Wi-Fi ağının dağılımını temsil etmez.

## SOC ve kapanış

**Genel Bakış**, **Tespitler**, **Vakalar**, **Sensörler** ve **Yörünge** ekranları orijinal arayüzü kullanır. Yerel aday bir üretim geçmişi, kural motoru veya veritabanı çalıştırmadığı için bu görünümler boş durumu gösterir. Önceki Professor Demo ZIP’i, sentetik tespit, vaka ve kanıt zincirinin gösterimi için ayrı açılabilir. Sağ üstten Türkçe ve İngilizce arasında geçebilirsiniz.

**Canlı Ağ İzleme → Windows adayını kapat** ile yerel sunucuyu ve varsa yakalamayı sonlandırın. Konsolda **Ctrl+C** de aynı amaçla kullanılabilir. Yalnız tahmin kanıtı yerel profil altında tutulur. TShark veya Npcap hazır değilse yakalama açılmaz. Uygulama Windows sürücüsü kurmaz.

## Veri kaynağı

UNSW-NB15, UNSW Canberra Cyber tarafından akademik araştırma için yayımlandı. Ham veri ve hazırlanmış test verileri pakete dahil edilmedi. [UNSW-NB15 veri seti, beş akademik atıf ve kullanım koşulları](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

- Moustafa ve Slay, UNSW-NB15 ağ saldırısı tespit veri seti, MilCIS 2015.
- Moustafa ve Slay, UNSW-NB15 ve KDD99 istatistiksel değerlendirmesi, 2016.
- Moustafa ve diğerleri, karmaşık ağlarda anormallik tespiti için geometrik alan analizi, 2017.
- Moustafa ve diğerleri, saldırı tespiti için otomatik ilişkilendirme ve elips sınırları, 2017.
- Sarhan ve diğerleri, ML tabanlı saldırı tespiti için NetFlow veri kümeleri, 2020.
