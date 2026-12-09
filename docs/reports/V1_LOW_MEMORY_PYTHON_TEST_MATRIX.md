# AğNöbet v1.0 — Phase 4M-B hedefli Python test matrisi

3 Aralık 2026 · **56 PASS, 0 FAIL, 0 SKIP**, üç dış servis kabul grubu **BLOCKED**. Parametreli parser testinin her girdisi ayrı pytest sonucu olarak sayıldı. Test ID’si, aşama durumu ve süre [koşum kanıtında](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/completed-result.json) kayıtlıdır.

## Parser · 20 PASS

[`test_ingest_normalize.py`](../../apps/ingest/tests/test_ingest_normalize.py) seçkisinde arşiv Suricata/Zeek kayıtlarının tür ve sayaç eşliği, SID `9000001`, ham satır digest’i, kaynak/run/PCAP kimliği, ICMP tip dönüşümü, ortak community ID, sentetik provenance ve şema roundtrip’i geçti. Yedi farklı hatalı kayıt girdisi reddedildi. Hatalı JSON, eksik isteğe bağlı alanlar, geçersiz UTC zaman girdisi, deterministik event ID ve aynı ham satır tekrarı için mevcut beklentiler karşılandı. Bu kayıtlar 36 paketlik parser fixture’a aittir. [Parser arşivi](../../apps/ingest/tests/data/golden/README.md)

## Detection · 14 PASS

İlk 11 satır [`test_detectors.py`](../../apps/detector/tests/test_detectors.py), son üç satır [`test_engine.py`](../../apps/detector/tests/test_engine.py) içindedir. Akış ve DNS girdileri bellekte oluşturulan sentetik şema nesneleridir.

| Test | Kural / sentetik girdi | Beklenen ve gerçekleşen |
| --- | --- | --- |
| `test_vertical_scan_detected` | `port_scan.vertical`, tek hedefte sentetik reddedilen akışlar | Eşik metriği ve 40 kanıtlı sinyal eşleşti. |
| `test_horizontal_scan_detected` | `port_scan.horizontal`, aynı portta farklı hedefli sentetik akışlar | Sinyal, hedef port ve yanıtsızlık oranı eşleşti. |
| `test_browsing_many_answered_connections_is_not_a_scan` | `port_scan.horizontal`, cevaplı normal akışlar | Sinyal yok. |
| `test_vertical_below_threshold_is_quiet` | `port_scan.vertical`, eşik altı port sayısı | Sinyal yok. |
| `test_scan_split_across_windows_is_not_merged` | `port_scan.vertical`, iki ayrı pencere | Pencereler tek sinyale birleştirilmedi. |
| `test_cross_engine_duplicates_are_merged_not_double_counted` | `port_scan.vertical`, iki motora ait aynı akış kimliği | 30 davranış denemesi, 60 kaynak kanıtı, iki sensör. |
| `test_dns_tunnel_detected` | `dns_tunneling.encoded_queries`, sentetik DNS testi | Sinyal, sorgu metriği ve destekleyici koşullar eşleşti. |
| `test_single_high_entropy_query_is_quiet` | DNS tünelleme, tek sentetik sorgu | Sinyal yok. |
| `test_ordinary_dns_is_quiet` | Normal sentetik DNS kayıtları | Sinyal yok. |
| `test_dga_like_burst_with_nxdomain` | `dga.dga_like_burst`, sentetik çeşitli alanlar ve NXDOMAIN | Beklenen kural, orta önem ve destekleyici NXDOMAIN koşulu eşleşti. |
| `test_few_dga_like_domains_are_quiet` | DGA, yetersiz alan çeşitliliği | Sinyal yok. |
| `test_lab_signals_are_marked_synthetic` | `port_scan.vertical` senaryo girdisi, lab origin | `lab_simulation` ve `is_synthetic=true`. |
| `test_every_signal_is_a_valid_contract` | `port_scan.vertical` örneği, DetectionSignal roundtrip | Şema 1.2 ve gerekli koşullar geçerli. |
| `test_contract_rejects_inconsistent_conditions` | Tespit sinyalinde tutarsız zorunlu koşul | Şema girdiyi reddetti. |

## Korelasyon ve idempotency · 16 PASS

[`test_core.py`](../../apps/correlator/tests/test_core.py) içindeki dokuz korelasyon testi sentetik sinyal, `Facts` ve üyelikler üzerinden eşleşen/uyumsuz hedef, kural zaman sırası, lab/real ve iki capture domain ayrımı, tek sinyalde vaka açılmaması, aynı çiftin işleme sırasından bağımsız vaka kararı ve ortak gözlemden çift puan verilmemesini doğruladı.

Yedi idempotency testinde detector duplicate girdisi, sıra dışı olaylar, sabit sinyal ID’si, checkpoint roundtrip, correlation fingerprint, sürümlü incident key ve duplicate sinyalin yalnız açık vakaya iliştirilmesi geçti. Bu kapsam bellekteki karar/yapı eşliğidir. [Detector engine](../../apps/detector/tests/test_engine.py) · [Correlator core](../../apps/correlator/tests/test_core.py)

## Güvenlik regresyonu · 6 PASS

Farklı config checkpoint’inin reddi, tamamlanmış run’a sonradan gelen olay, lab/replay pencere ayrımı, desteklenmeyen EVE olayının atlanması ve yetkili capture kökeninin sentetik etiketlenmemesi geçti. Altıncı test, QA alanındaki `test_archived_http_and_ids_alert_do_not_enter_behavior_detector` düğümüdür. Arşivdeki HTTP ve `IDS_ALERT` kayıtlarının her ikisi ayrıştırıldı. Detector’ın her ikisi için davranış görünümü boştu. Genel HTTP anomali tespiti veya incident kabulü verilmedi. [HTTP regresyonu](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/test_http_scope.py)

## Dış servis gerektiren kabul grupları

| Kapsam | Durum |
| --- | --- |
| Kalıcı observation/incident satırları, FK/evidence üyeliği ve DB yeniden başlatma | **BLOCKED — EXTERNAL SERVICE REQUIRED** · PostgreSQL ve migration fixture’ları çalıştırılmadı. |
| Gerçek Redis delivery, ACK/PEL/DLQ ve PostgreSQL kalıcılığıyla tekrar teslim | **BLOCKED — EXTERNAL SERVICE REQUIRED** · Stream integration fixture’ları çalıştırılmadı. |
| Gerçek Suricata/Zeek loglarının yeni üretimi ve uçtan uca SOC/Yörünge | **BLOCKED — EXTERNAL SERVICE REQUIRED** · Motorlar, lab API/UI, Golden replay ve Phase 4N kapsam dışı. |
