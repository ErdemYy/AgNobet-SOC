# Canlı Özellik Sözleşmesi · DETECT-01B

21 Aralık 2026. Bu belgede yalnız canlı sensörün **bugün gerçekten ürettiği** özellikler yer alır. Bir modelin canlıya taşınabilmesi için eğitim verisinin aynı kod yolundan, aynı birimle ve aynı sınırlarla üretilmiş olması gerekir. Zeek `conn`, CICFlowMeter ve yayıncı CSV özellikleri canlıda yoktur. Bu özelliklerle eğitilmiş bir model canlı sözleşmeye uymaz (`model_lab.ML_BLOCKERS` → `live_feature_schema_mismatch`).

> **22 Aralık 2026:** Araştırma şeması `agnobet-live-window-v1` eklendi (yerel cihaz × 10 sn, 37 özellik). Canlı okuyucuyla aynı kodu kullanır, ürüne bağlı değildir. [AI_01_FEATURE_PIPELINE_REPORT.md](AI_01_FEATURE_PIPELINE_REPORT.md) · [AI_01_DATA_REQUIREMENTS.md](AI_01_DATA_REQUIREMENTS.md)

## 1. Sensörün ürettiği üç katman

| Katman | Şema | Birim | Kod | Canlıda | Not |
|---|---|---|---|---|---|
| Kural metrikleri | `live_ids` sinyal `metrics` | 10 sn pencere ve (kaynak, hedef) | `deploy/professional-live/live_ids.py` | Evet | Yalnız eşik aşıldığında yayılır. Eşik altı pencereler kayıt olarak kalmaz. |
| Akış özellikleri | `agnobet-pcap-flow-v1` | çift yönlü akış | `deploy/professional-live/pcap_features.py`, `FlowExtractor` (`capture.py:911`) | Evet, `flow_features` açıkken | Çevrimdışı PCAP ile aynı kod yolu |
| Hedef pencere | `agnobet-target-window-v1` ve `-relative-v1` | 5 sn ve hedef | `ddos_relative_window.py`, `DdosShadowDetector` (`capture.py:631`) | Evet, yalnız gölge | `liveAlert: false` |

## 2. `agnobet-pcap-flow-v1` (16 özellik)

`transport`, `destination_port_class`, `duration_us`, `forward_packets`, `reverse_packets`, `forward_ip_bytes`, `reverse_ip_bytes`, `min_ip_packet_bytes`, `max_ip_packet_bytes`, `mean_ip_packet_bytes`, `packets_per_second`, `ip_bytes_per_second`, `syn_packets`, `fin_packets`, `rst_packets`, `ack_packets`.

**Sınırlar:**

- snaplen 128 B, yalnız başlık
- `FLOW_TTL`, `MAX_FLOWS`, `MAX_SECONDS` sınırları `capture.py` içinde tanımlı
- ICMP akış olarak modellenmez
- adres değil, HMAC'li yerel kimlik kullanılır

## 3. `agnobet-target-window-v1` (5 sn)

Alanlar:

- `start_utc`, `packets`, `packets_per_second`
- `monitored_destination_fraction`
- `protocol_packets` (TCP/UDP/ICMP)
- `incomplete_transport_headers`
- `distinct_inbound_tuples`
- `visibly_distinct_sources`
- `source_limit_hit`, `flow_limit_hit`

Göreli şema (`RELATIVE_FEATURES`, 11 özellik):

- `log_pps_ratio`, `pps_over_baseline`, `pps_over_p90`
- `log_tuples_ratio`, `tuples_over_baseline`
- `tcp_share`, `udp_share`, `icmp_share`
- `proto_l1_drift`
- `monitored_destination_fraction`
- `packets_per_flow`

12 pencere ısınma gerekir.

## 4. Gölge incelemenin önerdiği ek özellikler (yalnız araştırma)

Bu özellikler `research/detection/flood_shadow.py` içinde, 10 sn V1 penceresiyle hizalı olarak ölçülür. Canlı sensörde **yoktur**. Canlıya eklenmeleri ayrı bir onay ve kabul testi gerektirir.

| Özellik | Tanım | Gerekçe |
|---|---|---|
| `syn_raw` | ACK'siz SYN paket sayısı, tekrarlar dahil | V1'in saydığı değer |
| `syn_unique` | Benzersiz (kaynak, kaynak port, hedef port) SYN denemesi | Yeniden gönderim ile yeni bağlantıyı ayırır (politika 3) |
| `syn_answered` | Hedefin SYN-ACK ile yanıtladığı benzersiz deneme | Flash crowd ile flood'u ayırır |
| `udp_prior` / `udp_unmatched` | Hedefin aynı (eş, port, port) üçlüsüne daha önce gönderdiği UDP'ye karşılık gelen ve gelmeyen paketler | Port düzeyinde istek eşleme (politika 1) |
| `visible_sources` | Görünen kaynak adres sayısı | Bağımsız gönderici kanıtı **değildir** |
| `coverage`, `attribution`, `health` | Kökenden gelen beyanlar | Trafikten türetilemez |
| `partial_window`, `quality` | Pencere kayıt aralığının dışına taşıyor mu; eksik başlık, zaman geri gidişi, kapasite | Kanıt yetersizliği (politika 5) |

## 5. Düşük hızlı uygulama DoS için gereken telemetri (politika 7)

Slowloris ve Slow POST gibi saldırılar paket hızı üretmez. Başlık düzeyindeki bir sensör bunları yalnız dolaylı olarak görebilir:

| Gözlem | Kaynak | Bugün |
|---|---|---|
| Aynı hedefe eşzamanlı açık TCP bağlantı sayısı ve yaşları | Akış durumu | Kısmen. `FlowExtractor` akış süresi verir, eşzamanlılık sayısı yok. |
| Bağlantı başına çok düşük bayt hızı ve uzun süre | `ip_bytes_per_second`, `duration_us` | Var, ama tek akış için. Hedef düzeyinde dağılım yok. |
| Tamamlanmamış HTTP istekleri, başlık zaman aşımı | Uygulama günlüğü veya proxy | **Yok.** Başlık düzeyinde görülemez. |
| Sunucu işçi doluluğu, kuyruk, 408/503 oranı | Web sunucusu telemetrisi | **Yok** |
| TLS el sıkışma süresi | Uygulama ya da TLS sonlandırıcı | **Yok** |

**Sonuç:** Düşük hızlı DoS yalnız ağ başlıklarından güvenilir biçimde tespit edilemez. Hedef uygulamanın veya ters proxy'nin telemetrisi olmadan bu sınıf "kapsam dışı" olarak raporlanmalıdır. Araştırma göstergesi olarak hedef başına eşzamanlı uzun ömürlü düşük hızlı bağlantı sayısı önerilir. Etiketli veri olmadan eşik önerilmez.

## 6. Uyumluluk kuralları

1. Eğitim özelliği, canlıdaki aynı fonksiyonla üretilmelidir. Örnek: `extract_stream` ile PCAP ve `FlowExtractor` ile dumpcap aynı kodu kullanır. `verify_pcap_features.py` eşliği doğrular.
2. Snaplen, pencere uzunluğu ve durum sınırları eğitimde de canlıdaki değerde tutulur.
3. Adres, host adı, zaman damgası ve günün saati özellik olamaz. Bunlar etiket sızıntısı yaratır.
4. Ham `.deflate` ve `.pcap` kayıtlarından özellik çıkarımı `research/detection/deflate_pcap.py` ile akış hâlinde yapılır, diske açılmaz.
