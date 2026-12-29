# PAR-007 · Yakalama kalitesi ve ölçüm sözleşmesi

## Bağımsız sayaç sağlayıcısı

`deploy/professional-live/capture_quality.py` yalnız sağlanan veriyi işler. `QualityMonitor(provider, stale_seconds=...)` her `poll()` çağrısında tek `Sample` okur. Sağlayıcı yerel ve oturuma özgü, opak bir dönem kimliği kullanır. Kimlik çıktıdan çıkarılır. Bileşen yakalama açmaz, sürücü çağırmaz, zamanlayıcı veya HTTP uç noktası kurmaz. Bu fazda Windows paketine eklenmedi.

| Alan | Birim ve dayanak |
|---|---|
| `kernelDropped`, `interfaceDropped` | Sürücü ve arayüz düzeyinde ayrı birikimli paket sayıları. Mevcut dumpcap akışında iki değer de bilinmiyor. |
| `queueDropped` | Uygulama kuyruğundan düşen kayıt. Doğrudan okuyucudan türetilemez. |
| `normalizationRejected`, `parseErrors` | Normalleştirici reddi ve ayrıştırıcı hatası. IP dışı paket, filtre dışı kayıt ve desteklenmeyen günlük otomatik hata sayılmaz. |
| `featureCapacityDrops`, `flowTableEvicted` | `capture.py::Capture.status` içindeki `capacityTelemetry` değerleri. Özellik çıkarıcısında kaybedilen akış ve tablodan çıkarılan akış farklı birimlerdir. Alan yoksa null. |
| `idsCapacityEvents`, `idsErrors` | `liveIds.capacityEvents` ve `liveIds.errors`. Kapasite olayı ve işleme hatası. |
| `duplicateRecords` | Aynı kapsamda gözlenen kayıt tekrarı. Alarm kanıt tekilleştirmesi ve PCAP parçası tekrarlarıyla karıştırılmaz. |
| `processingLatencyMs` | Sağlayıcının tek işlem için verdiği süre. Ölçülmediyse null. Akış özelliği ortalaması, paket yaşı ve canlı alarm gecikmesi ayrı tutulur. |
| `lastDataAt`, `dataAgeSeconds` | Durum uyarlayıcısında IDS'nin son paket zamanı ve örneğin alındığı ana göre yaşı. Son paketin işlenmiş veya alarm üretmiş olduğu garantisi verilmez. |

`Sample.from_status` mevcut anlık görüntüden yalnız karşılığı bulunan dört sayacı ve son paket zamanını alır. Kalanlarının kaynağı gelecekte ayrı sağlayıcılardır. Ölçülmemiş sayaçlar JSON null olarak ve `unavailable` listesinde görünür. Ölçülmüş sıfır geçerlidir. Farklı katmanlar toplanmaz. Çift sayım, farklı filtreler, sayaç kapsamı, yön ve zaman tabanı çözülmeden yüzde üretilmez.

### Örnekler arası geçiş

- Her sayaç negatif olmayan tamsayı veya null kabul eder. Zamanlar saat dilimli olmalıdır. Aynı dönemde tekrarlanan veya geriye giden örnek zamanı, gelecekteki veri zamanı ve geçersiz gecikme reddedilir. Hatalı örnek önceki tabanı değiştirmez.
- İlk okuma ve yeni oturumda fark null. Eksik ölçümden sonra iki geçerli ardışık değer gerekir. Azalan sayaç `resets` listesine girer. Taşma miktarı tahmin edilmez. Yeni değer sonraki örneğin tabanıdır. İki okuma arasındaki görünmeyen sıfırlama sağlayıcının dönem kimliğiyle bildirilmelidir.
- Öncelik sırasıyla veri yaşı eşiği aşılırsa `stale`, artan olumsuz sayaç veya reset varsa `degraded`, son zaman ya da bütün sayaçlar eksikse `unknown`, eksik ölçüm veya fark varsa `partial`, kalan durumda `healthy`. Bu sınıflar yalnız ölçülen aralığı kapsar. Sessiz trafik durumu kesinti kanıtı sağlamaz. Sağlık etiketleri kendiliğinden müdahale veya yetki değişikliği başlatmaz.
- `proposed_capture_loss` foundation `docs/v2/API_CONTRACTS.md` §2.3 için önizleme üretir. Zorunlu iki akış sayacı yoksa nesnenin tamamı null kalır. Sürücü değerleri tek tek null olabilir. Ortak anlık görüntü ve SSE değişmedi.

## Ölçüm defteri

`live_measurement.BenignLedger` yeni kayıtları `agnobet-benign-ledger-v3` olarak saklar. Eski V1/V2 dosyaları okunur ve yerinde dönüştürülmez. Aynı kimlikle mevcut raporun üzerine yazılması reddedilir. `ValidationStore.public_report` yeni dosyayı mevcut ayrıntı uç noktasına V2 biçiminde yansıtır. Eski kayda ait tarihi oranlar ayrıntıda aynen korunur. Toplu görünüm oranı kayıtlı satırlardan ve sürelerden yeniden hesaplar.

| V3 iç ölçüm alanları | Hesap |
|---|---|
| `label`, `observedSeconds` | `assumed_benign`. İlgili dedektörün satırları bulunan oturumda ilk ve son paket arasındaki süre. Etkin oturum boyunca çalıştığı varsayılır. Sessiz boşluklar dahil. Kapalı IDS, boş blok ve eski kayıtta bulunmayan dedektör süre kazanmaz. |
| `evaluableWindowSeconds` | Kalite koşulunu sağlayan değerlendirilebilir pencere sayısı × nominal saniye. Kenar pencereleri kısmi olabilir. DDoS’ta birden çok hedef aynı anda pencere açabilir. Bu süre gözlem süresini aşabilir. |
| `qualityExcludedWindowSeconds`, `unassessedWindows` | Eksik gözlem, IDS kalite bayrakları, DNS kırpılması ve UDP geçmişi gibi çekimserlikler nominal süreyle sayılır. Kapanmış dedektör durumu olmayan etkinlik satırları ayrıca sayılır. DDoS ısınması `ddosWarmupWindows` içinde ayrı tutulur. |
| `rawCandidates`, `flaggedWindows` | IDS çıkışına ulaşan sinyaller veya DDoS eşik geçişleri ve uygun işaretli pencere sayısı. Sinyal öncesi çekimserlik aday üretmez. Beacon son bağlantının penceresine yazılır. |
| `candidateEpisodes` | Oturum ve dedektör içinde kesintisiz işaretli zaman dilimleri. Boşluk, olumsuz veya dışlanan pencere diziyi keser. Ofset yoksa ya da sıralama belirsizse null. Kimlik saklanmadığından aktör veya olay sayısı çıkarılamaz. Eski `ddosEpisodes` satır gruplamasını korur. |
| `alertsCreated`, `mergedSignals` | Alarm motorunun `alerted` ve `merged` dönüşleri. Karar eksikse null. Gölge DDoS yolunda alarm üretilmez. |
| `missingExposure`, `missingDecisions` | Truncation, işlem hatası, ölçülmeyen süre veya eksik motor kararı durumlarını görünür tutar. Defterden gerçek ağdaki kayıp paket veya sessiz aralığın sebebi çıkarılamaz. |
| `flaggedPerObservedHour`, `flaggedPerWindowHour` | Aynı işaretli pencere sayısı × 3600, ayrı ayrı gözlem ve değerlendirilebilir pencere saniyesine bölünür. Geçersiz payda null. |
| `confirmedFalseAlerts`, `confirmedFalseAlertsPerHour` | Bağımsız hüküm bulunmadığından otomatik defterde null. `live_validation.reviewed_false_alerts` bağımsız etiketlenmiş aynı kapsamdaki sayıları çevrimdışı alır. Kısmi incelemede oran üretmez. Kimlik ve etiket doğrulaması bu işlevin dışındadır. |

`live_validation.benign_summary` defter için ham gözlem saniyesini hem nokta tahmininde hem Poisson aralığında kullanır. Eksik veya kesilmiş payda oranı geçersiz kılar. Gözlem alanı hiç bulunmayan saf pencere deneylerinde yalnız değerlendirilen nominal süre kullanılır. Etkin pencere sayısı ve binom aralığı ayrı tahminlerdir. Bağımlılık ve etiket eksikliği nedeniyle bu aralıklar üretim kabulü sağlamaz.

[Testler](../../../research/detection/tests/test_quality_benchmark.py) ve [defter regresyonları](../../../research/detection/tests/test_runtime.py) sahte sağlayıcı, eski kayıt, birleştirme ve eksik veri davranışlarını kapsar.
