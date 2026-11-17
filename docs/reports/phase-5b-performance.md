# Phase 5B — Performans ölçümleri

17 Kasım 2026; [ham ölçümler](phase-5b-performance.json).
Windows 11 build 26300, AMD Ryzen 7 7735HS, 16 mantıksal CPU, Python 3.12.10.
PostgreSQL aynı geliştirme makinesindeki container'da; testler ayrı `*_test`
veritabanında, ayrı loopback Redis 16380 ve AOF `appendfsync always` ile çalıştı.
Gerçek mTLS, kısıtlı SQL rolü, onaylı sentetik golden Zeek fixture kullanıldı.
Gerçek arayüzden paket yakalanmadı.

| Ölçüm | Örnek | p50 | p95 |
|---|---:|---:|---:|
| Strict batch JSON/şema doğrulama | 200 | 1,326 ms | 1,944 ms |
| mTLS üzerinden kalıcı PostgreSQL kabulü | 20 | 53,478 ms | 66,689 ms |
| mTLS heartbeat | 5 | 30,572 ms | 34,361 ms |

Enrollment 57,808 ms sürdü. Her batch 11 olay içerdi; 20 batch / 220 olay
kalıcı kabul edildi. Kuyruk ve PostgreSQL işleme birlikte 4,030 saniye,
54,59 olay/saniye ölçüldü. Bu, bağımsız SQL insert benchmark'ı değildir.
İzole Redis process restart ve yeniden hazır olma 979,327 ms sürdü.
AOF kuyruğu korundu; 220/220 olay, 20/20 processed receipt, sıfır duplicate
ve sentetik provenance kontrolü dahil 9/9 kontrol geçti.

Sınırlı koşu 70,988 saniye, aralıklı yük bölümü 60,887 saniyeydi. Python CPU
süresi 1,984 saniye; tepe working set 191.401.984 byte (yaklaşık 182,54 MiB).
Bu süreç sürücü, kontrol uygulaması, kriptografi ve relay'i birlikte içerir;
yalnız gateway veya container CPU/RSS ölçümü olarak yorumlanmamalıdır.

[Gerçek Chrome ölçümleri](phase-5b-browser-qa.json): Chrome 157.0.8103.79,
sensör detayının hazır olması 493 ms, browser heap 35,92 MiB. 8.791 ms'lik
görsel audit süresi ölçüldü. Bunlar tek yerel koşunun değerleridir;
Lighthouse/Core Web Vitals veya farklı cihazlar için garanti değildir.

## Sonuç ve sınırlar

PASS: kalıcı kabul, idempotency, sınırlı yükte kayıpsız işleme ve gerçek izole
Redis restart. NOT TESTED: uzun süreli production soak, bağımsız saf DB yazma
hızı, container CPU tepe değerleri, PG server crash/power-loss/HA, WAN gecikmesi
ve production PKI kapasitesi. Ortak developer PostgreSQL durdurulmadı.
5 heartbeat örneğinin p95'i kapasite kararı için yeterli değildir.
Bu sayılar laboratuvar ölçümüdür; üretim kapasitesi iddiası yoktur.

Tekrar üretim: korumalı lab profili, ayrı SQL/Redis kaynakları ve mevcut onaylı
fixture hazırlandıktan sonra `uv run python -m scripts.phase5b_lab_audit`.
Komut yeni sentetik lab kayıtları üretir; development verisini temizlemez.
Kimlik dosyaları, özel anahtarlar ve parolalar rapora eklenmez.
