# PAR-008 çalışma zamanı entegrasyonu

## Oturum ve kalite

`deploy/professional-live/capture.py` içinde her `Capture.reset` yeni bir `RuntimeQuality` ve `QualityMonitor` kurar. Başlatma kontrolleri, bağdaştırıcının yeniden keşfi ve izin doğrulaması korunur. İlk ölçüm işçi kurulumu ardından, sonraki ölçümler PCAP başlığında, sunucunun mevcut yaklaşık bir saniyelik koruma döngüsünde ve işçi kapanışında alınır. Her pakette yeni bir durum nesnesi oluşturulmaz. İlk örnekte önceki değer ve fark bilinmez. Saat Windows'ta kısa aralıkları ayırmak için UTC başlangıcına monoton geçen süreyi ekler.

`LabServer.runtime_quality()` kilit altında tutulan son örneğin kopyasını verir. Okuma yan etkisizdir. `idle → starting → running → stopping/stopped` normal yolu, `failed` hata sonunu ifade eder. Doğal limitte doğrudan `stopped` görülebilir. Sonuç sonraki sıfırlamaya dek sabittir. Mevcut `Capture.status()` oturum tamamlandıktan 120 saniye sonra durumu sıfırlayabilir. Kalıcı kalite arşivi eklenmedi.

| Alan | Gerçek kaynak ve sınır |
|---|---|
| featureCapacityDrops, flowTableEvicted | `capacityTelemetry` ile aynı sayaçlar. Özellik hattı açıksa atılan özellik akışlarını ve tablodan çıkarılan akışları gösterir. |
| idsCapacityEvents, idsErrors | `_ids_status` üzerinden IDS kapasite olayları ve işleme hataları. IDS yoksa null. |
| parseErrors | PCAP çerçeveleme hataları. Filtre kapsamı dışında kalan paket ve istenen duruş sırasındaki kesik okuma sayılmaz. |
| lastDataAt, dataAgeSeconds | IDS son paket zamanı ve örnekleme anındaki yaşı. Eski kayıtta bayat görünmesi beklenir. |
| kernelDropped, interfaceDropped, queueDropped, normalizationRejected, duplicateRecords, processingLatencyMs | Bu sağlayıcıda ölçülemiyor. Null kalır. Özellik işlem süresi uçtan uca gecikmeyi vermez. |

`capture_quality.py` ilk değer, sayaç artışı, gerileme, kaybolan alan ve sağlayıcı hatasını ayırır. Sağlayıcı hatasında eski değer silinir, fark hesabı yeniden başlar ve `providerFailures` artar. Bilinen sayacın kaybolması, gerilemesi veya sağlayıcının kesilmesi `coverageUncertain` bırakır. Kalite kaydı paket kaybı yüzdesi üretmez. Hata nedeni ham veriyle dışarı yansıtılmaz.

Örnekte `unknown/partial/healthy/degraded/stale`, oturumda ayrıca `unavailable/failed` görülebilir. İlk paket gelmeden de beş saniye aşılırsa oturum sağlığı `stale` olur. Bu durum sessiz bir hatla uyumludur. Tek başına kesinti sayılmaz. `healthChanges` durum geçişlerini sayar. Kalite durumu alarm yetkisini değiştirmez. Mevcut sinyal düzeyindeki `dataQuality` çekimserlik kararı korunur. `physicalVerification` her zaman `not_verified` kalır.

## Kapanış ve hata sınırları

- `Capture.start/consume/_release_process` işçi başlatma hatasında, kurulum istisnasında, bozuk PCAP veya başarısız süreç çıkışında zamanlayıcı, boru ve Windows Job kaynaklarını kapatır. Süreç bekleme sınırı üç saniyedir. Kontrollü durdurma çalışana en çok beş saniye bekler. Temiz EOF ve sıfır çıkış kodu normal limit olarak ele alınır. Erken sessiz EOF'un nedenini dış gözlem olmadan kanıtlayamayız.
- `server.py` koruma döngüsü karar veremediğinde yakalamayı durdurur. Beklenmeyen istisnada yalnız sınıf adı tutulur ve `guard_unavailable` kullanılır. Kapanış SSE'ye bildirilir, koruma ve spool işçileri için sınırlı bekleme uygulanır. Model süreci ve sunucu kapatılır. `model_runtime.py` zaman aşımında da boruları kapatır. `capture_service.py` kapanış dönüş tipi netleştirildi.
- Testler kontrollü süreç ve akış nesneleri kullanır. Windows Job'un gerçek sürücüyle davranışı, tüm sunucunun zorla öldürülmesi ve güç kesintisinde son örneğin kalıcılığı sınanmadı.

## HTTP zinciri ve köken

`research/detection/tests/test_par008.py` içindeki `test_authorized_offline_chain_and_quality` gerçek yerel HTTP sunucusuna sentetik PCAP verir. Ayrıştırıcı, dedektör, kalite kararı, alarm motoru (`AlertEngine`), olay deposu ve yetkili analist okuması aynı zincirdedir. İlk sinyal alarm açar, aynı kanıt tekilleştirilir, sonraki pencere aynı olayın son görülme zamanını ilerletir ve tekrar sayısı iki olur. Zaman gerilemesi çekimser kalır. Yetkisiz okuma ve çıkış sonrası istek 401, yanlış rol ve eksik CSRF 403 döner.

`test_guard_tick_and_controlled_stop` sentetik NULL bağlantı katmanı verisini sahte süreçten gerçek Capture işçisine aktarır. Yalnız `lab_live` bölümünde bir alarm görülür. HTTP replay yolu yalnız `offline_replay` üretir. Her iki testte `live` sıfırdır. `test_idle_api_and_sse_keep_v1_without_sensor_or_models` eksik Npcap ve model durumlarını, V1 HTTP ve SSE anahtarlarını karşılaştırır.

## DoS ve DDoS bulguları

| Girdi | Gözlenen sonuç |
|---|---|
| Sentetik 3.200 SYN, tek görünür kaynak | Tek kaynak adayı. NAT arkası sayısı bilinmiyor. |
| Sentetik 32 × 100 SYN | Dağıtık aday, 32 görünür kaynak. Adres sahteciliği ve NAT belirsiz. |
| Sentetik 3.200 veri taşıyan ACK | Aday yok. Meşru yüksek hacmin yalnız bir örneği. |
| Tek SYN'in 2.000 tekrarı | Tek kaynak adayı. Paket sayısı bağımsız bağlantı sayısını kanıtlamıyor. |
| 32 × 100 UDP yanıtı, önceki istekler mevcut | Aday yok. İstek yönü kaldırılınca kalite `ok` iken dağıtık aday oluştu. Zaman gerilemesi eklenince motor çekimser kaldı. |
| Yerel CICIDS2017 dos, 335 paket | Sinyal yok. |
| Yerel CICIDS2017 ddos, 17.033 paket | İki tek kaynak sinyali, bir offline alarm. Dağıtık aday yok. |
| Yerel CICIDS2017 portscan, 2.028 paket | Bir tarama sinyali ve bir offline alarm. |

Yerel kesitler `test_live_ids.REPLAY_INPUTS` yolundan salt okunur kullanılır. `package_policy.WITHHELD_PCAPS` ile boyut ve SHA-256 eşleşmesi zorunludur. Girdiler dağıtılmaz. Dosya adı pencere etiketi sağlamaz. Bu örneklerden duyarlılık, yanlış alarm oranı veya fiziksel DDoS başarısı çıkarılamaz.

`live_alerts.py` içinde 60 saniyede dedektör başına 10, toplam 30 yeni alarm sınırı korunur. 300 saniyelik birleştirme kontrolü yeni alarm kotasından önce çalışır. Testte kota dolunca yeni anahtar sınırlanır, açık alarm güncellenir ve 61. saniyede yeni anahtar kabul edilir. Kanıt ayrımı kaynak bazlıdır. Kota kovaları kaynaklar arasında ortaktır. Yön görünürlüğünü ayrıca işaretleme, tekrarları bağımsız bağlantılardan ayırma ve kota izolasyonu için etiketli karşılaştırma ve kullanıcı kararı gerekir. Eşik ve yetki değişmedi.

## V3 ve ML

`live_measurement.py` içinde sensör kesintisi, sayaç sürekliliğinin kaybı, başarısız süreç, paket hız sınırı, watchdog veya koruma döngüsü hatasıyla kapanan ölçümde `interrupt()` uygulanır. Ham ilk-son paket aralığı üst düzeyde korunur. Dedektörün güvenilir gözlem süresi, epizot sayısı ve gözlem süresine dayalı oranlar bilinemez. Pencere süreleri ve elde edilmiş sayımlar korunur. Belirli bir dedektörün `unavailable` penceresi diğer dedektörlerin paydasını bozmaz. Toplamada eksik süre sıfırla tamamlanmaz. V1/V2 kayıtları dönüştürülmez.

`runtime_contracts.py` V3 önizlemesinde aday, işaretli pencere, epizot, oluşturulan alarm ve birleştirilen sinyali ayrı tutar. Karar kaydı eksikse alarm ve birleşme sayısı null kalır. `assumed_benign` bağımsız inceleme bekler. Doğrulanmış yanlış alarm sayısı ve saatlik oranı null kalır. ML önizlemesi yalnız deneysel, aktive edilmemiş araştırma profilini kabul eder. Bütünlük, özellik eşliği, veri kabulü ve aktivasyon ayrı alanlardır. Örnekler `research/detection/tests/fixtures/par008.json` içindedir.
