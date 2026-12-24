# DETECT-02A.3 · K1–K5 ve Ü1–Ü2 Uygulama Raporu

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `812d6ef`

Kullanıcı K1–K5 kararlarını ve Ü1–Ü2 ürün değişikliklerini koşullarıyla kabul etti. Bu rapor uygulananı, çalıştırılan kontrolleri ve çalıştırılmayanları listeler.

**Yapılmayanlar:** saldırı trafiği, lab koşusu, fiziksel ya da loopback yakalama, Docker, model eğitimi veya aktivasyonu, dosya silme, push, merge. Yeni araştırma fazı açılmadı. V1 alarm politikaları ve eşikleri, `METRIC_GATE` ve ön kayıt hedefleri değişmedi.

## 1. Ön kayıt: taslak 4

- Özet `35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9`, durum `draft_k1_k5_accepted_unsealed`. **Mühürlenmedi** (O3-M ayrı izin).
- Kanıt `docs/evidence/detect-02a-3/preregistration-draft-4.json`, SHA-256 `3b3a157468909b1bc74353fc46861fd3592cf433dc64ccb13131445a238509e7`. İki üretim bayt bayt aynı.
- Ayrıntılı eşleme: [PREREGISTRATION_SEAL_REVIEW.md](PREREGISTRATION_SEAL_REVIEW.md) §8.

| Karar | Uygulama | Sınırlılık |
|---|---|---|
| K1 | Grup = süreç oturumu (`processSession`); okuyucu ve adaptör grubu buradan kurar; oturum uyuşmazlığı ret | Yeniden başlatma doğrulanabilir bir sınırdır; istatistiksel bağımsızlığı kendiliğinden kanıtlamaz. |
| K2 | 6 grup zorunlu; ICC = 0,02 düzeltilmiş sınırlar hükümde; 0–0,10 duyarlılığı her çıktıda | 0,02 **planlama varsayımıdır, ölçüm değildir** (`DEPENDENCE_ICC_BASIS`). |
| K3 | `dos` birleşik olarak bütün kurallara, `syn_flood` ve `udp_flood` ayrıca recall nokta hedefine ve ≥ 1/3 paya tabi; `byScenario` raporu | Precision senaryo bazında tanımlı değil (iddia sınıf düzeyinde). |
| K4 | Negatif çekimserler paydada; sayı, değerlendirilebilir kapsam, kapsam aralığı ve muhafazakâr oran raporlanır; kapsamın Wilson alt sınırı ≥ 0,90 hükümde | 96 negatifte en çok 3 çekimser. |
| K5 | `LATENCY_VALIDITY` ve `latency_trace_reasons`; geçersiz ya da koşulu kaydedilmemiş iz gerekçesiyle "ölçülmedi" | Saat çözünürlüğü ölçüm doğruluğu değildir. |

Hatasız plan: 6 oturum, `dos` 42 (21 + 21), `ddos` 42, negatif 96 = **180 koşu**, yaklaşık 2,3–3,0 saat.

## 2. Ürün değişiklikleri

Geriye uyumlu: yeni alanların hepsi isteğe bağlı; eski referans ve arşiv kayıtları okunur, eski istemciler yeni alanları yok sayar. Fiziksel canlı izleme kodu değişmedi.

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/lab_timing.py` | `PROCESS_SESSION`, `process_session()`, `monotonic()` = `time.perf_counter`; damgada `clockSource` |
| `deploy/professional-live/lab_reference.py` | İsteğe bağlı `process_session`, `clock_domain`, `clock_source`; verilmezse eski biçim |
| `deploy/professional-live/attack_lab.py` | Üreteç başlangıç/bitiş okumaları `lab_timing.monotonic()`; referans, arşiv ve sonuçta `processSession`. Üreteç hız ve süre sınırları `time.monotonic` ile kaldı. |
| `research/validation/reference_log.py` | `processSession` ve `clock.source` isteğe bağlı ve doğrulanır; grup = `processSession`, yoksa `runGroup` |
| `research/validation/attack_lab_adapter.py` | `processSession` kabul; arşiv–referans oturum uyuşmazlığı `process_session_mismatch` |
| `research/validation/preregistration.py` | Taslak 4 (K1–K5) |
| `apps/web/src/lib/latency.ts` | `clockSource` ayrıştırma; sayfa görünürlük izleyicisi; görünme damgasında `visibility` |
| `apps/web/src/components/windows-live/live-alerts.tsx` | Satırda `data-visible-state`, `data-visible-since-utc`; ekranda görünen bir şey değişmedi |

**Çözünürlük ve doğruluk:** Sunucu damgasının adımı ~16 ms'den ~0,1 µs'ye indi. Bu yalnız çözünürlüktür. Ölçümün doğruluğunu zamanlayıcı, 3 sn yoklama, pencere kapanışı ve sunucu–tarayıcı UTC hizalaması belirler; aynı makinede belirsizlik ± ~20 ms olarak kalır.

## 3. Kontroller

| Kontrol | Sonuç |
|---|---|
| Backend tam paket (`deploy/professional-live`, depo sanal ortamı) | 769 geçti, 21 atlandı, 0 hata (önceki temel 762 / 21) |
| Yeni backend testleri `test_detect02a3_session_clock.py` | 6 geçti |
| Web `typecheck`, `lint` | Temiz |
| Web Vitest | 798 geçti (önceki 795 + 3 yeni) |
| Web production build (Windows standalone) | Başarılı |
| Araştırma `research/validation` ruff, format, mypy | Temiz |
| Araştırma paketi (`research/detection`, `research/validation`, `scripts/test_v2_fixture_tools.py`) | 186 geçti |

Bir gözlem: araştırma paketinin bir koşusunda `research/detection/tests/test_integ01.py::test_runtime_views_and_revocation[analyst]` bir kez kaldı. Tek başına ve paketin sonraki tam koşusunda geçti; bu değişiklikle ilişkisi bulunmadı, tek seferlik olarak kaydedildi. Aynı dosyadaki 7 ruff uyarısı LIVE-02'den kalma ve düzeltilmedi.

**Faz 0 (yeniden):** [plan](LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md)

| # | Sonuç |
|---|---|
| 0.1–0.2a | 45 geçti (DNS uzun etiket testi her zamanki gibi hariç) |
| 0.3, 0.5 | 48 geçti (`test_detect02a_1/2/3`) |
| 0.4 | Değişmedi: normal web 0/3, yoğun meşru servis 0/3, büyük meşru aktarım 2/4 (`outbound_volume` bulgusu sürüyor) |
| 0.6 | 186 geçti |
| 0.7 | Paket duman testi geçti (§4) |

## 4. Windows adayı

`%USERPROFILE%\Documents\AgNobet-kits\DETECT-02A3\delivery\`

| Dosya | SHA-256 |
|---|---|
| `Agnobet-DETECT-02A3-Windows.zip` · 106.927.367 bayt | `6b2072d446ade0ef8716f2b6dcd3d4dc1902660afde61753142e0cf6e8ddea0e` |
| `WINDOWS_LIVE_MANIFEST.json` | `c80d994197e098ff3e69b1fae0dfb306a8166b22d223786d4b3c15637d3c938a` |

- Standart `build.py`; 3.485 dosya; paket politikası geçti (yalnız izinli iki sabit test PCAP'ı); ZIP ve çıkarılmış dosyalar manifestle doğrulandı.
- Girdiler: depodaki kaynak ve yeni web derlemesi (`.next-phase5c-d20000000301`); sabit özeti doğrulanan CPython 3.12.10 embed arşivi (diskte mevcut olan; indirme yapılmadı); LIVE-02 adayındaki Node (`f5109dc8…`), lisansı ve değerlendirme dosyası (`25068756…`).
- Paketteki `lab_timing.py`, `lab_reference.py`, `attack_lab.py` depodakilerle bayt bayt aynı. Web paketinde görünürlük kodu var.
- Sürüm etiketi `v1.6.0` (kaynak sürüm değişmedi). Aday kurulmadı ve yayımlanmadı.

**Duman testi** (`AgNobet-kits\DETECT-02A3-smoke.cjs`, sonucu `DETECT-02A3\smoke.json`): yalnız HTTP, geçici profil, 127.0.0.1:47631/47632.

| Kontrol | Sonuç |
|---|---|
| Attack Lab | `running = null`, `archive.ok = true`, 9 senaryo |
| Alarm sayfası damgası | `clockSource = perf_counter`, alan `sensor-proc/…` |
| Canlı oturum | `idle`, `autoStart = false` |
| Profil | Referans günlüğü ve koşu arşivi yazılmadı |
| Kapanış | `POST /windows/shutdown` 204, süreç çıkış kodu 0; portlar boşaldı |

Duman testinin geçici profil klasörü (`DETECT-02A3\smoke-profile-…`) silinmedi.

## 5. Çalıştırılmayanlar ve açık kalanlar

- Faz 1 (yalnız `normal`, gerçek loopback yakalama) çalıştırılmadı: O1-N, O2-N ve O7-N izinleri gerekiyor.
- Görünme damgasının gerçek tarayıcıdaki değeri yalnız birim testleriyle doğrulandı; alarm olmadığından duman testinde ölçülmedi.
- Ön kayıt mühürlenmedi (O3-M).
- Ü3 (ayrı süreçte referans yazıcısı) karara bağlanmadı; aynı süreç riski [inceleme](PREREGISTRATION_SEAL_REVIEW.md) §5'teki gibi sürüyor.
- Boş RAM 6 GiB hedefinin altında (son ölçüm 5,3 GB). Faz 1 planı da bu ön koşulu taşıyor; bu yüzden Faz 1 ve Faz 2 için O4 gerekir (uygulamaları kullanıcı kapatır, ajan süreç sonlandırmaz). Koşu sırasında uygulamanın kendi kapısı (2 GiB + 96 MiB) ayrıca geçerli.

`USER_VISUAL_ACCEPTED` ve `PRODUCTION_READY` yalnız kullanıcı kararıdır; bu rapor ikisini de vermez.
