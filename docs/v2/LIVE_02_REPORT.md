# LIVE-02 · Windows telemetri doğrulaması

21 Aralık 2026 · `integration/v2` · Başlangıç `e1715db0745944ed1ac41faf079d96bd0a734e4e` · Paket kaynak commit'i `47c9b1e522efe73650bf0b7117eb6c3ff29fd7c1`. Belge teslim SHA'sı için `git log -1 --diff-filter=A --format=%H -- docs/v2/LIVE_02_REPORT.md` kullanılır.

**Sonuç.** Grafik saat hatası çevrimdışı ve paket arayüzünde düzeltildi. Fiziksel kayıp sayaçları desteklenmiyor. [LIVE-01R2](LIVE_01R2_CAPTURE_REPORT.md) kanıtları korundu. Bu adayda yeni fiziksel gözlem, saldırı, model eğitimi, aktivasyon veya otomatik müdahale yapılmadı. Güvenlik ayarları, karar eşikleri ve alarm politikaları değişmedi.

## Değişiklikler

- [Zaman ve kalite raporu](TELEMETRY_RELIABILITY_REPORT.md) ilk denemenin erken kapanışını, monoton saat hatasını, UTC paket zamanını ve arayüz kanıtlarını açıklar. Windows `capture.py` ve `live_network.py` yeni alanları aynı kilitli okumadan üretir. V1 değişmedi.
- [Ölçülebilirlik](PACKET_LOSS_CAPABILITY_REPORT.md) kayıt, işlenen paket, uygulama kapasitesi ve bilinmeyen fiziksel kaybı ayırır. Web istemcisi iki grafikte boşlukları korur, sensör panelinde desteklenmeyen alanları ve örnek kalitesini ayırır.
- [DETECT-01](DETECT_01_TEST_PLAN.md) için ilk adım PAR-009A DoS/DDoS kayıtlarının etiket ve yön kapsamını incelemektir. İzole lab ayrı izin gerektirir. Fiziksel görünürlük saldırı doğruluğu sağlamaz.

## Regresyonlar

| Kontrol | Sonuç |
|---|---|
| TypeScript, ESLint, production build | Geçti. Windows standalone, Next.js 16.4.6, DEMO kapalı |
| Vitest | 56 dosyada 783 geçti |
| Windows backend | 747 geçti, 19 atlandı, 1 kapsam dışı. Ağ trafiği gönderen DNS lab testi seçilmedi |
| Araştırma ve fixture araçları | 107 geçti. V1/V2, HTTP/SSE, iki rol, iptal, kaynak ayrımı, kalite, PAR-009A çevrimdışı kontrolleri dahil |
| Kontrast, kod haritası ve Git | Kontrast betiği, graphify update ve git diff --check geçti |
| Paket | İki ayrı geçici profilde boşta açılış, admin girişi, HTTP, SSE, üç boyutta test görünümü ve 204 kapanış geçti. İki çıkış kodu da 0 |
| Çalıştırılmayanlar | Docker/PostgreSQL/Redis gerektiren ana API pytest ve tam web E2E, gerçek motorlar, yeni fiziksel regresyon ve ikinci cihaz |

İlk derleme yeni testte isteğe bağlı alana açıkça undefined verilmesi nedeniyle kaldı. Alanın bulunmadığı eski yanıt doğru temsil edilince derleme geçti. Sistem Python'ında pytest yoktu. Testler depo sanal ortamında çalıştırıldı. Bu çalışma ağacında `apps/web/AGENTS.md` ve `deploy/professional-live/tests` yok. Yerel Next.js belgeleri okundu. Windows testleri doğrudan modül dizininden toplandı.

Tekrar için depo kökünde Windows PowerShell ile şu komutlar kullanılabilir. Tam ağ testlerine izin vermez.

```powershell
pnpm.cmd --filter web typecheck
pnpm.cmd --filter web lint
pnpm.cmd --filter web test --maxWorkers=3
$env:AGNOBET_WEB_DIST_DIR='.next-phase5c-a20000000203'
$env:NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE='1'
$env:AGNOBET_API_INTERNAL_URL='http://127.0.0.1:47632'
pnpm.cmd --filter web build
./.venv/Scripts/python.exe -m pytest research/detection/tests scripts/test_v2_fixture_tools.py -o addopts=--import-mode=prepend -q
Set-Location deploy/professional-live
../../.venv/Scripts/python.exe -m pytest . -o addopts=--import-mode=prepend -q -k "not test_lab_dns_answers_long_labels_with_nxdomain_only_to_lab_peers"
```

## Ayrı Windows adayı

`%USERPROFILE%\Documents\AgNobet-kits\LIVE-02\delivery\Agnobet-LIVE-02-Windows.zip`

| Dosya | SHA-256 |
|---|---|
| ZIP · 106.912.941 bayt | `c4a68750d7149f4b9d0694b30672dc9ce2783e71c754a90dda4cfaaadee6cfc6` |
| WINDOWS_LIVE_MANIFEST.json | `03af1be0c2d902437edb82af8c4d7e4897d66f4fdd1eaa4685320608b02a3b65` |

Standart build.py, sabit özeti doğrulanmış CPython 3.12.10 ve INTEG-02 Node, lisans ve değerlendirme girdileri kullanıldı. Paket politikasının izin verdiği iki sabit test PCAP'ı dışında yeni kayıt yok. Smoke sonrasında ZIP, dış manifest ve çıkarılmış 3.482 dosya doğrulandı. Geçici profiller kaldırıldı. 47631/47632 üzerinde dinleyici kalmadı. Paket kurulmadı veya yayımlanmadı.

**Karar sınırı.** Yerel teknik kontroller geçti. Kullanıcı görsel kabulü ve üretim onayı verilmedi. Kayıpsızlık, tüm ağ görünürlüğü, dedektör başarısı veya yeni sürümün fiziksel kabulü ileri sürülmez.
