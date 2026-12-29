# Ön Kayıt Mühür Raporu (O3-M)

> Bu rapor `final-1`'i anlatır ve tarihsel kanıttır. Geçerli sürüm: [`final-2`](LAB_PREREGISTRATION_V2_REPORT.md).

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `c13c4a3`

**Ön kayıt mühürlendi.** Kurallar taslak 4 ile aynı; hiçbir hedef ya da karar değişmedi. Mühür anında değerlendirilebilir lab sonucu yoktu. DETECT-02B başlatılmadı.

## 1. Mühür bilgileri

| Alan | Değer |
|---|---|
| Kimlik | `agnobet-lab-preregistration-v1/final-1` |
| Sürüm / durum | 1 / `final` |
| Ön kayıt SHA-256 | `48df655648d11afdef7919a63b347102c3d4a3f3beeb486714899cc038c71f02` |
| Mühür zamanı | 2026-12-22T08:54:12Z |
| Kaynak commit | `c13c4a3f19828c1bbb294c664c63201835527100` |
| Dayandığı taslak | Taslak 4, `35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9` |
| Mühür kaydı | `research/validation/seals/lab-preregistration-final-1.json` |
| Kaydın SHA-256'sı | `8413e350b2b17c1825012abbf0f765ce80d9728a152e6e8404b2a669b7b14110` |

**Özet neden değişti?** Özet artık sürüm numarasını ve dayandığı taslağı da kapsıyor. Kural içeriği aynı: aynı kodla üretilen taslak 4 özeti hâlâ `35ed8e48…`. Ayrı özet sayesinde Faz 1 kayıtları Faz 2 örneklemine karışamaz.

Taslak 4 özeti mühürden önce `c13c4a3` içindeki kaynaktan yeniden hesaplandı ve commit'li kanıtla eşleşti.

## 2. Korunan kurallar

- **Hedefler:** recall, precision ve F1 ≥ 0,90; yanlış alarm ≤ 0,05; medyan gecikme ≤ 15 sn. `METRIC_GATE` aynı.
- **K1–K5:** süreç oturumu grubu; 6 grup; `dos` birleşik ve senaryo bazında; çekimserler paydada, kapsam alt sınırı ≥ 0,90; gecikme izi koşulları.
- **ICC = 0,02** planlama varsayımıdır, ölçüm değildir. 0–0,10 duyarlılık tablosu korunur.
- **Sınırlılıklar:** taslak 4'teki 11 madde mühür kaydına aynen yazıldı.

Kuralların tablosu: [kabul kartı §3–§4](DETECT_02B_ACCEPTANCE_CARD.md).

## 3. Değişiklik neden yeni sürüm gerektirir?

Taslak özeti yalnız kural değerlerini kapsıyordu; hükmü hesaplayan kod değişse özet aynı kalırdı. Mühür bu açığı kapatır.

| Değişen | Sonuç |
|---|---|
| Kural, hedef ya da sürüm | Özet uymaz, mühür bozulur |
| Değerlendirme kodu: `preregistration.py`, `lab.py`, `latency.py`, `attack_lab_adapter.py`, `reference_log.py` | Kayıttaki kaynak özeti uymaz, mühür bozulur |
| Mühür kaydı | Dosya özeti testte sabit, test kalır |
| Paketteki içerik ya da eksik mühür bilgisi | Laboratuvar başlamaz |

- Mühür bozuksa `assess()` hiçbir oran üretmez; sonuç `NOT_EVALUABLE` olur.
- Mühür aracı var olan kaydın üzerine yazmaz. Değişiklik için `VERSION` artırılır ve yeni kayıt eklenir.
- Bu kural açıklama satırlarını da kapsar: beş dosyadaki her değişiklik yeni sürüm ister.
- Taslak özetini mühürlü ya da mühürlü özeti taslak gösteren kayıt reddedilir.

**Mührün kapsamadığı:**

- Dedektör ve üreteç kodu. Bunları paket SHA-256'sı tanımlar.
- Zamanın bağımsız kanıtı. Zaman yerel saattir ve commit push edilmedi; dışarıdan doğrulanabilir bir zaman damgası yok.
- Depoya yazabilen birinin mührü, testi ve geçmişi birlikte değiştirmesi.

## 4. Windows adayı

`%USERPROFILE%\Documents\AgNobet-kits\O3M-SEALED\delivery\`

| Dosya | SHA-256 |
|---|---|
| `Agnobet-O3M-SEALED-Windows.zip` · 106.931.647 bayt | `a466ff538d865594d1b2958f65fce6b8b3ed771e01cf4a9fad65fb61aae865bf` |
| `WINDOWS_LIVE_MANIFEST.json` | `57b9ad1259137a42c7872b09da36d9a209639dbc2cc17a4a29071d91e8d49171` |

- 3.486 dosya; ZIP ve çıkarılmış klasör manifestle eşleşti.
- Faz 1'i geçen adaydan tek içerik farkı `lab_preregistration.py`. Manifest de buna göre değişti. Web dosyaları aynı derlemeden geliyor.
- **Duman testi (yalnız HTTP, geçici profil):** `final-1`, `48df6556…`, `sealed = true`; yakalama boşta, koşu kaydı yok, kapanış 204, çıkış kodu 0.
- Aday kurulmadı ve yayımlanmadı. Bu adayla gerçek koşu yapılmadı.

## 5. Kontroller

| Kontrol | Sonuç |
|---|---|
| Windows arka ucu | 796 geçti, 19 atlandı |
| Araştırma | 217 geçti (123 + 88 + 6) |
| Vitest | 802 geçti |
| TypeScript, ESLint; araştırma ruff ve mypy; `git diff --check` | Temiz |
| Negatif kontroller (Faz 0.4) | Değişmedi: 0/3, 0/3, 2/4 |

- Atlanan testler gerçek IDS motoru ya da yerelde olmayan veri ister.
- Production build yeniden alınmadı: web kaynakları PHASE1-FIX derlemesinden beri aynı.
- Taslak durumunu bekleyen testler mühürlü duruma göre güncellendi. Mühür testleri: `test_o3m_seal.py`.
- Faz 1 kanıtları, iki Faz 1 profili, önceki paketler ve ProfessionalLive profili değişmedi.

## 6. Açık görevler

1. **A1. Yetki ayrımı.** Yeniden testte sürücü ve tarayıcı yönetici grubu kapalı çalıştı, ama yüksek bütünlük düzeyini korudu. Tam ayrım için standart kullanıcı oturumu gerekir.
2. **A2. İşlem ortasında durdurma.** `inFlightAtStop` dalı gerçek koşuda görülmedi; yalnız çevrimdışı doğrulandı.
3. **A3. Örneklem uzatma kuralı yok.** Taslak 4, hata çıkarsa ne yapılacağını sabitlemiyor. Kart "her hata bu sayıları büyütür" diyor. Sonuç görüldükten sonra koşu eklemek hata payını bozar. Mühürde kural uydurulmadı; eksik, kayda açıkça yazıldı.
4. **A4. Koşu sırası** (senaryoların oturum içi dizilişi) da sabitlenmedi.

**A3 için bilinmesi gereken:** 180 koşuluk sabit planda hata payı yoktur. Bir kaçırma (41/42) recall alt sınırını 0,877'ye, bir yanlış alarm (1/96) üst sınırı 0,0567'ye getirir; ikisi de hedefi karşılamaz.

## 7. Kullanıcı kararları

1. **A3 ve A4, Faz 2'den önce.** Öneri: 180 koşu sabit, uzatma yok, sıra önceden ilan edilir. Bağlayıcı olması için `final-2` sürümü ve yeni aday gerekir. Henüz sonuç olmadığı için bu değişiklik şimdi güvenlidir.
2. **A1 ve A2:** Faz 2 öncesinde kapatılması ya da bilinen sınırlılık olarak kabulü. A2 için ayrı izinli kısa bir normal koşu gerekir.
3. **O1, O2, O4, O7:** Faz 2 izinleri. Saldırı senaryolarını içerir; hiçbiri verilmedi.
