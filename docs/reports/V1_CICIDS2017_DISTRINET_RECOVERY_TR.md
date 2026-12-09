# AğNöbet CICIDS2017 veri kurtarma ve model doğrulaması

7 Aralık 2026. DistriNet etiketleriyle 663 Bot akışı ve 8.192 akışlık çevrimdışı araştırma replay’inde 22.728 DDoS akışı kesin eşleşti. Yeni LightGBM adayları Bot validation bölümünde kabul eşiğini geçemedi. PortScan araştırma modeli korundu. [Önceki genelleme raporu](V1_CICIDS2017_GENERALIZATION_TR.md)

## Arşiv ve bütünlük · PASS

DistriNet sayfasının yönlendirdiği `dataset.zip` HTTPS üzerinden proje deposu dışında kaydedildi. Sunucunun adı, ZIP içerik türü, 333.841.436 baytlık boyutu, ETag’i ve 24 Kasım 2021 değişiklik tarihi yetkilendirilen arşivle eşleşti. Başlangıçta C: üzerinde 117.712.523.264 bayt ve yaklaşık 5 GiB fiziksel RAM boştu. [DistriNet yayın ve atıf koşulları](https://intrusion-detection.distrinet-research.be/WTMC2021/tools_datasets.html)

Yayıncı sayfası Engelen, Rimmer ve Joosen’in 2021 tarihli *Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study* çalışmasına atıf istiyor. Sayfada ayrıca bir veri lisansı veya doğrulanabilir yayıncı özeti yayımlanmamış. Arşiv yerel analiz için kullanıldı ve yeniden dağıtılmadı. İndirme sonrası yerel SHA-256 `4d535da19795d85376ae1397d161329e3b06fc47d9a5a68cd9be2cd7ecee0f2a`. Boyut, ZIP imzası ve yerel özet doğrulandıktan sonra beş üyenin tümü CRC kontrolünden geçti. Üye yolları, yinelenen adlar, şifreleme, bağlantı türleri ve açılmış veri bütçesi denetlendi. Yalnızca iki üyenin CSV satırları akış halinde işlendi. Diskte açılmış arşiv veya ara PCAP kopyası üretilmedi. [Arşiv envanteri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/archive-inventory.json)

## Akış ve etiket doğrulaması

Yeni CSV şemasında `Flow ID`, açık kaynak ve hedef IP/port, protokol, AM/PM ile saniye çözünürlüklü zaman, mikro saniye cinsinden süre, iki yönün paket sayısı ve etiket var. Çarşamba ve Cuma verileri UTC+02:00 saatine göre yorumlandı. Yayıncı kimliği iki yön sırasından birine uymalı. Akış yönü CSV’nin açık kaynak/hedef alanlarından geliyor. Aynı yakalama günü, yönlü 5-tuple, bir saniyelik başlangıç aralığı, tam süre ve iki yönün paket sayısı birlikte kontrol edildi. Çelişen veya aynı ölçülere uyan birden fazla etiket satırı dışarıda kaldı. `Attempted` etiketleri ayrı sayıldı ve etkili saldırı eğitimine alınmadı.

Eski CICFlowMeter ilk FIN’de akışı bölebiliyor ve RST’yi kapanış olarak kullanmıyordu. DistriNet karşılıklı FIN ve RST bitişini işliyor. AğNöbet karşılıklı FIN sonrası son ACK’i de arar, RST’de biter ve akışın başındaki SYN’i görmediyse vektör üretmez. Bu yüzden sayımlar hâlâ birebir uyuşmayabilir. Yayıncıdaki 120 saniyelik toplam akış süresi sınırı, AğNöbet’in 30 saniyelik boşta kalma ve 60 saniyelik oturum sınırlarından farklıdır. Eksik fragment ve taşıma başlığına sahip oturumlar canlı sözleşmesindeki kurallarla elendi. [Akış kapanışlarının analizi](https://intrusion-detection.distrinet-research.be/WTMC2021/extended_doc.html)

## Sınıf kapsamı · PASS

Tablo 256 akışlık yapılandırmayla yapılan zaman sıralı tam replay’i gösteriyor. Aday sütunu kaynak 5-tuple’ı başlangıç saniyesinde en az bir kez görülen yayıncı satırıdır. Kesin eşleşme dışındaki bütün satırlar eşleşmeyen sayısına girer. Belirsizlik, kapasite ve süre/sınır sayaçları tanı göstergeleridir ve toplanmaz. Süre/sınır iki sayı gösterir. İlk sayı süre veya paket sayısı farkı, ikincisi oturum sınırında açık akış.

| Gün ve sınıf | Kaynak | Aday | Kesin | Belirsiz | Eşleşmeyen | Kapasite | Süre/sınır |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Çarşamba benign | 319.216 | 318.805 | 36.629 | 0 | 282.587 | 196.271 | 15.060 / 85.128 |
| DoS slowloris | 4.001 | 4.001 | 138 | 0 | 3.863 | 3.054 | 0 / 542 |
| DoS slowloris · Attempted | 1.731 | 1.731 | 55 | 0 | 1.676 | 1.302 | 0 / 150 |
| DoS Slowhttptest | 1.742 | 1.742 | 0 | 0 | 1.742 | 1.662 | 0 / 64 |
| DoS Slowhttptest · Attempted | 3.369 | 3.369 | 0 | 0 | 3.369 | 3.088 | 0 / 2 |
| DoS GoldenEye | 7.567 | 7.567 | 0 | 0 | 7.567 | 7.567 | 0 / 0 |
| DoS GoldenEye · Attempted | 80 | 80 | 0 | 0 | 80 | 80 | 0 / 0 |
| DoS Hulk | 158.469 | 158.469 | 0 | 0 | 158.469 | 158.469 | 6.185 / 0 |
| DoS Hulk · Attempted | 593 | 593 | 0 | 0 | 593 | 443 | 0 / 72 |
| Heartbleed | 11 | 11 | 0 | 0 | 11 | 0 | 0 / 10 |
| Cuma benign | 291.433 | 290.924 | 31.667 | 2 | 259.766 | 189.705 | 11.402 / 74.191 |
| Bot | 738 | 738 | 663 | 0 | 75 | 62 | 0 / 13 |
| Bot · Attempted | 1.470 | 1.470 | 1.433 | 4 | 37 | 33 | 0 / 0 |
| PortScan | 159.151 | 159.148 | 112.507 | 0 | 46.644 | 0 | 1 / 10 |
| DDoS | 95.123 | 95.123 | 0 | 0 | 95.123 | 95.123 | 0 / 0 |

Önceki sıralı UNB replay’inde Bot **0/1.966**, DoS slowloris **52/5.796**, PortScan **112.055/158.930** idi. DistriNet ile Bot **%89,84**, DoS slowloris **%3,45**, PortScan **%70,69** kesin eşleşmeye çıktı. Bot’ta UNB’deki 1.193 süre veya paket sayısı uyuşmazlığı DistriNet’in etkili Bot satırlarında görülmedi. 684 etkili Bot satırı, FIN ve son ACK kapanışına sahip adayla örtüştü. Kapasite ve oturum sonu nedeniyle kalan kapsam kaybı sürüyor. PortScan’de 46.631 satır taşıma anahtarı yokluğu veya fragment nedeniyle kapanan penceredeydi. [Çarşamba eşleşme kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/distrinet-aligned/day-5.json) · [Cuma eşleşme kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/distrinet-aligned/day-7.json)

İki kaynak arasında aynı yönlü 5-tuple, PCAP başlangıç/bitiş zamanı ve 16 özelliği birebir aynı olan akışlar karşılaştırıldı. 112.055 PortScan ve iki gün toplam 30.375 benign akışta etiketler aynı kaldı. Önceki 52 DoS slowloris akışının tamamı DistriNet’te `DoS slowloris - Attempted` oldu. Bunlar ve diğer Attempted akışları etkili saldırı eğitiminden çıkarıldı. Canlı kapasitesine uygun, bölümleme öncesi kullanılabilir veri Çarşamba **36.629 benign + 138 DoS slowloris**, Cuma **31.667 benign + 663 Bot + 112.507 PortScan**. Diğer sınıfların bu profilde kullanılabilir örnek sayısı sıfır. Araştırma holdout’unda ayrıca **6.107 benign + 22.728 DDoS** vardı. [Orijinal ve yeni etiket karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/comparison-and-evaluation.json)

## DDoS neden analizi · PASS, canlı kapsam BLOCKED

Cuma günü yayıncı saatiyle 15.56–16.02 arasındaki **429.419 paket** üzerinde ayarlar tek tek değiştirildi. Sayılar etiket satırlarıyla ilişkilidir. Bir satır birden fazla kapanış veya uyuşmazlık göstergesine girebilir.

| Etiket kaynağı | Paket sırası | Aktif akış sınırı | Boşta kalma | Kesin DDoS |
| --- | --- | ---: | ---: | ---: |
| UNB | Kayıt sırası | 256 | 30 s | 0 |
| UNB | Zaman sırası | 256 | 30 s | 0 |
| UNB | Zaman sırası | 8.192 | 30 s | 0 |
| UNB | Zaman sırası | 8.192 | 15 s | 0 |
| DistriNet | Zaman sırası | 8.192 | 30 s | **22.728 / 25.602** |

Kayıt sırasında 37.375 UNB DDoS satırı zaman gerileyen penceredeydi. Sıralama gerilemeyi giderdi ve aynı satırlar kapasite nedeniyle elendi. 8.192 sınırında kapasite kaybı kalkınca 33.256 UNB satırında süre veya paket sayısı uyuşmazlığı görüldü. 15 saniyelik zaman aşımı bu sayıyı 33.376’ya çıkardı ve eşleşme kazandırmadı. Aynı 8.192/30 ayarında DistriNet etiketleriyle süre veya sayı uyuşmazlığı 49 satıra indi. 25.307 DistriNet DDoS satırı RST ile kapanmış adayla örtüştü. Kaynak yayınların satır tanımları farklı olduğu için uyuşmazlık sayılarının paydaları da farklıdır. Bu sonuç zaman sırası, kapasite ve RST sınırlarının ayrı etkilerini gösteriyor. 8.192 ayarı ayrı araştırma sürecinde çalıştı. Canlı 256 sınırı korundu. [Araştırma kapasitesiyle DistriNet eşleşmeleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/ddos-distrinet-capacity.json) · [UNB kapasite deneyi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/ddos-capacity_only.json)

## Hedef penceresi deneyi · PASS, dedektör NOT RUN

Beş saniyelik hedef pencereleri içinde gelen TCP/UDP paket sayısı, paket/s, tekil 5-tuple ve görülebilen farklı kaynak IP’ler ölçüldü. Bu katman aktif bağlantı tablosundan bağımsızdır. Eksik taşıma başlıkları işaretlenir. Yeniden canlandırılan pencere gözlemleri sınıf tahmini veya SOC tespiti üretmez.

| Kayıt bağlamı | Dolu pencere | Paket/s aralığı | Görünen kaynak sayısı | En yüksek tekil 5-tuple |
| --- | ---: | ---: | ---: | ---: |
| Cuma karşılaştırma aralığı | 22 | 0,4–18,4 | 1–2 | 17 |
| Çarşamba DoS bağlamı | 72 | 10,0–69,4 | 1–4 | 169 |
| Cuma DDoS bağlamı | 69 | 0,8–881,4 | 1–4 | 1.227 |

Görünen kaynak sayısı DoS ve DDoS aralıklarında örtüştü. Paket yoğunluğu ve akış çeşitliliği bu örnekte farklıydı. Gözlem noktasında NAT arkasındaki istemci sayısı çıkarılamadığı için bu sayılar saldırının dağıtık olduğunu tek başına kanıtlamıyor. Bağımsız etiketli pencerelerle doğrulanmadan bir eşik seçilmedi. [Çevrimdışı pencere ölçümleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/target-window-observations.json) · [UNB ağ topolojisi ve NAT](https://www.unb.ca/cic/datasets/ids-2017.html)

Araştırma replay’inde kesin eşleşen DDoS akışları 66 pencereye bağlandı. Bu pencereler 25,6–881,4 paket/s aralığındaydı ve en çok dört görünür kaynak içerdi. Pencere bağlantısı doğrulanmış akışlardan geldi. Karşılaştırma zaman aralıklarından saldırı etiketi üretilmedi. [Akıştan pencereye bağlantı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/ddos-distrinet-linked-windows.json)

## Eğitim ve bağımsız değerlendirme

Çarşamba ve Cuma’nın etkin saldırı sınıfları örtüşmüyor. Günler arası deney açık-domain aktarım ölçüyor. Çarşamba’yı baştan sona geliştirme için ayıran plan, validation ve calibration’da saldırı örneği olmadığı için **BLOCKED**. İkinci planda Çarşamba eğitimi, Cuma Bot validation, erken Cuma PortScan calibration ve sonraki Cuma DDoS araştırma testi ayrıldı. Zaman sınırlarına iki yanda 60 saniye boşluk uygulandı. Tekrarlanan yayıncı satırı, yönlerden bağımsız 5-tuple ve eşdeğer float32 vektörler dışlandı. Daha önce karşılaştırılan Cuma vektörleri yeniden test edilmedi.

| Bölüm | Benign | Saldırı |
| --- | ---: | --- |
| Eğitim | 34.907 | 138 DoS slowloris |
| Validation | 11.109 | 663 Bot |
| Calibration | 8.876 | 1.644 PortScan |
| Ayrılmış DDoS araştırma testi | 3.556 | 22.390 DDoS |

Üç yeni LightGBM adayı eğitildi. Ağırlıksız, karekök dengeli ve tam dengeli modellerin tümü 0,50 referans eşiğinde 663 Bot akışının **tamamını kaçırdı**. Validation matrisi her model için `[[11109, 0], [663, 0]]`, saldırı precision/recall/F1 **0**, macro F1 **0,4855**, FPR **%0** idi. 0,01–0,99 taramasında %1 FPR tavanını karşılayan ve pozitif duyarlılık sağlayan eşik bulunmadı. Yeni adaylar **FAIL**. Kalibrasyon ve ayrılmış DDoS testi yeni adaylar için **NOT RUN**. Aday seçilmedi ve yeni model dosyası yayımlanmadı.

Önceki ikili LightGBM’in sabit 0,50 eşiği ve doğrulanmış modeli yeni, çakışmasız alt kümelerde ayrıca ölçüldü. Bu ölçümler model veya eşik seçiminde kullanılmadı. Tablo satırlarında matris sırası `[benign, saldırı]`. Satırlar gerçek ve sütunlar tahmin.

| Sabit ikili modelin testi | Saldırı desteği | Precision | Recall | F1 | Macro F1 | FPR | Matris |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Bot ve PortScan birlikte, 256 akış profili | 831 | 0 | 0 | 0 | 0,4880 | %0 | `[[16854, 0], [831, 0]]` |
| Bot, aynı benign alt küme | 663 | 0 | 0 | 0 | 0,4904 | %0 | `[[16854, 0], [663, 0]]` |
| PortScan, aynı benign alt küme | 168 | 0 | 0 | 0 | 0,4975 | %0 | `[[16854, 0], [168, 0]]` |
| DDoS, 8.192 akış araştırma profili | 22.657 | 0 | 0 | 0 | 0,1268 | %0 | `[[3848, 0], [22657, 0]]` |

Sabit ikili model tüm örnekleri benign sınıflandırdığı için pozitif precision raporda sıfır konvansiyonuyla gösteriliyor. Birleşik Bot/PortScan deneyinin benign precision/recall/F1 değerleri **0,9530 / 1,0000 / 0,9759**. DDoS deneyindeki benign değerler **0,1452 / 1,0000 / 0,2535**. Bu model açık-domain testinde **FAIL**. PortScan’e özel önceki modelin sonucu ayrı kaldı. DoS, Heartbleed ve diğer sınıflar için bağımsız sınıf metriği **NOT RUN**. Her sınıf için ayrı eğitim ve bağımsız test desteği olmadığı için multiclass **BLOCKED**. [Eğitim, bölüm denetimi ve sabit model testleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/comparison-and-evaluation.json)

## Canlı özellik ve korunmuş artefaktlar

Ortak `agnobet-pcap-flow-v1` çıkarıcısının 16 alanı değişmedi. Tam PCAP ile 128 bayta kırpılmış PCAP, yerel fixture üzerinde üç tam akış vektörünü birebir üretti. İki gerçek kayıttan ayrıca 40.000 başlık tekrar karşılaştırıldı ve birebir eşleşti. Eksik alanlara varsayılan değer atanmadı. Başarı canlı Wi-Fi’de etiketli saldırı yakalaması yerine çevrimdışı özellik paritesine ait. [Vektör paritesi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/feature-parity.json) · [Gerçek başlık örneklemi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/actual-capture-parity.json)

PortScan araştırma modelinin SHA-256’sı `94e6a3c87bcec00709cd0c3d4c5935100f2b214a024aaaa6956876e59d4bcca1` olarak yeniden doğrulandı. Önceki aynı laboratuvardaki ayrı kampanya testinde 71 PortScan akışının 55’i yakalanmıştı. F1 **0,8730**, FPR **%0 (0/365)**. Bu testin adayına ve metriklerine müdahale edilmedi. Sekiz eski model dosyası ve üç önceki Windows ZIP’i de SHA-256 kontrolünden geçti. Eski SOC, PostgreSQL, Redis ve Docker yapılandırmaları korundu. [PortScan model ve test kaydı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/portscan-research.json)

Çarşamba/Cuma paket tekrarlarının süreleri yaklaşık **508 / 390 saniye**. Çalışırken gözlenen süreç çalışma kümesi üst değerleri yaklaşık **294 ve 393 MiB**. DDoS araştırma holdout replay’i yaklaşık **39 saniye** sürdü. Bu sayılar çevrimdışı veri hazırlığına ait. Canlı yakalama ve tahmin RAM/süre bütçesi, 256 akış sınırındaki veri kaybı, kalibre yanlış alarm oranı, canlı model yükleme ve yeniden başlatma güvenliği **BLOCKED**. Gerçek Wi-Fi’de etiketli saldırı/benign testi **NOT RUN**. Windows ZIP’i, gerçek saldırı trafiği ve canlı alarm entegrasyonu **NOT RUN**. 32 yerel Python testi **PASS**.

## SOC ve gösterim kapsamı

Mevcut Next.js arayüzü korundu. Model Laboratuvarı model kimliği, sürüm, özet, zaman, skor ve sentetik kaynak bilgisini zaten taşıyor. İleride doğrulanmış bir olay kaydı buna sınıf, kalibrasyon/eşik sürümü, yakalama zamanı, yetkiye göre maskelenmiş uçlar, akış özeti, kanıt kimliği ve tespit yöntemi eklemeli. `live`, `offline_replay` ve `research` kaynağı olay düzeyinde zorunlu olmalı. Bu alan eşlemesi yeni alarm üretimini açmıyor.

Hocaya gösterilebilecek doğrulanmış sonuçlar önceki PortScan kampanya testi, 128 bayt özellik paritesi, DistriNet ile Bot veri kurtarma, DDoS kapasite/RST deneyi ve etiketli DDoS akışlarıyla ilişkilendirilmiş hedef pencere ölçümleridir. Canlı DDoS/Bot alarmı ve farklı ağda genelleme henüz gösterim kapsamında değildir.
