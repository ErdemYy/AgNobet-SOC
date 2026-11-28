# Phase 5C — Performans ve kapasite

18 Kasım 2026; [ham ölçüm](phase-5c-performance.json). Windows 11 build 26300,
AMD Ryzen 7 7735HS (8 core/16 logical), Python 3.12.10. PostgreSQL yerel Docker,
ayrı Phase 5C DB; Redis yalnız 17380, ayrı volume, AOF `appendfsync always`.
Sürücü `scripts.phase5c_lab_audit`; yeni sentetik PCAP ve golden Zeek kaynakları.
Mevcut gerçek PCAP'ler veya eski sentetik kanıtlar yeniden üretilmedi.

| Ölçüm | Örnek | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|
| Standalone batch JSON/model decode | 200 | 1,519 | 1,949 | 2,059 |
| Gerçek mTLS kalıcı kabul | 20 | 52,505 | 95,741 | 132,303 |
| Gerçek mTLS heartbeat | 5 | 25,868 | 66,926 | 66,926 |

Standalone decode `decode_batch` varsayılan modudur; controlled admission'ın
strict context/scope/SQL kontrollerinin tamamını ölçmez. Kalıcı kabul ölçümü
bunları gerçek TLS/transaction yolunda içerir. Her batch 11 olay; 20 ayrı run,
220 olay, 20 processed receipt. Aynı payload'ın bir ek replay isteği duplicate
mantıksal kayıt oluşturmadı. Bu normal profilde 0 reject; kota/backpressure
retleri ayrı fonksiyonel testlerde sınanır, performans oranı olarak karıştırılmaz.

Redis restart + yeniden ping 871,855 ms; restart öncesi 11 PEL kaydı sonrasında
korundu. Relay + persister + reconciliation 6,324 s, 34,79 olay/s ölçüldü.
Sürücü toplamı 14,298 s; CPU süresi 2,641 s; tepe working set 191.193.088 byte.
DB fiziksel boyut artışı 712.704 byte. Bunlar yalnız worker veya container
CPU/RSS değerleri değildir. Diğer doğrulama süreçleri de aynı host'ta çalıştı;
izole veriler host kaynaklarının fiziksel olarak ayrıldığı anlamına gelmez.

[Ayrı PostgreSQL process crash](phase-5c-postgres-crash.json): yeni bağımsız
container'da SIGKILL sonrası commit edilmiş 1 probe kaydı korundu, uncommitted
kayıt 0; yeniden doğrulanan erişim 8.124,797 ms. Bu application-wide RTO değildir.
[Gerçek OS worker crash](phase-5c-worker-crash.json): hard exit 23 sonrası yeni
worker process 1 pending kaydı tamamladı; 220 → 220 mantıksal gözlem, 0 duplicate.
İlk benchmark'taki consumer nesnesi kurtarmasıyla ayrı kanıttır.

## Hesaplanan sınırlar ve ölçülmeyenler

Bu fixture için 11 olay × 30 batch/dk = 330 olay/dk/sensör admission kotasıdır;
ölçülmüş sürekli kapasite değildir. 100 kayıt üst sınırı teorik 3.000 olay/dk
verebilir ancak 128 KiB, pending/storage/run kotaları ayrıca sınırlar. Worker
34,79 olay/s sonucu arka arkaya boşaltılan küçük kuyruğa aittir; production
sensör sayısı veya saatlik SLA hesabına dönüştürülmez.

Saf DB transaction latency, bağımsız queue-lag dağılımı, DB gecikmeli yük profili,
container CPU/RSS, uzun soak, WAN, HA, güç kaybı ve gerçek üretim kapasitesi
**NOT TESTED**. Küçük heartbeat örneğinin p95/p99'u kuyruk kuyruğu tahmini için
yetersizdir. Phase 5B koşulları ve örnekleme farklıdır; üstünlük iddiası yoktur.
