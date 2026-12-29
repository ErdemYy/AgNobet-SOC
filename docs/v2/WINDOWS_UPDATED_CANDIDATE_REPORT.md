# Güncel Windows Adayı · LATENCY-RC1

22 Aralık 2026. Uygulama kaynağı `e957a4a`. Sonraki commit'ler `deploy/` ve `apps/` altında hiçbir şey değiştirmez.

**Sonuç:** Paket hazır ve paketten çıkarılmış uygulama üzerinde duman testinden geçti. Fiziksel yakalama, laboratuvar koşusu veya saldırı trafiği yapılmadı. Bu belge `PRODUCTION_READY` kararı değildir.

## Paket

| Alan | Değer |
|---|---|
| Yol | `%USERPROFILE%\Documents\AgNobet-kits\LATENCY-RC1\delivery\Agnobet-LATENCY-RC1-Windows.zip` |
| SHA-256 | `9504330864b9c6d3e63f85c83a7f1e7cd258dafd5a05fac500c46d072b5a8b62` |
| Boyut | 106.936.352 bayt, manifestte 3.487 dosya |
| Manifest SHA-256 | `ec2a49913b026e93fbb85d2997bbddd75c4148f1d1c6daea8563664b1e0b9c10` |

`SHA256SUMS.txt` ve manifest `delivery` klasöründedir.

## Bütünlük

- Arşivdeki ve çıkarılmış klasördeki 3.487 dosyanın tamamı manifestle eşleşti; fazla dosya yok.
- Paketteki çalışma zamanı modülleri depodakilerle aynı.
- SEAL-V2'den farklar: `lab_timing.py`, `live_alerts.py`, `live_ids.py` (gecikme damgaları) ve yeni web derlemesi.
- İki model paketi uygulama içinde `verified` döndü. Modeller etkin değil.
- Ön kayıt: `final-2`, `dec47a54…f60df4a9`, `sealed: true`.
- SEAL-V2 ve daha eski teslim paketleri ile Faz 1 ve A2 profilleri bu testlerden önce ve sonra aynı özetlere sahip.

## Duman testi

[Kanıt](../evidence/release-candidate/latency-rc1-smoke.json)

| Kontrol | Sonuç |
|---|---|
| Standalone frontend ve Windows backend | Açıldı, dış istek 0 |
| Yönetici oturumu | Giriş, REST ve SSE çalıştı |
| Analist oturumu | Giriş, alarm REST'i ve SSE çalıştı |
| Analistin yönetici işlemleri | Kullanıcı listesi, fiziksel ayar, lab durdurma, kapatma: hepsi 403 |
| SSE | İki rolde de ikişer `snapshot` olayı |
| Bilinmeyen görünüm | 400 |
| Yakalama | `idle`; fiziksel yakalama ve otomatik başlatma kapalı |
| Yetki ayrımı | Ürün Python süreci yüksek; web sunucusu, sürücü ve tarayıcı orta bütünlükte |
| Kapanış | 204; ürün ve sürücü çıkış kodu 0 |

Gecikme damgaları aynı paket üzerinde sentetik alarmla görüldü: [LATENCY_VALIDATION_REPORT.md](LATENCY_VALIDATION_REPORT.md).

## Sınırlar

- Yeni paketle gerçek yakalama yapılmadı. Önceki gerçek normal trafik koşuları PHASE1-FIX ve SEAL-V2 paketleriyledir.
- Paket imzalı değil; bütünlük yalnız SHA-256 ile denetlenir.
- Duman testi başsız Chromium ile yapıldı; görsel kabul yapılmadı.
