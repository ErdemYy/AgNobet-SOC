# DETECT-02A.2 Raporu · Laboratuvar Çalışma Zamanı Hazırlığı

21 Aralık 2026 · Dal `integration/v2` · Başlangıç `809dd20`

**Özet:**

- P6, P8, P9 ve P10 Attack Lab ve V1 koduna bağlandı. P11 çevrimdışı fixture olarak hazır. Ön kayıt O3 seçenek B ile taslak 2 oldu.
- Hepsi yalnız sahte süreçler ve çevrimdışı verilerle doğrulandı.
- Yapılmayanlar: trafik üretimi, yakalama, tarama, Docker, model eğitimi, eşik değişikliği, dosya silme.
- Lab koşusu açık ön koşulları (P2, P5) ve §4'teki kullanıcı onaylarını bekliyor.

İlgili belgeler:

- [Çalışma zamanı entegrasyonu](LAB_RUNTIME_INTEGRATION_REPORT.md)
- [Yakalama hatası analizi](LAB_CAPTURE_FAILURE_ANALYSIS.md)
- [Ön kayıt taslağı](LAB_PREREGISTRATION_DRAFT.md)
- [DETECT-02B kabul kartı](DETECT_02B_ACCEPTANCE_CARD.md)

## 1. Ön koşul durumu (P1–P11)

| # | Koşul | Önceki (02A.1) | Şimdi (02A.2) |
|---|---|---|---|
| P1 | Lab yalıtımı (`verify_isolation`) | Koşuda | Koşuda doğrulanır; değişmedi |
| P2 | ≥ 6 GiB boş RAM | ✗ 4,4 GB | ✗ 5,2 GB. O4 gerekir. |
| P3 | ≥ 10 GB boş disk | ✓ 27,3 GB | ✓ 23,4 GB; arşiv kapısı denetliyor |
| P4 | Docker/WSL kaynakları | Ölçülmedi | Ölçülmedi (yalnız O5 için) |
| P5 | Ön kayıt ve özet | Taslak 1 | Taslak 2 `21e160b5…`. O3 bekliyor |
| P6 | Bağımsız referans günlüğü | Bağlı değil | ✓ Bağlandı. Sınırlama: aynı süreç |
| P7 | Windows/Npcap/Firewall değişmez | Kural | Kural, korundu |
| P8 | Koşu başına değişmez kayıt | ✗ | ✓ Bağlandı |
| P9 | Gecikme damgaları | ✗ | ✓ Kısmen. Saat eşitlemesi canlı koşuda ölçülecek |
| P10 | Yakalama hatası | İncelenmedi | ✓ Kök neden doğrulandı, düzeltildi (sahte süreçlerle) |
| P11 | Meşru yük negatif kontrolleri | ✗ | ✓ Çevrimdışı 10 fixture. Lab üreteci yok |

## 2. P10 · 15 Aralık yakalama hataları

[Analiz](LAB_CAPTURE_FAILURE_ANALYSIS.md).

- **Kök neden:** Koşu sırasında aynı yönetici hesabıyla ikinci giriş yapıldı (11:36:58). Giriş işleyicisi önceki oturumu sildi. `live_guard` sonraki 8 yakalamanın her birini `session_ended` ile durdurdu. Her birinde 0 paket var.
- Güvenlik koruması doğru çalıştı ve gevşetilmedi.
- **Kusur Attack Lab'daydı:** Kuyruğu ölü oturumla sürdürdü ve gerçek nedeni kaybetti.
- **Düzeltmeler:**
  - oturum kontrolü,
  - kuyruğu durduran `owner_session_ended`,
  - kaydedilen `captureStopReason`,
  - üreteçten hemen önce yakalama yeniden denetimi: yakalama ölmüşse trafik üretilmez.

## 3. P6, P8, P9

[Entegrasyon raporu](LAB_RUNTIME_INTEGRATION_REPORT.md).

- **P6.** Attack Lab her koşu için referans kaydı yazar: `completed`, `failed_precheck`, `aborted` ya da `cancelled`.
  - Kayıt sensör okunmadan önce mühürlenir.
  - Kayıtlar zincirlidir. Zincir bozuksa yeni koşu reddedilir.
  - Araştırma okuyucusu bu kayıtları kabul eder.
- **P8.** Her koşu `attack-lab-runs\<runId>.json` olarak yazılır.
  - Özel oluşturma kipi kullanılır: üzerine yazma yok, silme yok.
  - Kayıtlar zincirlidir.
  - Kayıtta ön kayıt özeti, referans özeti, gözlem özeti ve kanıt özeti bulunur.
  - Ham paket ya da adres kopyalanmaz.
  - Sınırlar: 5.000 koşu, 256 MiB, ≥ 10 GiB boş disk. Sınırda yeni kayıt reddedilir.
- **P9.** Damgalanan aşamalar: dedektör kararı, alarm kaydı, REST iletimi (`alert_served`) ve arayüzde ilk görünme.
  - Saat alanları ayrıdır ve birbirinden çıkarılmaz.
  - Alarmlar arayüze SSE ile değil REST yoklamasıyla gelir. V1 SSE biçimi sözleşme testlerinde sabit olduğu için SSE'ye damga eklenmedi.
  - Sunucu–tarayıcı saat eşitlemesi ölçülmedi. `presentation` aşaması `utc_not_synchronised` döner.

## 4. P11 · Meşru yük negatif kontrolleri (çevrimdışı)

- Kod: `research/validation/negative_controls.py`. Kanıt: `docs/evidence/detect-02a-2/negative-controls.json`.
- Fixture'lar `ids_testkit` ile bayt olarak üretilir ve mevcut V1 hattında çevrimdışı oynatılır. Ağa hiçbir şey gönderilmez.
- Etiket `constructed`. Metrik kapısını açamaz, oran üretilmez.

| Aile | Fixture | Paket | V1 sonucu |
|---|---|---|---|
| Normal web | 3, 10 ve 25 istemci; DNS, TLS el sıkışma, istek/cevap | 192–1.600 | 3/3 aday yok |
| Yoğun meşru servis | Flash crowd: 150×12, 300×12 ve 600×6 cevaplanmış bağlantı, 9 sn | 14.400–28.800 | 3/3 aday yok |
| Büyük meşru aktarım: indirme | 1 ve 4 eşten 6.000 / 12.000 onaylı segment | 9.003–18.012 | 2/2 aday yok |
| Büyük meşru aktarım: yedek yükleme | İç makineden dışarıya 12.000 / 20.000 onaylı segment | 18.003–30.006 | **2/2 `outbound_volume` adayı** |

**Bulgu:** V1 flood dedektörleri meşru yoğun yükte aday üretmedi. V1 `outbound_volume` dedektörü ise büyük meşru yedek yüklemesini işaretledi.

Bu beklenen bir sınırlamadır. Başlık düzeyinde sızdırma ile meşru yedekleme ayırt edilemez. Eşik değiştirilmedi; bu bir alarm politikası kararıdır. Lab'da bu aile için canlı üreteç yoktur, O8 ayrı tasarım ister.

## 5. İstatistik: O3 seçenek B

Ayrıntı [ön kayıt §5](LAB_PREREGISTRATION_DRAFT.md).

- Hedefler aynı.
- Karar kuralı `ci95_bound`:
  - recall ve precision için Wilson alt sınırı,
  - yanlış alarm için üst sınır,
  - F1 için muhafazakâr alt değer,
  - medyan gecikme için aralığın üst ucu.
- **35 pozitif ve 73 negatif birim yalnız kusursuz sonuç varsayımında asgaridir.** Her hata gereken sayıyı artırır:
  - 1 kaçırmada 53 pozitif,
  - 1 alarmda 110 negatif.
- **Oturum içi bağımlılık:** Her grup birimlerin ≥ 1/3'ünü taşır ve nokta hedeflerini tek başına karşılar. Tam düzeltme için grup içi korelasyon tahmini gerekir. Bunun için 5–10 grup gerekir; ayrı karar konusudur.
- Ön kayıt özeti `ef77375f…` → `21e160b5…` oldu. Tek değişiklik karar kuralı. Bağımsız etiketli hiçbir sonuç yokken yapıldı. Taslak 1 kanıtı tarihsel kayıt olarak korunuyor.
- Kural O3 onayına kadar taslaktır. Sonuçlar görüldükten sonra eşik değiştirilmez.

## 6. Mevcut kayıtların yeniden değerlendirmesi

| Kanıt | Sonuç |
|---|---|
| `docs/evidence/detect-02a/validation-lab-report.json` | Yeniden üretildi, aynı (Git LF SHA `2d02872a…5c9258`). |
| `docs/evidence/detect-02a-1/*.json` | Tarihsel kayıt olarak değişmedi (`d7dbe7a6…`, `b6ff50e7…`, `f43654b7…`). |
| `docs/evidence/detect-02a-2/attack-lab-existing-record.json` | Adaptör çıktısında tek fark yeni `source.kind` alanı. Sonuç aynı: 1 kabul (`schedule_context`), 8 ret, `NOT_EVALUABLE`. |
| `docs/evidence/detect-02a-2/attack-lab-synthetic.json` | Aynı biçimde; sonuç değişmedi. |
| `docs/evidence/detect-02a-2/preregistration-draft-2.json`, `negative-controls.json` | Yeni. |

DETECT-02A.2 kanıtları ikişer kez üretildi; iki koşu bayt bayt aynı.

## 7. Testler

| Paket | Sonuç |
|---|---|
| `deploy/professional-live/test_detect02a2_lab_runtime.py` (yeni, sahte süreçler) | 13 geçti |
| Windows backend tamamı (`deploy/professional-live`) | 762 geçti, 21 atlandı (önceki 749 + 13). 1 seçimsiz: DNS lab testi, önceki koşularla aynı. Gizlilik ve sözleşme testleri dahil. |
| `research/validation/tests/test_detect02a_2.py` (yeni) | 8 geçti |
| Araştırma paketi (`research/detection`, `research/validation`, `scripts/test_v2_fixture_tools.py`) | 173 geçti (165 + 8). PAR-008/PAR-009A SSE sözleşme testleri dahil. |
| `ruff check`, `ruff format`, `mypy` (`research/validation`, `research/detection`) | Temiz |
| Web `typecheck`, `lint` | Temiz |
| Web Vitest | 795 geçti (788 + 7) |
| Web `build` | Başarılı |
| Docker testleri | **Çalıştırılmadı** (Docker başlatma yasak) |
| Gerçek yakalama ve lab koşusu | **Çalıştırılmadı** (onay yok) |

Geliştirme sırasında bir sorun bulundu ve düzeltildi. İlk denemede SSE akışına `timing` olayı eklenmişti. Bu, V1 SSE sözleşme testlerini kırdı (5 test). Değişiklik geri alındı; V1 SSE biçimi değişmedi.

## 8. Uyumluluk ve sınırlar

- Yeni alanların hepsi eklemelidir: sinyal ve sayfada `timing`, alarmda `latency`, Attack Lab sonucunda `runId`, `batchId`, `captureStopReason`, `reference`, `archive`.
- Eski alarm kayıtları değişmeden yüklenir. Bu testle doğrulandı.
- Eşikler, alarm politikası, `METRIC_GATE` ve güvenlik kontrolleri değişmedi.
- Trafik üreteçlerinin davranışı değişmedi. Tek ek, yakalama ölmüşse üretecin hiç başlamamasıdır.
- Gerçek lab koşusunda henüz sınanmayanlar:
  - referans ve arşiv yazımının gerçek zamanlamada davranışı,
  - saat eşitleme belirsizliği,
  - P10 düzeltmesi.

**Onay durumu:** Bu aşama üretim onayı, canlı saldırı doğrulaması ya da ML aktivasyonu değildir. Lab koşusu için gereken onaylar [kartın §4'ünde](DETECT_02B_ACCEPTANCE_CARD.md) tek listede: O1, O2, O3, O4, O7 ve isteğe bağlı O5, O6, O8.
