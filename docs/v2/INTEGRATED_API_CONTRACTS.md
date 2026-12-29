# INTEG-01 · Birleşik API sözleşmeleri

Bu ek Windows yerel SOC profilini kapsar. Ana FastAPI sunucusuna Windows işlevleri taklit edilerek eklenmedi. Yolların ortak öneki `/api/v1`. Tarayıcı aynı kökenden istek yapar. Paket arayüzü 127.0.0.1:47631, özel API 127.0.0.1:47632 üzerinde çalışır.

## Oturum ve örnek

LIVE-02 yalnız runtime-v2 içinde `snapshot.traffic.series[].measuredAt` (grubun ilk paketinin UTC zamanı) ve `snapshot.traffic.accounting` ekler. `t` monoton saniyedir. `recordsObserved` tam kayıtları, `packetsProcessed` kapsam içi IP paketlerini sayar. Başlangıç öncesinde ikisi de null kalır. `physicalDropCounters=unsupported` mevcut borunun yeteneğidir. `telemetrySamplesLost=null` sıra kanıtının olmadığını gösterir. Eski sürümlerde bu ekler bulunmayabilir. [Ayrıntılar](TELEMETRY_RELIABILITY_REPORT.md)

| GET | Sözleşme |
| --- | --- |
| `/live/snapshot`, `/live/stream` | Mevcut `agnobet.live.v1`. Alt görünümlerin alanları korunur. |
| `/live/snapshot?view=runtime-v2`, `/live/stream?view=runtime-v2` | `contract=agnobet.runtime.v2`, `schemaVersion=2`, `role`, `startedAt`, `quality`, `snapshot` |
| `/windows/measurement/v3?detector=portscan_behavior` | `agnobet-measurement-preview-v3`, isteğe bağlı `report` |
| `/windows/research/v1` | `agnobet-research-v1`, `models[]`, `llmAnalyst=unavailable` |

Admin ve analist oturumu gerekir. Oturumsuz istek 401, yasak rol 403 alır. Bilinmeyen veya tekrarlanan canlı görünüm 400 alır. Oran ve eşzamanlı akış sınırları geçerlidir. V1 tanıyan eski sunucu sorguyu yok sayarsa istemci kalite iddiasında bulunmaz. Bilinmeyen sözleşme, uygunsuz kaynak, rol ile uyumsuz `canStart` veya tutarsız sayaçlar kullanılamaz duruma geçer.

HTTP ve SSE aynı projeksiyonu çağırır. Yakalama kilidi altında durum, rolün görebildiği telemetri, kalite ve başlangıç alınır. Motor sorguları kilidin dışındadır. `snapshot.generatedAt` yanıt zamanıdır. `quality.sample.measuredAt` ölçüm, `lastDataAt` son veri zamanıdır. Ardışık isteklerde yeni ölçüm oluşabilir. Akışta `snapshot` öncesi oturum tekrar denetlenir. Çıkışta `end/session_ended`, süre sınırında `end/stream_lifetime` gelir. 6,5 saniye yanıtsız akış kapanır. İki başarısız denemeden sonra HTTP sorgusuna geçilir ve 15 saniye sonra SSE yeniden denenir.

Kalite şemaları `agnobet-runtime-quality-v1` ve `agnobet-capture-quality-v1`. `phase`, `health`, `coverageUncertain`, `providerFailures` ve örnek ayrı taşınır. Çalışan oturumda beş saniyeyi aşan eski örnek bayat olarak işaretlenir. `kernelDropped` ve `interfaceDropped` ölçülmediyse null kalır. Özellik kapasitesi, akış tahliyesi, IDS kapasitesi ve hatalar uygulama sayaçlarıdır. Boşta trafik hızı çizgiyle gösterilir. Bitmiş ölçüm önceki oturuma aittir. Fiziksel doğrulama `not_verified` kalır.

## Kaynak ve yetki

- `live` fiziksel, `lab_live` izole sanal oturum, `offline_replay` tekrar, `lab_simulation` sentetik kayıttır. `derived` türetilmiş kayıtları ifade eder. Geçmiş kayıtların kökeni korunur. Canlı V2 olayları aynı kaynağın başlangıçtan itibaren son görülen kayıtlarıyla sınırlıdır. Araştırma çıktıları alarm sayılmaz.
- Komuta Merkezi'nde Windows V2 kritik/yüksek ve açık olay sayıları seçili kökenle sorgulanır. Seçim yoksa oturum kaynağı, yoksa canlı kaynak geçmişi kullanılır. Sinyal ve olay listelerinde tüm kayıtları inceleme ve köken filtresi korunur. Genel V1 arşiv özetleri tüm kökenleri içerebilir.
- `/detections/signals` ve kimlik ayrıntısı sinyal ile gerekçeyi, `/incidents` ve kimlik üzerinden `timeline`, `evidence` ilişkili olay ve kanıt zincirini verir. Canlı alarm ve gölge gözlemi farklı koleksiyonlardadır. Alarm kesin saldırı hükmü vermez. UDP yönü ve SYN tekrarları hakkında belirsizlik gösterilir. PAR-009A kararları uygulanmadı.
- `/detections/detectors` yapılandırması iki sunucuda da yalnız yöneticiye açıktır. `canStart` rol bilgisidir. Ürün ayarı, uygun ve hazır bağdaştırıcı, Npcap, sensör bağımlılıkları, ağ yetki kararı, beyanlar ve tek kullanımlık onay sunucuda denetlenmeye devam eder. Yazma işlemlerinde Origin, oturum ve CSRF gereklidir. Otomatik başlatma kapalıdır.
- DEMO derlemesi yalnız 47633 numaralı loopback proxy ile çalışır. Proxy geçici profil kanıtını denetler. Sentetik cevaplar `AGNOBET_TEST_FIXTURE` taşır. Paket bu proxy'yi kullanmaz. DEMO kataloğu görünen sayıları aynı beş sinyal tanımından üretir.

## Ölçüm ve model

V3, izinli sekiz IDS dedektörü ve `ddos_relative_window` için son biten ya da seçilmiş raporu okur. Geçersiz dedektör 400, kayıt yoksa 404, eski şema 409, geçersiz ölçüm projeksiyonu 503 döner. Eski doğrulama görünümü V2 kalır. Ham satır, oturum ve ağ kimliği V3 projeksiyonuna alınmaz.

`rawCandidates`, `flaggedWindows`, `candidateEpisodes`, `alertsCreated`, `mergedSignals` ve `unassessedWindows` ayrı anlam taşır. `observedSeconds` güvenilir gözlem süresidir. `evaluableWindowSeconds` ve `qualityExcludedWindowSeconds` nominal sürelerdir. Belirsiz kapsamda gözlem ve epizot, eksik kararda alarm ve birleştirme null kalır. `assumed_benign` bağımsız etiket değildir. `confirmedFalseAlerts` ve saatlik oran null kalır.

Araştırma modeli `agnobet-research-model-preview-v1` ile deneysel durum, dosya doğrulaması, özellik eşliği, test PR-AUC, veri kabulü ve operasyonel engeli ayrı sunar. Eksik dosyanın metriği null kalır. Model aktivasyonu ve LLM analisti kapalıdır. Bu iki okuma yolu hiçbir modeli yükleyip üretim kararına bağlamaz.
