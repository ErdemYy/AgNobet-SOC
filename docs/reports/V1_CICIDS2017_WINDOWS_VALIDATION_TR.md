# AğNöbet CICIDS2017 doğrulaması

7 Aralık 2026. Kesin eşleşen akışlarla bir LightGBM ikili araştırma modeli eğitildi. Ayrı Cuma kaydında saldırı duyarlılığı sıfır kaldığı için model canlı kullanıma alınmadı. Windows doğrulama adayı aynı SOC arayüzünde çevrimdışı sonucu ve Wi-Fi özellik sayaçlarını gösterir.

## Veri bütünlüğü ve çalışma bütçesi

| Dosya | Boyut (bayt) | İmza ile belirlenen biçim | Doğrulanan yerel MD5 |
| --- | ---: | --- | --- |
| `GeneratedLabelledFlows.zip` | 283.876.488 | ZIP | `5ca3f8f69e3514950681615824149973` |
| `Wednesday-workingHours.pcap` | 13.420.789.612 | PCAPNG | `a8c9cd0ea22e3df6acc1c5972f38f0bf` |
| `Friday-WorkingHours.pcap` | 8.839.309.056 | PCAPNG | `7366c552425956e610bd69f57feb7e7a` |

Üç özet indirmeyle gelen CIC `.md5` dosyalarıyla eşleşti. Arşiv ve Cuma özetleri ayrıca bağımsız yayınlarda görüldü. CIC portalında oturumsuz indirme kayıt formuna yönlendiriliyor. Yayıncı sunucusundan yeni bir MD5 kopyası alınamadı. [CIC veri sayfası](https://www.unb.ca/cic/datasets/ids-2017.html) · [Arşiv özeti](https://fenix.tecnico.ulisboa.pt/downloadFile/1689244997263067/82014-joao-meira_dissertacao.pdf#page=59) · [Cuma kaydı özeti](https://www.mdpi.com/1999-5903/18/10/562)

Başlangıçta C: ve TEMP aynı birimde 118.774.595.584 bayt boş alana sahipti. Toplam görünür RAM 15,25 GiB, boş fiziksel RAM 3,14 GiB idi. Önceki pilotun 50 GB geçici alan tavanı esas alındı. ZIP yalnızca MD5 doğrulamasından sonra açıldı ve dört CSV üyesi akış halinde okundu. PCAPNG dönüşümü borudan aktarıldı. Eşleşen iki JSONL dosyası toplam 6.967.919 bayt. İki ayrıştırıcının gözlenen bir örneklemedeki çalışma kümeleri yaklaşık 408 MiB ve 326 MiB idi.

## Eşleştirme ve sınıf kapsamı

23.786.752 paket işlendi. Yayıncının dakika hassasiyetindeki 12 saatlik saati, kayıt başlangıçlarıyla ve yayımlanan saat farkıyla UTC'ye hizalandı. Bir akış için aynı gün ve iki yön birlikte tarandığında örtüşen tek bir yayıncı satırı, aynı yönlü 5-tuple, zaman dilimi, mikro saniye düzeyinde aynı süre ve iki yönde aynı paket sayısı arandı. Negatif ölçümlü satırlar ve aynı 5-tuple'a sahip diğer satırlar dışlandı. Yönü veya sınırı belirsiz akışlara etiket verilmedi.

Yayıncının akış kapanışıyla AğNöbet'in kapanışı farklı olabiliyor. Ortak çıkarıcı, bir adresle sınırlı 60 saniyelik yakalama pencereleri ve canlı paket/akış limitleriyle çalıştırıldı. Zamanı geriye giden, eksik transport başlığı içeren veya sınırı aşan oturumların bekleyen eşleşmeleri kullanılmadı. Çarşamba 22.782 ve Cuma 18.665 akışta birden fazla etiket satırı zaman açısından olasıydı. Sonuçlar, tamamlanıp kesin eşleşen alt kümenin performansını ölçer. [CICIDS2017 etiket ve akış yapısı incelemesi](https://intrusion-detection.distrinet-research.be/WTMC2021/extended_doc.html) · [Saat çözünürlüğü kaydı](https://github.com/ahlashkari/CICFlowMeter/issues/173)

| Yayıncı sınıfı | CSV satırı | Kesin eşleşme | Bağımsız ikili test |
| --- | ---: | ---: | --- |
| BENIGN | 854.353 | 26.511 | Her iki yönde ölçüldü |
| DoS slowloris | 5.796 | 31 | 30 tekil akış, saldırı F1 0 |
| PortScan | 158.930 | 272 | 230 tekil akış, saldırı F1 0 |
| DDoS | 128.027 | 0 | Ölçülemedi |
| Bot | 1.966 | 0 | Ölçülemedi |
| DoS Hulk | 231.073 | 0 | Ölçülemedi, uygulama kusuru literatürde belgeli |
| DoS Slowhttptest | 5.499 | 0 | Ölçülemedi |
| DoS GoldenEye | 10.293 | 0 | Ölçülemedi |
| Heartbleed | 11 | 0 | Ölçülemedi |

## Bağımsız test

Birincil model Çarşamba'da eğitildi ve Cuma'da test edildi. İki gündeki aynı float32 özellik vektörlerinden 1.859 test satırı birincil tekil değerlendirmeden çıkarıldı. Eğitim ve testte kalan tekrarlar ayrıca tekilleştirildi. Eşik 0,50 olarak sabit tutuldu. Cuma'da eğitilip Çarşamba'da test edilen ikinci koşu DoS slowloris duyarlılığını ayrı ölçtü. Saldırı sınıflarının bağımsız kayıtlarda hem eğitim hem test desteği bulunmadığından multiclass modeli eğitilmedi.

| Deney ve sınıf | Precision | Recall | F1 | Destek |
| --- | ---: | ---: | ---: | ---: |
| Çarşamba → Cuma, benign | 0,9764 | 0,9999 | 0,9880 | 9.498 |
| Çarşamba → Cuma, saldırı | 0,0000 | 0,0000 | 0,0000 | 230 |
| Cuma → Çarşamba, benign | 0,9976 | 1,0000 | 0,9988 | 12.559 |
| Cuma → Çarşamba, saldırı | 0,0000 | 0,0000 | 0,0000 | 30 |

Satırlar gerçek, sütunlar tahmin ve sıra `[benign, saldırı]`. Çarşamba → Cuma macro F1 **0,4940**, matris `[[9497, 1], [230, 0]]`. Cuma → Çarşamba macro F1 **0,4994**, matris `[[12559, 0], [30, 0]]`. [Makine okunur değerlendirme](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/training/evaluation.json)

## Windows adayı

Canlı Wi-Fi yolu ile eğitim aynı `agnobet-pcap-flow-v1` durum makinesini ve 16 alanı kullanır. İki gerçek kayıttan alınan 40.000 paketin tam ve 128 bayta kırpılmış başlıkları birebir eşleşti. Test PCAP'iyle iki yolun tamamlanmış akış vektörleri de birebir eşleşti. Npcap oturumu açmadan yakalama tüketicisinin ortak çıkarıcıya veri gönderdiği doğrulandı.

CICIDS2017 modeli araştırma artefaktı olarak ayrı tutulur. SOC'daki CICIDS2017 göstergeleri çevrimdışı değerlendirme ve canlı özellik sayaçlarından oluşur. Suricata/Zeek tespit sayaçları ve Model Laboratuvarı'nın önceki sentetik tahminleri kendi mevcut kaynak bilgileriyle görünür.

25 Python testi ve temiz çıkarımda 28 Windows kabul kontrolü geçti. Windows kontrolleri giriş, Wi-Fi bağdaştırıcı keşfi, CICIDS2017 tahmin koruması, mevcut örnek tahminler, yeniden başlatma ve kapanışı kapsadı. Kapanıştan sonra iki yerel port boştu. Üretilen ZIP 115.868.942 bayt ve 3.775 manifest girdisi içeriyor. Sekiz mevcut model dosyasının ve iki eski Windows ZIP'inin SHA-256 değerleri yeniden doğrulandı. [Windows kabul kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/qa/windows-acceptance.json) · [Kaynak ve artefakt ölçümleri](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/resources-and-artifacts.json)

[Windows ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/delivery/Agnobet-Professional-SOC-CICIDS2017-Validation-Windows.zip) · [Akış vektörü paritesi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/pcap-feature-parity.json) · [Gerçek paket başlığı paritesi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/cicids-snaplen-parity.json) · [Araştırma modeli](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/training/cicids2017-binary.txt)
