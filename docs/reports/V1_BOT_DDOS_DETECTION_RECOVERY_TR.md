# AğNöbet Bot ve DDoS tespiti

7 Aralık 2026. Bot ve DDoS için mevcut doğrulanmış akışlar birer yayımlanmış saldırı kampanyasına ait. Bu yüzden sınıfa özel modeller eğitilmedi. DoS deneyinde 8.192 akışlık çevrimdışı araştırma profili **959 GoldenEye** ve **1 Slowhttptest** akışını kesin olarak eşleştirdi. Canlı profilin 256 akış sınırı ve önceki PortScan modeli korundu.

## Önceki deneyin kapsamı

Önceki adayların eğitiminde 138 DoS slowloris akışı vardı. Bot ayrı validation grubuydu, DDoS ise ayrılmış araştırma testi olarak tutuldu. Adaylar Bot validation’da kabul eşiğini geçemediği için DDoS testinde puanlanmadı. Sabit eski ikili modelin Bot ve DDoS testlerindeki sıfır duyarlılığı, eğitimde görülmemiş saldırı türlerine aktarımın başarısız olduğunu gösterir. Bot üzerinde eğitilmiş bir modelin başka bir Bot kampanyasına veya DDoS üzerinde eğitilmiş bir modelin başka bir DDoS yakalamasına genellemesi ölçülmedi. [Önceki genişletilmiş deney](V1_CICIDS2017_DISTRINET_RECOVERY_TR.md) · [PortScan ve genelleme raporu](V1_CICIDS2017_GENERALIZATION_TR.md)

## Bot ve DDoS veri soyu

Denetim, daha önce zaman ve paket sayısıyla kesin eşleştirilmiş DistriNet satırlarından yeniden üretildi. Yönlerden bağımsız 5-tuple, IP çifti, yerel uç, karşı uç ve onun portundan oluşan bağlantı ailesi, zaman dilimleri ve float32 özellik vektörleri sayıldı. Zaman grubu, gözlenen akışlar arasında 60 saniyeden uzun boşlukla ayrılan etkinliği gösterir. Kampanya sayısı için yayıncı kaydı esas alındı.

| Ölçüm | Bot | DDoS |
| --- | ---: | ---: |
| Kesin eşleşmiş saldırı akışı | 663 | 22.728 |
| Yön bağımsız tekil 5-tuple | 663 | 17.538 |
| IP çifti | 5 | 1 |
| Yerel uç | 5 | 1 |
| Yerel uç, karşı uç, karşı port ve protokol ailesi | 5 | 17.538 |
| Tekil float32 vektör | 663 | 22.708 |
| Dolu 1 dakika / 5 dakika dilimi | 56 / 13 | 6 / 2 |
| 60 saniyeden uzun aralıkla ayrılan etkinlik grubu | 10 | 1 |
| Aynı dakika, yerel uç ve protokolde benign akış | 464 | 1 |
| Kaynakla doğrulanan bağımsız saldırı kampanyası | 1 | 1 |

Bot’un 10 etkinlik grubu ve beş yerel ucu, Cuma günkü aynı ARES senaryosuna ait. Bot modeli, sınıfa özel baseline karşılaştırması ve bağımsız değerlendirme **BLOCKED**. DDoS akışları Cuma günkü tek DDoS olayından geliyor. Aynı araştırma replay’inde bulunan 6.107 benign akışın yalnız biri saldırı akışlarıyla aynı dakika, yerel uç ve taşıma protokolünü paylaşıyor. DDoS’a özel akış modeli ve bağımsız değerlendirme **BLOCKED**. Bot ve DDoS precision, recall, F1, macro F1 ve FPR **NOT RUN**. Hiçbir kampanya eşik seçimi veya test için bölünmedi. [Kampanya ve bağlantı denetimi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/campaign-audit.json) · [UNB kampanya takvimi](https://www.unb.ca/cic/datasets/ids-2017.html)

Ayırma koşulu her sınıf için farklı kampanyalara bağlı eğitim, validation ve test gruplarını gerektirir. Aynı akış, ters yönlü 5-tuple ve eşdeğer float32 vektör bölümler arasında kullanılamaz. Pencere modellerinde komşu pencereler olayla birlikte tek bölüme atanır. Ağırlık, eşik ve hiperparametre seçiminde yalnız geliştirme grupları kullanılır. Bu koşullar sağlanmadığı için yeni bölüm manifesti veya model dosyası üretilmedi.

## DoS kapasite ve kapanış deneyi · PASS

Çarşamba kaydının yayımlanan DoS ve Heartbleed saatleri içindeki beş altı dakikalık kesit üç ayarla tekrar işlendi. Her profilde 1.322.736 paket aynı zaman sırasıyla kullanıldı. Oturum süresi, 30 saniyelik boşta kalma süresi ve 100.000 paket sınırı sabit kaldı. İkinci profil sadece aktif akış kapasitesini 256’dan 8.192’ye çıkardı. Üçüncü profil aynı araştırma kapasitesinde TCP akışını ikinci FIN’de kapatarak son ACK beklemesinin etkisini izole etti. RST işleme biçimi korundu.

| Sınıf | Kesitlerdeki geçerli etiket satırı | 256, son ACK | 8.192, son ACK | 8.192, ikinci FIN |
| --- | ---: | ---: | ---: | ---: |
| Benign | 27.451 | 2.032 | 10.719 | 7.460 |
| DoS slowloris | 1.013 | 0 | 0 | 0 |
| DoS slowloris · Attempted | 450 | 7 | 191 | 191 |
| DoS Slowhttptest | 703 | 0 | 1 | 0 |
| DoS Slowhttptest · Attempted | 668 | 0 | 0 | 0 |
| DoS GoldenEye | 3.767 | 0 | 959 | 959 |
| DoS GoldenEye · Attempted | 78 | 0 | 0 | 0 |
| DoS Hulk | 52.926 | 0 | 0 | 0 |
| DoS Hulk · Attempted | 20 | 0 | 0 | 0 |
| Heartbleed | 3 | 0 | 0 | 0 |

56 kapasite hatası 8.192 profiliyle giderildi. Altı pencere paket sınırına ulaştı. GoldenEye için **%25,46** eşleşme elde edildi. İkinci FIN kapanışı GoldenEye eşleşmesini artırmadı ve benign eşleşmelerden bir bölümünü ve tek Slowhttptest eşleşmesini kaybetti. Kesit deneyindeki slowloris sonucu, ayrı tam gün replay’inde elde edilen 138 etkili slowloris eşleşmesini değiştirmez. Attempted akışları etkili saldırı sayılmadı. Araştırma profilleri model girdisi yayımlamadı. İkinci FIN politikası canlı agnobet-pcap-flow-v1 semantiğinden ayrı tutuldu. Bağımsız aynı sınıf kampanyası bulunmadığı için DoS eğitimi **BLOCKED**. [256 akış](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/live_limits.json) · [8.192 akış](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/research_capacity.json) · [İkinci FIN](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/research_mutual_fin.json)

## Hedef penceresi gözlemi · PASS

Akış tablosundan bağımsız akışlı gözlemci yalnızca etkin beş saniyelik pencereyi bellekte tutar. Bir pencere için en çok 32 hedef tanımlanabilir ve hedef başına türü ayrı iki tekillik kümesinin her biri 4.096 kimlikle sınırlıdır. Tam taşıma başlığı veya küme kapasitesi yetersiz kaldığında kesin akış sayısı boş gelir. Paket sayısı ve protokol dağılımı ölçülmeye devam eder. Hedef yoğunluğu, pencere içinde izlenen bütün hedeflere giden paketlerden belirli hedefe gelen paydır. Çıktıda hedefler yerel takma kimliklerle görünür.

| Kayıt bağlamı | Hedefte dolu pencere | Paket/s | En çok tekil gelen akış | Görünür kaynak IP | En yüksek hedef payı |
| --- | ---: | ---: | ---: | ---: | ---: |
| Çarşamba DoS bağlamı | 72 | 10–69,4 | 169 | 1–4 | %75,18 |
| Cuma karşılaştırma bağlamı | 22 | 0,4–18,4 | 17 | 1–2 | %38,89 |
| Cuma DDoS bağlamı | 69 | 0,8–881,4 | 1.227 | 1–4 | %97,79 |

DDoS bağlamında hedefe gelen 207.305 TCP ve 64 UDP paketi ölçüldü. Önceki kesin akış kanıtıyla ortak 66 pencere 25,6–881,4 paket/s aralığında kaldı. Üç bağlamda aynı pencere özellikleri tam PCAP ve 128 bayt kesit üzerinden birebir üretildi. Kimlik kapasitesi aşılmadı. Ayrı birim testi 300 farklı akışın 256 aktif akış sınırına bağlı olmadan sayıldığını doğruladı.

NAT gözlem noktasında görülen kaynak adreslerinin sayısını değiştiriyor. DoS ve DDoS bağlamlarının ikisi de bir ile dört görünür kaynak barındırdı. Paket hızı, akış yoğunluğu veya tek bir akış, dağıtık saldırıyı tek başına doğrulamıyor. Tablodaki bağlam adları gözlem aralığını gösteriyor. Bunlar tüm pencereyi sınıflandıran etiketler olarak kullanılmadı. Bağımsız DDoS ve doğrulanmış benign pencere desteği yetersiz olduğundan pencere dedektörü ve eşik seçimi **BLOCKED**. Pencere tespit metriği **NOT RUN**. [Pencere replay ve parite kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/target-windows.json) · [Akışla bağlanmış önceki DDoS pencereleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-distrinet-20261207/ddos-distrinet-linked-windows.json)

## PortScan, birleşik sistem ve canlı kabul

PortScan araştırma modeli **PASS**. SHA-256 özeti eşleşti. Önceki aynı laboratuvardaki ayrı kampanya testinde **55/71 tespit**, **F1 0,8730** ve **0/365 yanlış pozitif** sonucu korundu. Sekiz korunan model dosyası ve üç önceki Windows ZIP’i doğrulandı. Ortak akış çıkarıcısı ve orijinal Next.js SOC değişmedi. 35 yerel test **PASS**. [Artefakt SHA-256 kontrolü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/protection-verification.json) · [Ortak çıkarıcı fixture paritesi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-specialists-20261207/flow-parity.json)

Multiclass ve uzman dedektör birleşimi **BLOCKED**. Birleşik değerlendirmeye geçildiğinde dedektör kararları ve kanıtları ayrı tutulmalı. Bir olayda çelişen kesin sınıflar varsa olay çelişkili olarak işaretlenmeli. Şüphe skoru tek başına geçerli olduğunda sınıf bilinmiyor olarak gösterilmeli. PortScan sonucu yalnız araştırma modeline, yeni hedef ölçümleri offline_replay kaynağına aittir. Canlı alarm entegrasyonu **NOT RUN**.

Canlı kabul için gerçek Wi-Fi vektör üretim oranı, yakalama ve kaynak kapasitesi, çalışma gecikmesi ve gerçek benign trafikte yanlış alarm ölçümü eksik. Gerçek ağda saldırı trafiği üretilmedi. Yeni veri indirilmedi, yeni Windows ZIP’i oluşturulmadı ve SOC’ye canlı model bağlanmadı.

Hocaya doğrulanmış PortScan kampanya testi, Bot ve DDoS için veri soyu, GoldenEye kapasite deneyi ve 128 baytla birebir üretilen hedef pencere replay’i gösterilebilir. Çok sınıflı ve canlı saldırı tespiti bu gösterimin kapsamında değildir.
