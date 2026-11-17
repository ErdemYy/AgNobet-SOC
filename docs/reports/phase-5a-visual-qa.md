# Phase 5A — Görsel QA

17 Kasım 2026; üretim Next.js derlemesi, gerçek headless Chrome
157.0.8103.79, ayrı sentetik laboratuvar/API. **34 PNG**:24 matris ekranı,
9 özel durum ve son Redis unavailable fixture kaydı. Ekranlar sentetik
laboratuvar kanıtlarıdır; public veya gerçek sensör telemetrisi değildir.

## TR/EN × altı genişlik

| Genişlik | TR envanter | TR güven detayı | EN envanter | EN güven detayı |
|---|---|---|---|---|
| 375 | [Envanter](phase-5a-screens/tr-375-inventory.png) | [Detay](phase-5a-screens/tr-375-detail.png) | [Inventory](phase-5a-screens/en-375-inventory.png) | [Detail](phase-5a-screens/en-375-detail.png) |
| 768 | [Envanter](phase-5a-screens/tr-768-inventory.png) | [Detay](phase-5a-screens/tr-768-detail.png) | [Inventory](phase-5a-screens/en-768-inventory.png) | [Detail](phase-5a-screens/en-768-detail.png) |
| 1024 | [Envanter](phase-5a-screens/tr-1024-inventory.png) | [Detay](phase-5a-screens/tr-1024-detail.png) | [Inventory](phase-5a-screens/en-1024-inventory.png) | [Detail](phase-5a-screens/en-1024-detail.png) |
| 1440 | [Envanter](phase-5a-screens/tr-1440-inventory.png) | [Detay](phase-5a-screens/tr-1440-detail.png) | [Inventory](phase-5a-screens/en-1440-inventory.png) | [Detail](phase-5a-screens/en-1440-detail.png) |
| 1600 | [Envanter](phase-5a-screens/tr-1600-inventory.png) | [Detay](phase-5a-screens/tr-1600-detail.png) | [Inventory](phase-5a-screens/en-1600-inventory.png) | [Detail](phase-5a-screens/en-1600-detail.png) |
| 1920 | [Envanter](phase-5a-screens/tr-1920-inventory.png) | [Detay](phase-5a-screens/tr-1920-detail.png) | [Inventory](phase-5a-screens/en-1920-inventory.png) | [Detail](phase-5a-screens/en-1920-detail.png) |

## İşlem ve bozulma durumları

| Durum | Görsel / neyi kanıtlar |
|---|---|
| Gerçek kuyruk ve DB ölçümü | [1600 health](phase-5a-screens/tr-1600-health.png); eksik lag/pending sıfır değildir |
| Saklama önizlemesi | [Dry-run](phase-5a-screens/tr-1600-retention-preview.png);0 aday, sıfır silme |
| Açık işlem onayı | [Dialog](phase-5a-screens/tr-1600-preparation-confirm.png) |
| Hazırlanmış fingerprint | [Pending](phase-5a-screens/tr-1600-pending.png); kimlik teslim edilmemiştir |
| Ayrı ADMIN onayı | [Approved](phase-5a-screens/tr-1600-approved.png); remote kapalı kalır |
| Telefon / reduced motion | [375 tam sayfa](phase-5a-screens/tr-375-approved-reduced-motion.png) |
| İptal metadata'sı | [375 tam sayfa](phase-5a-screens/tr-375-revoked.png); eski kanıt silinmez |
| Operations isteği ulaşılamıyor | [375 network-error](phase-5a-screens/tr-375-operations-error.png) |
| Boş inventory UI fixture | [375 empty](phase-5a-screens/tr-375-empty-ui-fixture.png); route mock, DB boşaltılmadı |
| Redis unavailable UI fixture | [375 Redis](phase-5a-screens/tr-375-redis-unavailable-ui-fixture.png); bounded response fixture; gerçek Redis outage API testinde ayrıca doğrulandı |

Matris ve özel durumlar görsel incelendi. Envanter, sağlık/registration
formundan önce gelir; küçük ekranda mevcut erişilebilir kayıt kartları ve
tam boy eylemler kullanılır. Trust/heartbeat kartları okunabilir biçimde
alt alta geçer. Uzun fingerprint satırı taşmaz. Geçişlerde loading/error
durumu, tekrar deneme ve işlem sonucu bulunur. Kayıt/onay/bağlantı ayrımı
açıklanır; kullanılmayan remote işlevleri çalışıyor gibi sunulmaz.

Çoğu görüntü1000 px yükseklikli viewport kaydıdır; detaylar ilgili operasyon
paneline kaydırılmıştır. Yalnız belirtilen375 approved/revoked görüntüleri tam
sayfadır. Audit metadata'sına sahip remote lab kayıtları korunur; sonraki
tekrar testleri kayıt sayısını değiştirebilir. Offline detay testi ada/sıraya
göre değil gerçek `mode=offline_pcap` satırına göre seçim yapar.

## Kontrol sonuçları

| Kontrol | Sonuç |
|---|---|
| TR/EN inventory+detail6 genişlik | PASS; yatay taşma 0 |
| ADMIN hazırlama/onay/iptal; explicit Dialog | PASS; gerçek API ve audit |
| ANALYST sınırı | PASS; adminpanel/actions yok; gizlisensör404 |
| Klavye | PASS; Enter ile approve, mevcut Dialog/Nav focus trap/Escape testleri |
| Loading/error/empty/Redis warning | PASS; UI fixture ve gerçek API kesintisi ayrılmıştır |
| Reduced motion | PASS; browserpref reduce kaydı, mevcut SOC/Orbital regresyonu |
| CSP | PASS;33 ekranlık audit'te JS/CSP0/0; mevcut inline injection block E2E geçti |
| Auth/SOC/Orbital/sensor E2E | PASS90/90; son sensor repeat16/16; warning check1/1 |
| Fiziksel telefon / Safari / Firefox / tam screenreader | NOT TESTED |

[Performans kaydı](phase-5a-performance.json): hazır 577 ms; heap 5,42 MiB;
20 operations GET üst medyan34,35 ms,p95 37,33 ms;1 s boşta 21 msmainthread.
Bu bir lab örneklemidir. Gerçek remote auth/admission ve mobil cihaz kapasitesi
ölçülmedi. Kullanıcı görsel kabulü bu raporla otomatik verilmiş sayılmaz.
