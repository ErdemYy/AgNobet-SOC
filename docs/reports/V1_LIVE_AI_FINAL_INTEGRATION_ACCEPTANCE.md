# AğNöbet · Windows canlı ağ ve yapay zekâ kabulü

5 Aralık 2026 · Windows x64 yerel gösterim adayı. Canlı AI ve üretim SOC zinciri için yayın kararı **NO-GO**.

## Akış sözleşmesi

36 paketlik PCAP, arşivdeki Zeek çalışmasının girdi kopyasıyla SHA-256 üzerinden eşleşti. Arşiv conn.log dosyası ayrıca sabit hash ile doğrulandı. Karşılaştırmada Windows yakalamasının ayrıştırıcısı, akış sayacı ve 128 bayt yakalama kesiti kullanıldı. Zeek yeniden çalıştırılmadı. [Feature sözleşmesi](../ml/feature-contract.md)

| Alan | Aynı PCAP sonucu |
| --- | --- |
| İlk görülen yön, transport ve hedef port | 5/5. Yakalama ortasında ilk görülen uç, Zeek’teki originator ile farklı olabilir. |
| Dört yönlü paket ve IP bayt sayacı | Her sayaç 5/5. Belirsiz IP bayt toplamı eksik kalır. Wire bayt ayrı ölçülür. |
| Gözlem süresi | 2/5, 2 µs tolerans. IPv4 ve IPv6 UDP çiftleri eşleşti. Üç TCP çiftinde kapanıştaki ACK yaklaşık 2 ms fark yarattı. |
| Kapanışa göre süre karşılaştırması | 5/5, 2 µs tolerans. İlk SYN, iki yönde FIN ve eksiksiz gözlenen başlıklar olduğunda, çift FIN sonrası boş ACK süre sonunu ileri taşımaz. RST, eksik başlık veya zaman sırası belirsizliğinde bu ölçüm verilmez. Toplam paketler son ACK’yi içerir. |
| TCP SYN / FIN / RST | Arşiv conn history ile TCP çiftlerinde 3/3. Üç TCP çifti olağan kapanış yaptı. RST ve eksik başlık davranışı ayrı birim testinde sınandı. |
| Zeek servis ve bağlantı durumu | Eşleştirilen beş çiftte alanlar üretilmedi. Gözlenen TCP bayrakları ve port, Zeek servis tespiti veya durum makinesi için yeterli değil. |
| Akış sınırı ve UDP | 30 saniye hareketsizlik, 256 akış ve 128 bayt kesit Windows gözlem profilinin sınırlarıdır. İki UDP çiftinde süre ve sayaçlar eşleşti. Tek yön, zaman aşımı, aynı 5-tuple’ın yeniden kullanımı ve yakalama ortasında başlama için Zeek/Argus semantiği doğrulanmadı. |
| ICMP | Altıncı Zeek kaydı. Windows profilinde paket dağılımına girer, port çifti tablosuna girmez. |

Süre farkının kaynağı Zeek’in düzenli TCP kapanışındaki son boş ACK’yi süreye katmamasıyla uyumlu. Bu PCAP’teki eşleşme genel Zeek TCP akış paritesi sağlamaz. Tarihsel Argus/CSV karşılaştırmasında saldırı kayıtlarında süre uyumu %39, IP bayt uyumu yaklaşık %16. Her iki agnobet-flow-v1 modeli için canlı schema kapısı kapalı. [Zeek conn alanları](https://docs.zeek.org/en/lts/scripts/base/protocols/conn/main.zeek.html) · [Önceki kabul ve CSV paritesi](V1_FINAL_AI_THREAT_DETECTION_ACCEPTANCE.md)

Yerel arşivde akademik UNSW-NB15 CSV/Bro kaynakları bulundu. Manifestlerdeki 6 CSV ve destek dosyası ile 43 Bro dosyası doğrulandı. Yerel PCAP envanterinde bu etiketlerle eşlenebilen eğitim ölçekli paket kaydı görülmedi. Arşiv akış tablosundan Windows yakalama sınırlarıyla aynı girdi semantiği yeniden üretilemedi. Yeni binary ve multiclass eğitim yapılmadı. Ayrı doğrulanmış DDoS veri kaynağı olmadığı için DDoS modeli ve testi bloke. [UNSW-NB15 kökeni ve akademik kullanım](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

## Donmuş ikili modeller ve etiketli laboratuvar

Mevcut LightGBM ağırlıkları, kalibrasyon ve eşikleri değiştirilmeden Ocak test bölümlerinde yeniden çalıştırıldı. Eğitim, doğrulama ve kalibrasyon Şubat bölümlerinde kalır. Testteki Bro vektörlerinin 139.982’si, CSV vektörlerinin 371.123’ü bu üç bölümden en az birinde de bulunuyor. JSON ve Model Lab ayrıca daha önce görülmeyen tekil vektörlerin sonuçlarını gösterir.

| Model | Test satırı | Eşik | TP / FP / FN / TN | Macro F1 | Dengeli doğruluk | ROC-AUC | PR-AUC | Brier |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| flow-bro-2026.11.1 | 432.772 | 0,619048 | 2.534 / 1.023 / 896 / 428.319 | 0,86156 | 0,86820 | 0,99786 | 0,77381 | 0,003410 |
| flow-csv-2026.11.1 | 1.087.203 | 0,5 | 19.437 / 6.132 / 2.778 / 1.058.856 | 0,90468 | 0,93460 | 0,99844 | 0,93341 | 0,005010 |

| Model | Benign precision / recall / F1 | Attack precision / recall / F1 | DoS → attack | Reconnaissance → attack |
| --- | --- | --- | ---: | ---: |
| Bro | 0,99791 / 0,99762 / 0,99776 | 0,71240 / 0,73878 / 0,72535 | 162/170 | 606/610 |
| CSV | 0,99738 / 0,99424 / 0,99581 | 0,76018 / 0,87495 / 0,81354 | 1.111/1.167 | 1.677/1.759 |

Etiketli replay’de skorlar kullanılarak örnek seçilmedi. Her modelin test bölümündeki ilk ve son normal kayıt, ilk DoS ve ilk Reconnaissance kayıtları ayrı model çağrılarıyla puanlandı. Sekiz sonuç ikili beklenen etiketle eşleşti. Her kayıtta test ve fixture hash’i, ağırlık hash’i, tahmin zamanı, kalibrasyon, eşik, gerçek skor ve kanıt kimliği var. Bütün testteki yanlış pozitif ve yanlış negatifler üstteki matriste yer alır. Windows paketinde model ve ölçüm çıktıları bulunur. Yetkili yerel veri bölümleriyle tekrar çalıştırma komutları kılavuzda. [Hoca gösterimi](../PROFESSOR_LIVE_AI_DEMO_TR.md)

## Güvenlik ve kapsam

SOC’nin Windows profili 127.0.0.1 üzerinde çalışır. Canlı IP gözlemleri maskeli ve bellekte sınırlı, model kanıtı yerel profil dosyasında sınırlı tutulur. Çevrimdışı tahmin benign veya attack döndürür ve vakaya yükseltilmez. Canlı tahmin ve üretim tespit/kanıt zinciri feature doğrulaması olmadan açılmadı. Hard disk kotası, sahiplik, guest kimliği ve cgroup koşullarına ilişkin yeni kabul kanıtı sağlanmadığından Suricata ve Zeek başlatılmadı. [Kota koşulları](V1_QUOTA_CAPABILITY_AND_GAPS.md)

## Windows ve kaynak ölçümleri

Temiz çıkarım, özgün launcher, admin ve analyst girişi, rol ve CSRF kapıları, canlı yakalama ve akış ayrıntısı, çevrimdışı tahmin, yerel kanıtın yeniden başlatmada korunması, TR/EN, Yörünge WebGL, 375 px görünüm ve 1280 × 800 yatay yerleşim doğrulandı. Tespitler, Olaylar ve Telemetri ekranları açıldı. Ayrıntı rotalarının tarayıcı testi tarihsel fixture’larla çalıştı. [Windows kabul kaydı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/qa/windows-acceptance.json) · [1280 × 800 ekran görüntüsü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/qa/tablet-threat-lab.png)

Yeniden başlatma sonrası **Canlı Ağ İzleme → Windows adayını kapat** düğmesi ayrı bir tarayıcı koşusunda kullanıldı. Kapanıştan sonra 47631 ve 47632 portlarında dinleyici kalmadı. [Kapanış ve yeniden başlatma kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/qa-controls-final/windows-acceptance.json)

Realtek 8852BE ile 0’dan 82 pakete çıkıldı. Durdurmada 24.217 wire bayt, 71 TCP ve 11 UDP paket, 0 tespit kaydedildi. Yakalama sırasında bir ölçümde 6 aktif çift, 16 paket/s ve 1.699 bayt/s görüldü. Durdurma sonrası uygulamanın Dumpcap işlemi kapandı ve paket sayısı sabit kaldı. [Maskeli canlı ekran](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/qa/live-network.png)

Paketli model işçisi Bro sentetik örneğini soğuk çalıştırmada 1.641 ms, sıcakta 15 ms’de tamamladı. CSV örneği model değişiminde 32 ms sürdü. Yörünge WebGL çalışırken dört tahmin 47 / 15 / 31 / 15 ms sürdü. Zorlanan zaman aşımı, işçi kapanışı ve sonraki soğuk/sıcak tahminler ayrıca doğrulandı. 13 hedefli test, Next.js üretim derlemesi ve TypeScript kontrolü geçti. [İşçi kurtarma](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/worker-recovery.json) · [Birim testleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/local-tests.txt)

Test hostu Ryzen 7 7735HS ve 16 mantıksal işlemci. Yakalama öncesi 3,61 GiB, yakalama örneğinde 3,92 GiB kullanılabilir RAM ölçüldü. Dumpcap örneği 11,1 MiB çalışma kümesi ve 0,11 s birikmiş CPU zamanı gösterdi. WebGL sonrası Python API, Node ve işçi sırasıyla yaklaşık 30,6 / 157,8 / 56,0 MiB ve 0,50 / 4,69 / 1,56 s ölçüldü. C: boş alanı 163,35 GiB. Windows profili dinamik host RAM, commit, disk ve CPU kabulünü kullanır. Tek model işçisi 256 MiB Job Object ve 7 s istek sınırıyla çalışır. Guest süreçleri için ölçüm yok.

Önceki ZIP’in SHA-256 değeri 3aac9dc1cff29cbbbc69a83fbfbe56e19f63a473d3bdb73cdda5a6d39b8d3e20 olarak yeniden doğrulandı. Eski manifestteki 3.370 dosya ve iki modelin sekiz korunan artefaktı hash kontrolünden geçti. Canlı PostgreSQL/Redis, Docker/WSL ayarları ve diğer proje kaynaklarına değişiklik yapılmadı. [Korunan artefaktlar ve veri manifestleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/protected-and-source-audit.json)

Yeni ZIP 105.479.039 bayt. 3.370 payload dosyası arşivden boş bir dizine çıkarıldı ve manifestle doğrulandı. Açılmış payload 286.511.746 bayt. ZIP SHA-256 **1cce2132f2575676feaacbd7d58ab7fe06ed542fe8c1566be4852494a26e8130**. [Windows ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/Agnobet-Professional-SOC-Live-AI-Final-Windows.zip) · [Manifest](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/extracted/WINDOWS_LIVE_MANIFEST.json) · [Alan bazında parite](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/flow-parity.json) · [Model ölçümleri ve sekiz replay kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/evaluation.json)

## Son kabul

| Kontrol | Sonuç | Kabul kapsamı |
| --- | --- | --- |
| ORIGINAL_SOC_UI | PASS | Özgün Next.js SOC arayüzü ve gezinti. |
| LIVE_WIFI_CAPTURE | PASS | Gerçek Npcap/Dumpcap yakalaması ve maskeli çift yönlü akış. |
| FULL_FEATURE_PARITY | FAIL | Tam agnobet-flow-v1 sözleşmesi. |
| LIVE_AI_INFERENCE | BLOCKED | Feature doğrulama kapısı. |
| BINARY_THREAT_DETECTION | PASS | Gerçek LightGBM ile çevrimdışı etiketli test ve paketli sentetik regresyon. |
| MULTICLASS_THREAT_DETECTION | BLOCKED | Sınıf türü üreten doğrulanmış model yok. |
| DDOS_DETECTION | BLOCKED | Ayrı doğrulanmış DDoS etiketi, feature sözleşmesi ve modeli yok. |
| SOC_DETECTION_EVIDENCE_E2E | BLOCKED | Üretim tespit/kanıt zinciri. Yerel laboratuvar kanıtı ve fixture ekranları test edildi. |
| SURICATA_ZEEK | BLOCKED | Hard kota ve çalışma ortamı kapıları. |
| WINDOWS_DEMO | PASS | Aynı Windows hostunda, temiz ZIP çıkarımı. İkinci cihaz kurulumu **UNVERIFIED**. |
| ANDROID_TABLET_LAYOUT | PASS | Windows Chrome’da 1280 × 800 viewport. Fiziksel Android cihaz **NOT RUN**. |

Akademik atıflar için kullanılan beş yayın Moustafa ve Slay’ın 2015 veri seti tanıtımı ve 2016 KDD99 karşılaştırması, Moustafa ve çalışma arkadaşlarının 2017 geometrik analiz ve otomatik ilişkilendirme makaleleri ile Sarhan ve çalışma arkadaşlarının 2020 NetFlow çalışmasıdır. [Yayın listesi](https://research.unsw.edu.au/projects/unsw-nb15-dataset)
