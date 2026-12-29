# PHASE1-FIX Raporu

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `f2f1bcb`

Faz 1'in üç sorunu düzeltildi ve çevrimdışı doğrulandı. Gerçek yakalamayla doğrulama yapılmadı; bunun için [yeniden test planı](LAB_PHASE1_RETEST_PLAN.md) ayrı kullanıcı onayı bekliyor. Ön kayıt mühürlenmedi.

## 1. Ön kayıt bağı

**Kök neden:** `server.py` `AttackLab`'ı ön kayıt vermeden kuruyordu. Eksik değer hata sayılmıyor, arşive `null`, referansa 64 sıfır yazılıyordu.

| Konu | Yeni davranış |
|---|---|
| Kaynak | Yeni `lab_preregistration.py` taslak 4'ün içeriğini, kimliğini, özetini ve durumunu taşır. Özet her açılışta içerikten yeniden hesaplanır. |
| Eşitlik | Araştırma testi paket içeriğini `preregistration.py` ile karşılaştırır. Biri değişirse test kalır. |
| Kayıtlar | Referans ve arşiv aynı özeti ve aynı `preregistration` alanını (`id`, `status`, `sealed`) taşır. |
| Eksik özet | Kayıt tutan laboratuvar `preregistration_unavailable` ile başlamaz. |
| Okuyucu | Eksik özet `preregistration_missing`, farklı özet `preregistration_mismatch`, referans ile arşiv uyuşmazlığı `preregistration_link_mismatch` ile reddedilir. |
| Mühür | `sealed` yalnız `status = final` iken doğru olur. Taslağı mühürlü gösteren kayıt, iki kayıt birbiriyle tutarlı olsa bile reddedilir. |

- Taslak 4 özeti (`35ed8e48…`), hedefler, `METRIC_GATE` ve V1 eşikleri aynı.
- Faz 1'in gerçek kayıtları değiştirilmedi. Okunur ve zincirleri geçerli kalır, ama ön kayda bağlı sayılmaz. Okuyucu bunları taslak 4 özetiyle artık `preregistration_missing` gerekçesiyle reddeder; Faz 1 raporunda bu gerekçe `preregistration_mismatch` idi.
- Beklenen özet verilmeden yapılan okuma çıktıda `preregistrationVerified: false` ile işaretlenir.

## 2. Durdurma

**Kök neden:** `run_normal` durdurulunca istek döngüsünden çıkıyor, ardından 200 KB'lık aktarımı koşulsuz başlatıyordu. İncelemede üç açık daha bulundu:

- Yalıtım ve yakalama başlatma aşamalarında iptal denetlenmiyordu.
- Uygulama kapanışı laboratuvarı durdurmuyordu.
- Yönetici oturumu bitince yakalama duruyor, trafik ise sürüyordu.

| Durum | Yeni davranış |
|---|---|
| Durdurma sonrası işlem | Her web isteği, DNS sorgusu ve dosya aktarımı ortak bir kapıdan geçer. Durdurma geldikten sonra yeni işlem başlamaz. |
| Süren dosya aktarımı | En çok 64 KiB'lık parça sonunda kesilir. |
| Üreteç başlamadan durdurma | Trafik üretilmez. Kayıt `cancelled`, `generatorStarted = 0`. |
| Kuyruktaki koşular | Çalışmaz ve kaydı oluşmaz. |
| Trafik bittikten sonra durdurma | Koşu `completed` kalır, kuyruk boşalır. |
| Uygulama kapanışı | Laboratuvar önce durur. İptal kaydı için en çok 8 sn beklenir. |
| Yönetici oturumunun bitmesi | Trafik de durur. Koşu `aborted` ve `owner_session_ended` olur. |

İptal edilen koşunun arşivinde `cancellation` alanı bulunur: neden, istek zamanı, aşama ve üç ayrı işlem listesi.

- `completedBeforeStop`: durdurmadan önce biten işlemler
- `inFlightAtStop`: durdurma anında sürdüğü için geri alınamayan işlemler
- `startedAfterStop`: durdurmadan sonra başlayan işlemler; boş olmalı

Ayrım saat damgalarından yapılır, boş olduğu varsayılmaz.

**Saldırı senaryoları değişmedi.** Üreteç kaynakları ve senaryo tanımları `f2f1bcb` sürümünün özetiyle teste sabitlendi. Bu üreteçler işlem listesi tutmaz (`operations: null`). Yukarıdaki yaşam döngüsü kuralları bütün senaryolar için ortaktır.

## 3. Arayüz metni

Normal senaryoda "Normal test trafiği oluşturuluyor" / "Generating normal test traffic" yazıyor. Saldırı senaryolarının metni aynı. Yeni `preregistration_unavailable` hatası iki dilde açıklanıyor. Tasarım değişmedi.

## 4. Kontroller

| Kontrol | Sonuç |
|---|---|
| Windows arka ucu, tam paket | 793 geçti, 19 atlandı, 0 hata |
| Yeni testler `test_phase1_fix.py` | Arka uç 22, araştırma 15 |
| Araştırma paketi | 201 geçti (123 + 72 + 6) |
| Araştırma ruff, format, mypy | Temiz |
| TypeScript, ESLint | Temiz |
| Vitest | Hepsi geçti (yeni 4 test dahil) |
| Production build (Windows standalone) | Başarılı |
| `git diff --check` | Temiz |

- Atlanan testler gerçek IDS motoru ya da yerelde olmayan CIC-IDS2017 kesiti ister. Önceki koşuda 21 test atlanmıştı; ikisinin bu kez neden çalıştığı araştırılmadı.
- `test_generator_timing_loops_keep_their_own_clock` güncellendi. Test `perf_counter` okumalarını sayıyordu; iptal listesi üç damga ekledi. Hız döngülerinin bu saati kullanmadığı artık ayrıca denetleniyor.
- Tam pakette ve ilk odaklı koşuda, önceden var olan DNS yanıtlayıcı testi lab adresleri arasında iki yerel UDP sorgusu gönderir. Yakalama ya da laboratuvar koşusu değildir. Faz 0'da hariç tutuldu.

**Faz 0 (yeniden):**

| # | Sonuç |
|---|---|
| 0.1–0.2a | 68 geçti |
| 0.3, 0.5 | 63 geçti; taslak 4 kanıtı üretilenle aynı |
| 0.4 | Değişmedi: 0/3, 0/3, 2/4 (`outbound_volume` bulgusu sürüyor) |
| 0.6 | 201 geçti |
| 0.7 | Paket duman testi geçti |

## 5. Windows adayı

`%USERPROFILE%\Documents\AgNobet-kits\PHASE1-FIX\delivery\`

| Dosya | SHA-256 |
|---|---|
| `Agnobet-PHASE1-FIX-Windows.zip` · 106.931.309 bayt | `04ecaad474bc87da05aa83c69a4c316cf364f91303123a76b22424b92069abae` |
| `WINDOWS_LIVE_MANIFEST.json` | `dabfeaa99f06caa1dc88fe2f589db3d4e11817a0309e0080cc9fefb09c6baf83` |

- 3.486 dosya. ZIP ve çıkarılmış klasör manifestle eşleşti; paket politikası geçti.
- `capture.py`, `virtual_lab.py`, `live_ids.py`, `live_alerts.py`, `lab_run_archive.py` ve `lab_timing.py` önceki adayla aynı.
- Önceki DETECT-02A3 teslim dosyaları ve Faz 1 profili bayt düzeyinde değişmedi.
- Sürüm etiketi `v1.6.0`. Aday kurulmadı ve yayımlanmadı.

**Duman testi** (`AgNobet-kits\PHASE1-FIX-smoke.cjs`): yalnız HTTP, geçici profil. Ön kayıt `35ed8e48…`, `sealed = false`; boşta Durdur 200; yakalama boşta; koşu kaydı oluşmadı; kapanış 204, çıkış kodu 0.

## 6. Sınırlılıklar

- Durdurma ve ön kayıt bağı sahte yakalama ve sahte soketlerle doğrulandı. Gerçek yakalamadaki davranış yeniden testte görülecek.
- `normal` aktarımı artık 64 KiB'lık parçalarla yapılıyor. Toplam yine 200.000 bayt; paket sayısı az değişebilir.
- Yalnız özeti olan, kimliği olmayan bir kayıt doğru özetle kabul edilir; durumu `not_recorded` görünür.
- Mühürden sonra durum ve özet pakete işlenmeli, yani yeni bir aday gerekir.
- Arayüz ön kayıt durumunu göstermiyor; değer API cevabında ve kayıtlarda.
