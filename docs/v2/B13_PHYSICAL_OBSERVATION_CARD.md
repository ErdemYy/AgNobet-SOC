# B13 Fiziksel Gözlem Kartı

23 Aralık 2026 · **Durum: NOT_STARTED.** Bu kart izin değildir. Gözlem ayrı ve yazılı kullanıcı onayı ister.

**Soru:** Son paket yoğun gerçek trafikte sensörü hâlâ yanlışlıkla "Kullanılamıyor" gösteriyor mu?

LIVE-03'te 295 saniyede dört okuma hatası görüldü. Olası neden, paket zamanının okuma anından birkaç milisaniye ileride olmasıydı. Düzeltme yalnız kurgulanmış veriyle ve loopback'te sınandı ([rapor](SENSOR_RELIABILITY_REPORT.md)).

## Koşullar

- Kullanıcının kendi ağı veya yazılı izni; yalnız bu bilgisayarın trafiği; tek oturum, 5 dakika.
- Son doğrulanan paket (bugün 2.0.0-rc.5; SHA-256 sürüm notlarında), yeni ve boş profil. Boş RAM ≥6 GiB, disk ≥10 GiB.
- Ayarı, onay kutularını ve başlatmayı kullanıcı kendisi yapar. Gölge analiz kapalı kalır.
- Trafik normal kullanımdır (büyük bir dosya indirme veya video). Üreteç, tarama veya saldırı yok.

## Okunacaklar

Her 10 saniyede `GET /api/v1/live/snapshot?view=runtime-v2`:

| Alan | Beklenen | Anlamı |
|---|---|---|
| `qualityDiagnostics.failures` | 0 | Artarsa `failureReasons` nedeni söyler |
| `qualityDiagnostics.clockAhead` (`readings`, `maxMs`) | `maxMs` küçük (LIVE-04A tahmini: birkaç ms) | `readings` 0'dan büyük ve hata 0 ise neden doğrulanır |
| `quality.health` | Kesintisiz | "Kullanılamıyor" görülürse saati ve süresi yazılır |
| Çekirdek kaybı | `null` olabilir | Ölçülemeyen kayıp 0 yazılmaz |

## Karar

| Gözlem | Sonuç |
|---|---|
| Hata 0, `clockAhead.readings` > 0, işlenen paket ≥100.000 | `B13_PHYSICAL=PASS` |
| Hata 0, `clockAhead.readings` = 0 | Neden doğrulanmadı; `PARTIAL` |
| Hata > 0 | `FAIL`; `failureReasons` ile yeni inceleme |
| Trafik az (<100.000 paket) | `INCONCLUSIVE`; LIVE-03 yükü 207.898 paketti |

100.000 sınırı bir çalışma önerisidir; gözlemden önce kullanıcı onaylar.

Rapora yalnız sayılar girer: adres, ağ adı, MAC ve ham paket girmez.

**İstenirse aynı oturumda B14:** yoğun TCP 53 alarmı yeniden çıkarsa, hangi uygulamanın o anda çalıştığını kullanıcı not eder. Eşik değiştirilmez.
