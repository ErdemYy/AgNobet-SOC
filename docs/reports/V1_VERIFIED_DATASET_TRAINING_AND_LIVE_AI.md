# AğNöbet · PCAP eğitimi ve canlı AI kabulü

5 Aralık 2026. Yeni ortak PCAP feature yolu yerel fixture üzerinde doğrulandı. Akademik PCAP ve akış etiketi dosyaları erişilebilir olmadığından yeni model için eğitim, bağımsız değerlendirme ve Windows teslimi bloke.

## Kaynak kökeni ve veri bütçesi

Yerel envanterde 15 PCAP bulundu. Bunlar proje fixture’ları ve önceki koşuların kopyalarıdır. Yerelde CIC PCAP ve aynı koşuya ait GeneratedLabelledFlows çifti bulunmadı. UNSW-NB15 CSV ve Bro çıktıları önceki model akışında kalır. [PCAP envanteri ve hash’leri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/pcap-inventory.json) · [Önceki kabul](V1_LIVE_AI_FINAL_INTEGRATION_ACCEPTANCE.md)

| Kaynak | Yayıncı açıklaması ve koşul | Disk ve erişim kararı |
| --- | --- | --- |
| CICIDS2017 | Beş günlük ham PCAP ve ayrı GeneratedLabelledFlows arşivi. Yayıncı akademik erişim ve Sharafaldin, Lashkari ve Ghorbani’nin 2018 makalesine atıf istiyor. | Günler toplam 51,1 GB. Çarşamba 13 GB ve Cuma 8,3 GB. Kullanıcı iki günlük pilotu onayladı. Dosyalar için CIC portalında kişisel kayıt formu var. |
| CICDDoS2019 | Gün ve makineye bağlı PCAP, event log ve akış CSV’leri. Kullanım veya yeniden dağıtımda veri seti ve 2019 makalesine atıf gerekiyor. | Yayıncı sayfasında arşiv boyutu yok. Yayımlanmış dış ölçümde iki günün PCAP’leri 179 GiB. İndirme veya açma başlatılmadı. |
| CICIoT2023 | Ham PCAP, işlenmiş CSV ve yardımcı kaynaklar. Makaleye atıf veriliyor. Makalenin CC BY lisansı var. Veri dosyalarının yeniden dağıtım koşulu yayıncı sayfasında teyit edilmedi. | Makale yaklaşık 548 GB trafik bildiriyor. Senaryo bazlı PCAP ve sabit paket penceresi CSV’si, yönlü 5-tuple ground truth gereksinimini kendiliğinden sağlamıyor. İndirme başlatılmadı. |

[UNB CICIDS2017](https://www.unb.ca/cic/datasets/ids-2017.html) · [UNB CICDDoS2019](https://www.unb.ca/cic/datasets/ddos-2019.html) · [CICDDoS2019 bağımsız PCAP boyut ölçümü](https://www.mdpi.com/2076-3417/16/21/10907) · [UNB CICIoT2023](https://www.unb.ca/cic/datasets/iotdataset-2023.html) · [CICIoT2023 makalesi](https://www.mdpi.com/1424-8220/23/13/5941)

Disk ölçümü yaklaşık 175,5 GB boş alan gösterdi. Onaylanan CICIDS2017 pilotunun indirme üst sınırı 25 GB, sıkıştırılmış ve çıkarılmış kopyaların birlikte kullanacağı geçici disk üst sınırı 50 GB. Bu tavanla yaklaşık 125,5 GB boş alan kalır. İndirme öncesinde gerçek dosya boyutları ve varsa yayıncı hash’leri kontrol edilmeli. Resmî HTTPS formu açıldı ve kayıt alanları doğrulandı. İlk tarama çıktısındaki sunucu hatası metni formun gizli hata şablonuydu. Kayıt formu gönderilmedi. Yetkili bağlantılar veya yayıncıdan alınmış yerel dosyalar bekleniyor. [Resmî CICIDS2017 kayıt formu](https://cicresearch.ca/CICDataset/CIC-IDS-2017/)

## Ortak feature sözleşmesi

Yeni şema **agnobet-pcap-flow-v1**. Tam PCAP dosyası ve 128 bayt kesitli PCAP akışı aynı kayıt ayrıştırıcısını, başlık çözümleyicisini ve akış durum makinesini kullanır. Girdi Ethernet, doğrudan çözülebilen IPv4/IPv6 TCP ve UDP ile yerel adres kapsamına giren paketlerle sınırlı. Akış anahtarı transport ile iki adres/port çiftinin sırasız bileşimidir. Yön ilk görülen paketten gelir. Adresler, ham portlar, zaman damgası, veri etiketi ve kapanış nedeni model vektörüne girmez. [Başlık çözücü](../../deploy/professional-live/capture.py) · [Ortak çıkarıcı](../../deploy/professional-live/pcap_features.py)

| Özellikler | Kaynak ve birim |
| --- | --- |
| Transport, hedef port sınıfı | TCP 6, UDP 17. İlk görülen hedef port 0–1023, 1024–49151 veya 49152–65535 için 0, 1 veya 2. |
| Süre | Mikro saniyeye yuvarlanan PCAP paket zamanı. Son kapsam içi paketin zamanı eksi ilk akış paketinin zamanı. |
| İki yönün paket ve IP bayt sayaçları | Tam başlıkla sayılan paket ve IP seviyesindeki deklarasyon uzunluğu. Ethernet padding ve başlık boyu toplamın dışında. |
| Paket boyutu istatistikleri | İki yöne birlikte IP paket boyutu min, max ve aritmetik ortalama. Birim bayt. |
| Paket ve IP bayt hızları | Paket/s ve IP bayt/s. Süre sıfırsa iki hız eksik kalır. |
| TCP SYN, FIN, RST, ACK | Bayrağı taşıyan paket sayısı. UDP’de dört alan eksik kalır. |

Akış sonu, kapsam içindeki paket zamanıyla ilerleyen 30 saniyelik hareketsizlik veya gözlenen TCP kapanış bayraklarıyla belirlenir. İki yönün FIN’inden sonra son FIN’i göndermeyen yöndeki boş ACK, olası kapanışı işaretler ve sayaçlara dahil edilir. RST gözlemi ayrı son nedenidir. TCP açılışı görülmediyse, gerekli başlık eksikse veya kayıt bitiminde akış açık kalmışsa vektör üretilmez. İlk IPv4 fragment’inin portu çözülebilirse akış eksik işaretlenir. Kapsam içindeki anahtarlanamayan TCP/UDP paketi, IPv6 fragment başlığı, geriye giden zaman veya 256 akış sınırı, feature koşusunu kapatır. Başka IPv6 uzantı başlıkları ve uygulama servisi kapsam dışındadır. Inter-arrival girdileri kullanılmaz. Akışın kapanış nedeni gözlemdir ve TCP sıra doğrulaması yapılmaz.

36 paketli hash-sabit fixture, özgün dosya ve Wireshark Editcap ile 128 bayta düşürülmüş klasik PCAP akışı üzerinden karşılaştırıldı. Beş akışın zamanları, yönleri, kapanış nedenleri ve abstention durumları birebir eşleşti. Üç TCP akışının 16 alanı birebir eşleşti. İki UDP akışı kayıt sonu nedeniyle vektör üretmedi. UDP idle, tek paket, IPv6, eksik/truncated başlık, IPv4/IPv6 fragmentation, RST ve kapasite ayrı testlerde kapsandı. Çıkarıcı kabulü yerel ve canlıya eşdeğer akış kapsamındadır. Yeni modelle gerçek Wi-Fi inference yapılmadı. [Parite kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/parity.json)

## Etiket hizalama ve bölümler

Normalize edilmiş ground truth eşleştiricisi kaynak PCAP kimliğini, transport ve yönlü iki IP/port çiftini, başlangıcı ve bitişi birlikte arar. Zaman toleransı çağrıda açıkça belirlenir. Aynı çift ve zaman aralığına birden fazla etiket satırı düşerse, ters yön veya etiket çatışması varsa akış dışarıda kalır. Normalize edilmeden önce yayıncı dosyasının saat dilimi, zaman çözünürlüğü, NAT tarafı, PCAP gün/segment eşleşmesi ve akış ayrımı doğrulanmalıdır. Eşleştirici sentetik kontrollerle sınandı. Akademik hizalama uyumu, kapsama yüzdesi ve sınıf dağılımı ölçülmedi. [Etiket eşleştirici](../../deploy/professional-live/pcap_label_match.py)

Zaman sıralı train, validation, calibration ve test denetimi grup sızıntısını, yayıncı satırının yeniden kullanılmasını, float32 model girdisi tekrarlarını ve her aşamada sınıf desteğini kontrol eder. Sayım bütçesini aşarsa durur. İlk onaylanan iki günün her saldırı sınıfına bağımsız eğitim ve test örnekleri sağlaması garanti değildir. Bir sınıfa yeterli bağımsız senaryo desteği bulunmazsa o sınıf için kabul verilemez. Eğitim girdisi, kalibrasyon, validation eşiği, karışıklık matrisi ve model performansı üretilmedi. [Bölüm denetimi](../../deploy/professional-live/pcap_split_audit.py)

CICIDS2017’deki DoS etiketleri korunur. CICDDoS2019 için gerçek DDoS verisi, ayrıca eşlenebilir tek kaynaklı DoS ve benign yoğunluk kontrolleri gerekir. Tek akışın tahmini bir olayın çok kaynaklı olduğunu doğrulamadığından DDoS sınıflandırması ve canlı üretim kaydı açılmadı.

## Test kanıtı ve teslim sınırı

Sekiz mevcut model artefaktı ve önceki iki Windows ZIP’i hash kontrolünden geçti. 13 mevcut yakalama/model regresyonu ve 10 yeni çıkarıcı, etiket ve split testi geçti. Yeni testler 128 MiB Windows Job Object sınırında, 100.001 kayıtlık bir akış testi de dahil, çalıştı. Kontrol öncesi RAM, commit ve disk değerleri dinamik ölçüldü. Bu Job sınırı test koşuludur. PostgreSQL, Redis, Suricata ve Zeek başlatılmadı. [Mevcut regresyonlar](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/capture-and-model-tests.txt) · [Yeni regresyonlar](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/shared-pipeline-final-tests.txt) · [Kaynak kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/low-memory-final-test.json)

Önceki Windows ZIP’i boş dizine çıkarıldı ve 3.370 dosyanın manifest hash’i doğrulandı. Launcher, giriş, yedi gerçek çevrimdışı tahmin, yeniden başlatma ve arayüzden kapatma geçti. Kapanıştan sonra iki yerel portta dinleyici kalmadı. Bu koşuda yeniden canlı yakalama yapılmadı. [Önceki adayın yeniden kabulü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/baseline-qa/windows-acceptance.json) · [Arşiv hash’leri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/verified-pcap-pilot-20261205/zip-hashes.json)

| Kabul | Sonuç | Kapsam |
| --- | --- | --- |
| DATASET_PROVENANCE | **BLOCKED** | Yayıncı kaynakları ve erişim koşulları doğrulandı. Pilot dosyalarının kimliği yerel dosyalar gelene kadar açık. |
| PCAP_LABEL_ALIGNMENT | **BLOCKED** | Eşleştirici testleri geçti. Gerçek CIC eşleşmesi bekliyor. |
| SHARED_FEATURE_PIPELINE | **PASS** | Yerel tam PCAP ve 128 bayt canlıya eşdeğer akış paritesi. |
| TRAINING_COMPLETED | **BLOCKED** | Akademik eşlenmiş özellik girdisi yok. |
| INDEPENDENT_EVALUATION | **NOT RUN** | Yeni model yok. Bölüm denetimi sentetik kontrollerle test edildi. |
| LIVE_AI_INFERENCE | **BLOCKED** | Eğitilmiş model, alan doğrulaması ve doğrulanmış çalışma zamanı girişi bekliyor. |
| MULTICLASS_DETECTION | **BLOCKED** | Bağımsız sınıf desteği ve yeni model ölçülmedi. |
| DDOS_VALIDATION | **BLOCKED** | Onaylı CICDDoS2019 dosyası ve kaynak bağlamı doğrulanmadı. |
| SOC_EVIDENCE_INTEGRATION | **BLOCKED** | Canlı tahmin zinciri kurulmadı. Özgün SOC ve önceki yerel model kanıtı kullanılabilir. |
| WINDOWS_DEMO | **BLOCKED** | Eğitimli aday üretilmedi. Önceki adayın temiz çıkarımında launcher, ikili tahmin ve kapanış/yeniden başlatma geçti. |

[Hoca gösterimi](../PROFESSOR_TRAINED_AI_DEMO_TR.md)
