# PAR-006 · Entegrasyon notu

**Araştırma dalı** `v2/detection-research`. Kod `a1578645a6ae3ce0322035812889d881a1b20283`. Başlangıç `5af8396899f480537855628c73bf5452406bc22d`. Kaynak uygulama dosyaları değişmedi. Yeni kod yalnız komutla çalışır, ürün başlangıcına, paketlemeye, alarm deposuna ve CI testpaths listesine eklenmedi.

## Foundation ile sınır

`v2/foundation` dalının `d8fbb59ec7b323c4ea28b78a4d62f4f857dd58c1` anındaki `docs/v2/SYSTEM_ARCHITECTURE.md`, `API_CONTRACTS.md` ve `ML_VALIDATION_PLAN.md` dosyaları salt okunur karşılaştırıldı. Bu belgeler araştırma dalında bulunmayabilir. O noktada `research/detection/` ve `docs/v2/detection-research/` için çakışan izlenen dosya yoktu. Foundation paralel geliştiği için entegrasyon anında yeniden kontrol edilmeli.

| Konu | Araştırma bulgusu | Entegrasyonda karar ve doğrulama |
|---|---|---|
| Katman adları | PAR-003 imza ve deterministik davranışı ayrı inceliyor. | İkisi Foundation L1 altında. PAR-003 ML katmanı Foundation L2'ye karşılık gelir. Foundation L3 açıklama bileşeni bu çalışmanın dışında. |
| Öncelikli · Alarm durumu | `deploy/professional-live/live_ids.py` UDP/ICMP için `shadowOnly` ile `liveAlert` çelişiyor. Sekiz adayın hiçbiri doğrulanmış değil. | Ürün sahibi mevcut kararın kapsamını onaylamadan bayrak değiştirmeyin. Matris, açıklama, gerçek `AlertEngine.ingest` kararı ve kalite çekimserliği için aynı test girdisini karşılaştırın. |
| Öncelikli · Sayaçlar | `live_measurement.py` tek raporda pencere ve oturum saati karışabiliyor. Toplam saat eski kayıtta bulunmayan dedektörleri de kapsayabiliyor. | V1 arşivlerine dokunmadan dedektör başına uygun süre, ham aday, epizot ve gerçek alarmı ayırın. 1.799,68 sn kaydında 4 aday için 8,0014/saat. Eksik dedektöre sıfır FP yazılmamalı. |
| Öncelikli · Model durumu | `model_lab.py::_ml_item` yerel etiketi ile `apps/ml/src/agnobet_ml/registry.py` kapıları farklı anlamda. | Sabit `validated` alanını operasyonel onay gibi sunmayın. Araştırma, dosya doğrulaması, çalışma zamanı eşliği ve aktivasyon engelleri ayrı doğrulansın. Bu fazda API alanları değişmedi. |
| Görünürlük | Foundation `API_CONTRACTS.md` bölüm 2.3'te `session.captureLoss` önerilmiş. | Kernel ve arayüz verisi ölçülemiyorsa `null` kalmalı. Akış tablosu tahliyesini, özellik kapasite kaybını ve sürücü kaybını toplamayın. Onay sonrası [ölçüm planını](REAL_NETWORK_VALIDATION_PLAN.md) kullanın. |
| Fiziksel güvenlik | `live_network.py` ağ kategorileri eski Private anlatımından geniş. | Onay beyanı ve hata metni ile geçerli koşulları eşleyin. Bilinmeyen kimlik ve ağ değişimi ret testleri korunsun. Bu öneri yeni ağ izni sağlamaz. |
| Davranış eşliği | S dikey 15 port, W 20 ve veri payı, A 25 ve başarısızlık payı. | Her motoru kendi zaman penceresiyle etiketleyin. Kural sürümü ve kaynak gösterilmeden sayıları birleştirmeyin. Ortak negatif korpus olmadan eşikleri taşımayın. |
| Sınıf ve köken | İzole loopback, sentetik, offline replay ve fiziksel köken farklı. | Kaynaklar arası yanlış birleştirme ve tek taramaya iki olay riskini test edin. Laboratuvar sonuçları fiziksel sayaçlara, gölge skorlar aktif alarmlara taşınmamalı. |
| ML kapıları | Foundation G6 hedefi ≥24 saat ve ≤1 FP/saat. Mevcut PortScan ve DDoS protokolü üst %95 sınırını ≤0,5/saat alıyor. Foundation G8 PSI 0,2/0,3 ve otomatik gölge öneriyor. Mevcut drift 0,10/0,25 ve gözlem amaçlı. | Sınıflandırıcı ve kural kabulünü ayrı izleyin. G8 bir tasarım önerisidir. Otomatik durum değişikliği eklenmedi. G10 akış başına çıkarım hedefi ile 837 olaylık grup zamanını karşılaştırmayın. |

## Uygulama sırası

1. Ortak değişikliklerden önce kaynak, dedektör, kalite ve kabul durumlarının anlamı üzerinde uzlaşın. Nihai çalışma ağacında yalnız [teslimat listesindeki](PARALLEL_DEVELOPMENT_REPORT.md) yeni yolları inceleyin. Araştırma kodu açık test komutu dışında içe aktarılmamalı.
2. [Benchmark protokolünü](BENCHMARK_PROTOCOL.md) küçük kayıtlı örneklerle çalıştırın. Git dışı veri yoksa senaryo atlamasını görünür tutun. Sentetik koşulara erişildiğinde özet doğrulaması ve çift teslim testini ekleyin. CI için ayrı iş kararı Foundation ekibinde.
3. Ortak değişiklikler ayrı incelemeye tabi olsun. Mevcut gerçek motor koruması, RBAC, izin, köken, depolama, gizlilik ve model engelleri korunmalı. Operasyonel etkinleştirme veya ana dala birleştirme bu teslimatın parçası değil.
4. Geri alma gerekirse yalnız araştırma kodu ve beraberindeki yedi belge çıkarılabilir. Şema dönüşümü, servis yeniden başlatma ya da model geri yükleme gerekmez. Git dışı test kayıtları bağımsızdır ve korunmalıdır.
