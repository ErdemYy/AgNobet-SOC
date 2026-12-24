# PAR-001 · Tespit motoru denetimi

20 Aralık 2026 · Kod tabanı `5af8396899f480537855628c73bf5452406bc22d`. Dosya yolları depo köküne göredir. Bu sayfada **W** kısaltması `deploy/professional-live/`, **D** ise `apps/detector/src/agnobet_detector/` dizinini gösterir. Test komutları ve yeni ölçümler [protokolde](BENCHMARK_PROTOCOL.md).

**Sonuç.** Ana motorda altı dedektörün yedi kuralı kayıtlı sentetik koşuda tekrar üretildi. Windows paket başlığı hattında sekiz kural canlı alarm adayı. Fiziksel ağdaki kanıt yakalama, iptal ve normal kullanım gözlemiyle sınırlı. İncelenen kayıtlarda etiketli fiziksel saldırıyla doğrulanmış bir kural yok. Süreçlerin bu bilgisayarda şu anda çalışıp çalışmadığı sorgulanmadı.

## Ana backend

| Bileşen ve kaynak | Davranış | Kanıt ve sınır |
|---|---|---|
| `apps/ingest/src/agnobet_ingest/engines.py`, `normalize.py` | Çevrimdışı PCAP motorları ağsız konteynerlerde çalışır. Normalleştirici yalnız offline köken kabul eder, satır ve PCAP özeti ile motor sürümünü taşır. | `apps/ingest/tests/test_ingest_normalize.py` ve `apps/ingest/tests/data/golden/README.md`. Bu fazda motor çıktıları okundu. Desteklenmeyen files ve packet_filter satırları atlama sayacında. |
| `apps/ingest/src/agnobet_ingest/sensor_inbox.py`, `sensor_delivery.py` | Kontrollü laboratuvarda PostgreSQL alındısı, kota ve tekillik denetimi ardından Redis'e teslim. Gerçek canlı köken bu girişten kabul edilmiyor. | `accept_batch`, `controlled_laboratory_application`. Kod incelemesi. Canlı sensör bağlantısı kanıtlanmadı. |
| D `worker.py`, `engine.py`, `replay.py`, `store.py` | Çevrimdışı akış iletisi tetikleyici. Kalıcı koşu tek seferde değerlendirilir. Varsayılan 300 sn hareketsizlik sonrası kısmi kayıt riski var. Canlı motor sensör başına olay zamanı kullanır. Durum ve sinyal işlemi ACK'den önce gelir. | `apps/detector/tests/test_engine.py` sıra, geç kayıt, checkpoint ve köken testleri geçti. Veritabanı işlemi ve yeniden başlatma bu fazda uçtan uca sınanmadı. |
| D `observations.py` ve `detectors/` | Akış anahtarı Community ID ve saniye, yoksa taşıma, uçlar, portlar ve saniye. Zeek REJ/S0 başarısız kabul edilir. Yalnız Suricata kaydında yanıtsızlık kullanılabilir. | `apps/detector/tests/test_detectors.py` motorlar arası çift sayımı sınar. Farklı saatler veya aynı saniyedeki yeniden kullanılan akışlar için eşleme belirsizliği sürer. |
| `apps/correlator/config/correlation.toml`, `apps/correlator/src/agnobet_correlator/rules.py` ve `scoring.py` | Sekiz ilişki arasında keşif→SSH, SSH→beacon, DNS→yükleme, DGA→beacon ve IOC desteği bulunur. Şüpheli davranışlar arasında zaman ve varlık bağı aranır. Ortak adres listesi varsayılan boş. Puan olasılık değildir. | `apps/correlator/tests/test_core.py` aynı akışa ikinci bağımsız kanıt puanı verilmediğini ve tek davranışın IOC ile tek başına vaka açmadığını sınar. NAT listesi sahaya göre doldurulmalı. |
| `apps/intel/src/agnobet_intel/matcher.py`, `signals.py` ve `apps/intel/config/intel.toml` | IP/CIDR, DNS sorgusu, HTTP host/URL ve TLS SNI eşleşmeleri. Suricata DNS cevapları istemci sayılmaz. Feodo, ThreatFox ve OTX kaynakları tanımlı. KEV güvenlik açığı kataloğu. | `apps/intel/tests/test_unit.py` yapılandırma ve sahte sağlayıcı testleri geçti. Aktif IOC, tazelik, PostgreSQL eşleşmesi ve sağlayıcı erişimi ölçülmedi. Paylaşılan altyapı yanlış ilişkilendirme yaratabilir. |

### Altı dedektörün regresyonu

Kaynaklar D `detectors/__init__.py`, aşağıdaki modüller ve `apps/detector/config/detectors.toml` (2026.11.1). Pozitif ve negatif birimler `apps/detector/tests/test_detectors.py` içinde. `research/detection/tests/test_research.py`, `test_scenarios_and_redelivery_keep_same_signals` ile kayıtlı 837 olayı tekrar oynattı.

| Modül | Kural ve karar dayanağı | Bu tekrar |
|---|---|---|
| `port_scan.py` | 60 sn, ≥25 port veya ≥20 hedef, başarısız payı ≥0,60 | vertical 1, horizontal 1 |
| `ssh_bruteforce.py` | 300 sn, ≥10 çıkarımsal hata veya sonuç bilinmiyorsa ≥20 oturum | connection_burst 1. Başarısız parola kanıtı yok. |
| `beaconing.py` | 3.600 sn, ≥8 bağlantı, düzenlilik, aralık ve boyut değişkenliği | periodic 1, düzensiz kontrol sessiz |
| `dns_tunneling.py` | 300 sn içinde ≥30 sorgu, alt ad çeşitliliği, uzunluk, entropi, tip ve NXDOMAIN göstergelerinden en az üçü | encoded_queries 1 |
| `dga.py` | 600 sn, ≥10 şüpheli alan, etiket özellikleri ve NXDOMAIN desteği | dga_like_burst 1 |
| `outbound_transfer.py` | 3.600 sn, ≥10 MiB ve yükleme oranı ≥10. Geçmiş z ve yeni hedef destekleyici. | unusual_upload 1, büyük indirme sessiz |

Hiçbir negatif kontrol kaynağı sinyal üretmedi. Etiketler D `scenario.py` ve `apps/detector/tests/test_scenario_engines.py` içindeki sabit senaryolardan gelir. Yeniden teslimde 837 tekrar ayıklandı. Bu kadar az senaryo saha hassasiyeti tahmini için yetersiz.

## Windows'ta üç ayrı yol

1. **Başlık hattı.** W `server.py` içindeki `LabServer`, `Capture.ids_sink` alanını alarm motoruna bağlar. W `capture.py` içindeki `consume` ve `observe`, `live_ids.py` içindeki sekiz sınıfı besler. `live_alerts.py` içindeki `ingest` kaynak, kanıt özeti, `liveAlert`, kalite, bekleme süresi ve hız sınırına bakar. `lab_simulation` reddedilir. `offline_replay` ve `lab_live` ayrı tutulur. `test_live_ids.py` ve `test_distributed_flood.py` bu ayrım ve davranışlar için çevrimdışı kanıt sağlar.
2. **Kayıtlı SOC.** W `soc_engine.py` içindeki `_parse_run_events`, `_run_detectors` ve `_correlate_incidents` bağımsız uygulamadır. Dikey taramada aynı çiftte 15 ayrı port yeterli, reddedilme zorunlu değil. Yatayda 300 sn ve daha geniş başarısız durum kümesi var. Ana dedektörde iki yön için 60 sn ve başarısızlık koşulu var. Windows DNS ve DGA kuralları farklı. EVE alarmı `ids_signature` olarak korunur. Ana normalleştirici `ids_alert` olayı üretir, davranış motorunda otomatik imza sinyaline dönüşmez. Kanıt W `test_threat_detection_phase5a.py`, `test_threat_detection_phase5b.py`, `docs/evidence/threat-detection-phase5b/soc-fixture-after-5b.json` ve yeni 24 olaylık tekrar.
3. **PCAP motorları.** W `capture_pipeline.py`, `capture_service.py` ve `ids_engines.py` kapatılmış parçayı analiz eder. `native_suricata.py` ve `wsl_zeek.py` offline yürütücülerdir. `LAB_LIVE_PUBLISH_ENABLED` ve `soc_engine.LAB_LIVE_RUNS_ENABLED` kaynakta kapalı. `capture.py` fiziksel adaptörde spool'u reddeder. Sürekli fiziksel Suricata/Zeek beslemesi gösterilmedi.

### Alarm adayı ile doğrulama arasındaki fark

W `live_ids.py` içindeki `DETECTORS` ve `LiveIdsPipeline` güncel karar kaynağıdır. Aşağıdaki süreler `docs/evidence/attack-lab/ATTACK_LAB_RESULTS_2026-12-14.md` içindeki eski izole loopback koşusundan gelir. Başlangıçtan sinyal penceresinin kapanmasına kadar ölçülmüştür. Bu fazda tekrar çalıştırılmadı.

| live_candidate, liveAlert açık | Windows gözlemi | Lab süresi |
|---|---|---:|
| portscan_behavior | 10 sn, 5 sn ek bekleme, ≥20 port/hedef ve düşük veri taşıma payı | 8,2 sn |
| auth_abuse_rate | 60 sn içinde ≥10 bağlantı veya görünür ≥5 FTP 530 | 49,0 sn |
| dns_anomaly | UDP/53, kodlanmış adlar veya NXDOMAIN kümeleri | 18,5 sn |
| beacon_periodicity | ≥8 başlangıç, 10–3.600 sn ortalama, CV ≤0,10 | 84,0 sn |
| outbound_volume | 60 sn, ≥8 MiB, oran ≥20 | 11,7 sn |
| single_source_flood | 10 sn, ≥2.000 paket ve ≥100 yeni TCP bağlantısı | 13,1 sn |
| udp_icmp_flood | 30 sn geçmiş, yanıt payı ve hız. Tarihsel pozitif UDP içindir. | 41,3 sn |
| distributed_flood | 10 sn, ≥20 görünür kaynak, ≥3.000 istenmemiş paket, yoğunlaşma ve pay sınırları | 11,5 sn |

**Tutarsızlık.** W `live_ids.py` içinde UDP/ICMP açıklaması ve `metrics.shadowOnly` eski gölge durumunu taşıyor. W `live_alerts.py` kararında bu alan okunmuyor. `test_threat_detection_phase5a.py::test_acceptance_matrix_is_unchanged` sekiz adayı doğruluyor. `docs/reports/AGNOBET_THREAT_DETECTION_PHASE5B_TR.md` önceki durumu anlatıyor. Hiçbirinde `liveVerified=true` yok. Açıklama ve davranışın uyumlandırılması entegrasyona bırakıldı.

**Gölge ve modeller.** W `server.py` CICIDS özeti varsa akış özelliklerini açıyor. W `capture.py` bu durumda `ddos_relative_window.py` üzerinden beş saniyelik hedef pencerelerini besliyor. Bu istatistiksel kural `shadow_ready` ve alarm sayacı sıfır. PortScan modeli `research_only`, CTU-13 ve iki canlı IDS motoru `blocked`. Model kapıları ve Windows etiket farkları [mimari belgede](HYBRID_AI_ARCHITECTURE.md).

## Fiziksel kanıt, kayıp ve yanlış pozitifler

- `docs/evidence/phase4k-live-network/physical-live-acceptance-20261213.json` kullanıcı başlatmalı 3.263 paket, yetki iptali sonrası sıfır dumpcap süreci ve profil düzeltmesini belgeliyor. `docs/reports/AGNOBET_PHASE4K_PHYSICAL_COMPLETION_TR.md` içindeki eski sınırlama metni ile son kabul kaydı ayrılmalı.
- `docs/reports/AGNOBET_PHASE4C_LIVE_LAB_ACCEPTANCE_TR.md` 5–6. bölümlerinde 227 paketlik izole parçayı Suricata 8.0.8 0,357 sn'de, Zeek 9.0.2 3,50 sn'de işlemiş. EVE'de 106 kayıt ve sıfır alarm. İki davranış sinyali ayrı olaylara gitmiş. `docs/reports/AGNOBET_PHASE4D_IDS_HARDENING_TR.md` ve `docs/evidence/phase4d-suricata-candidate/rev2-results.jsonl` sonraki imza adayını yalnız offline doğruluyor.
- Saldırı laboratuvarı raporunda UDP senaryosunda 175.880 üretilen UDP paketi, 145.101 toplam yakalanan paket ve yaklaşık 5.700 paket/sn işleme kapasitesi kayıtlı. Fark kayıp belirtisi. Sayaçların yönü ve paket kümesi eşlenmediği için kesin sürücü kayıp oranı hesaplanamaz. W `capture.py` içindeki 15.000 paket/sn sınırı koruma amaçlı. `live_ids.py` kapasite, zaman gerilemesi ve eksik başlıkları ölçer. Sürücü öncesi kaybı ölçmez.
- D `engine.py` ve `apps/detector/config/detectors.toml` canlıda pencere sonuna ek 120 sn olay zamanı toleransı ve 30 sn sessizlikte boşaltma içerir. W `live_ids.py` pencereleri paketle veya `finish` ile kapatır. Sessiz kuyruk, kayıt tamamlama, motor çalışması ve SOC yazımı ayrı gecikmelerdir.
- `docs/evidence/realtime-ids/offline-evaluation.json` taramada 3/3 epizot, yedi negatif kayıtta sıfır yanlış alarm bildiriyor. Beacon için 35,106 host-saatte 630 periyodik sinyal ve sıfır C2 eşleşmesi var. Düzenli güncelleme, izleme ve telemetri trafiği başlıca karıştırıcılardır. Gözlenen periyodiklik botnet tanısı vermez.
- `docs/evidence/live-ids-next-acceptance/wifi-30min-ledger.anonymised.json`, `docs/reports/AGNOBET_DDOS_FALSE_POSITIVE_ANALYSIS_TR.md` ve [yeni hesap](BENCHMARK_PROTOCOL.md) dört DDoS adayı ile iki beacon penceresi gösteriyor. En yoğun dört pencere DDoS adayı. V1 defteri protokol, skor ve kaynak bileşimini saklamadığı için kesin neden bilinmiyor. W `live_measurement.py` içindeki rapor ve toplulaştırma farklı paydalar kullanabiliyor. Bu bulgu saha kabulünü etkiler.
