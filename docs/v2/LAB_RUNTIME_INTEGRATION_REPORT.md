# Laboratuvar Çalışma Zamanı Entegrasyonu (P6, P8, P9)

21 Aralık 2026 · DETECT-02A.2

Kullanıcı Attack Lab ve V1 ürün koduna sınırlı entegrasyon değişikliği onayı verdi. Bu onay trafik üretme, lab başlatma ya da alarm politikası değiştirme izni değildir. Hiçbiri yapılmadı. Bütün doğrulama sahte yakalama, sahte üreteç ve çevrimdışı fixture ile yapıldı.

## 1. Değişen ve eklenen dosyalar

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/lab_reference.py` (yeni) | Attack Lab tarafı referans etiket yazıcısı (P6). Yalnız standart kütüphane. |
| `deploy/professional-live/lab_run_archive.py` (yeni) | Koşu başına değişmez değerlendirme kaydı (P8). |
| `deploy/professional-live/lab_timing.py` (yeni) | Saat alanı ve zaman damgası (P9). |
| `deploy/professional-live/attack_lab.py` | Oturum sahipliği (P10), referans kaydı, arşiv kaydı, bütçe kapısı. Üreteçler, `SCENARIOS` ve `evaluate()` değişmedi. |
| `deploy/professional-live/server.py` | Yeni bileşenleri bağlar; `attack_owner_alive`; alarm listesine `timing` alanı. Koruma ve giriş mantığı değişmedi. |
| `deploy/professional-live/live_ids.py`, `capture.py` | İsteğe bağlı karar damgası, yalnız canlı ve lab yakalamalarında. |
| `deploy/professional-live/live_alerts.py` | Yeni alarmlara `latency` alanı. |
| `deploy/professional-live/build.py` | Üç yeni modül paket listesinde. |
| `apps/web/src/lib/latency.ts` (yeni), `live-ids.ts`, `live-alerts.tsx`, `attack-lab.tsx` | Damga ayrıştırma, ilk görünme damgası, yeni hata metinleri. |
| `research/validation/attack_lab_adapter.py` | Yeni sonuç alanları isteğe bağlı kabul edilir; arşiv okuyucu. |

## 2. P6 · Bağımsız referans günlüğü

- Dosya: `%LOCALAPPDATA%\AgNobet\ProfessionalLive\attack-lab-reference.jsonl`. Şema `agnobet-lab-reference-label-v1`; DETECT-02A.1 okuyucusu (`research.validation.reference_log.load`) bunu doğrular.
- **Oturum bağı:** Her `start()` çağrısı bir oturum grubu açar (`attack-lab/<tarih>/<rastgele>`). Grup, defterde bağımsız oturum grubu olarak sayılır.
- **Zaman damgası:** Saldırı başlangıcı ve bitişi hem UTC hem monotonik saatle kaydedilir. Monotonik saat alanı `attack-lab/<grup>` olarak beyan edilir.
- **Bütünlük:** Her kayıt bir öncekinin özetine zincirlenir (`prev`, `hash`). Dosya açılırken zincir doğrulanır. Bozuksa yeni koşu `reference_log_unavailable` ile reddedilir.
- **Eksik ve başarısız kayıtlar atılmaz.** Durumlar: `completed`, `failed_precheck` (yalıtım ya da yakalama hiç başlamadı), `aborted` (üreteç hata verdi), `cancelled`. Okuyucu bunları kullanılamaz olarak işaretler.
- **Dedektörden ayrım:**
  - Referans kaydı, sensör çıktısı **okunmadan önce** mühürlenir. Bu sıra testle sabitlendi.
  - Kayıtta dedektör, kural, sinyal ya da pencere alanı bulunamaz; varsa yazıcı reddeder.
  - Etiket yalnız senaryo adından gelir.
- **Sınırlama:** Yazıcı sunucu sürecinde çalışır. Ayrım dosya, veri yolu ve sıralama düzeyindedir, işletim sistemi süreci düzeyinde değildir. Kart P6'yı bu sınırlamayla birlikte gösterir.

## 3. P8 · Koşu arşivi

- Dizin: `%LOCALAPPDATA%\AgNobet\ProfessionalLive\attack-lab-runs\<runId>.json`. Şema `agnobet-lab-run-v1`.
- **Benzersiz kimlik:** `runId` 128 bit rastgele. Dosya özel oluşturma kipiyle yazılır. Aynı adlı dosya varsa yazma başarısız olur; **üzerine yazma yoktur**.
- **Durumlar:** `completed`, `failed`, `cancelled` ve `error`, `captureStopReason`.
- **İçerik:**
  - `preregistrationSha256`: koşunun hangi ön kayıt sürümüyle yapıldığı.
  - `reference`: referans kaydının `seq` ve `hash` değeri.
  - `observation`: beklenen, tespit edilen, kaçırılan, beklenmeyen ve karar. Yalnız özet: dedektör, kural, sinyal sayısı.
  - `evidence`: sinyal sayısı, sinyal özetinin SHA-256 değeri, yakalanan paket sayısı, üreteç sayaçları.
- **Gereksiz ham veri yok:** Paket, adres, örnek, metrik ya da pencere kopyalanmaz. Kayıt en çok 64 KiB.
- **Zincir:** Kayıtlar `seq`, `prev`, `hash` ile zincirlidir. Bir kayıt değiştirilirse okuma `archive_integrity` ile başarısız olur.
- **Saklama sınırları:** en çok 5.000 koşu, 256 MiB arşiv. Sınıra ulaşılınca **yeni kayıt reddedilir; hiçbir şey silinmez**. Temizlik kullanıcı kararıdır.
- **Disk bütçesi:** `C:` üzerinde ≥ 10 GiB boş alan yoksa Attack Lab koşuyu `lab_budget_exceeded` ile başlatmaz. Durum `GET /api/v1/windows/live/attack-lab` cevabında `archive` alanında görünür.
- Araştırma tarafı: `attack_lab_adapter.adapt_archive(records, reference_entries, preregistration=...)`. Zinciri doğrular, her koşuyu ayrı birim yapar, referansı özetle birebir eşler, ön kayıt özeti uyuşmayan koşuyu `preregistration_mismatch` ile reddeder.

## 4. P9 · Gecikme damgaları

Şema `agnobet-detection-latency-v1`. Her damga iki okuma taşır: UTC ve monotonik. **Farklı saat alanları birbirinden çıkarılmaz.**

| Aşama | Nerede | Saat |
|---|---|---|
| Paket gözlemi | Pencere sonu, pcap başlığından | `pcap_header_host_utc` |
| Dedektör kararı (`detector_decision`) | `LiveIdsPipeline.emit` | `sensor-proc/<rastgele>` monotonik + ana makine UTC |
| Alarm kaydı (`alert_persisted`) | `AlertEngine._create` | Aynı süreç saati |
| İletim (`alert_served`) | `GET /api/v1/windows/ids/alerts` cevabının `timing` alanı | Aynı süreç saati |
| Arayüzde görünme (`frontend_visible`) | Alarm satırı ilk çizildiğinde DOM `data-visible-*` | `browser/<timeOrigin>` monotonik + `browser-utc` |

- Karar damgası yalnız `live` ve `lab_live` kaynaklarında eklenir. Parmak izinin (`windowSha256`) dışında kalır. Çevrimdışı tekrar oynatma ve kıyaslamalar bayt bayt aynı kalır.
- Damga, eski alarm kayıtlarına eklenmez. Eski kayıtlar değişmeden yüklenir.
- **SSE:** Alarmlar arayüze SSE ile değil, 3 sn REST yoklamasıyla gelir. SSE akışı Live Network Studio anlık görüntülerini taşır. SSE'ye ayrı bir `timing` olayı denendi ama geri alındı. V1 SSE biçimi sözleşme testlerinde bayt düzeyinde sabit (`test_par008`, `test_par009a`), bu yüzden alarm iletim aşaması REST cevabındaki `alert_served` damgasıdır.
- **Saat eşleme belirsizliği:**
  - Sunucu ile tarayıcı arasında ölçülmüş bir saat eşitlemesi yok. `presentation` aşaması bu yüzden `utc_not_synchronised` döner.
  - Uçtan uca gecikme yalnız aynı makinede, bildirilen eşitleme belirsizliğiyle hesaplanır. Bu bir `lab_live` koşusunu gerektirir.
- Çevrimdışı işleme süresi canlı tespit gecikmesi olarak sunulmaz. Bu ayrım DETECT-02A.1 sözleşmesinde de var.
- **Henüz yapılmayan:** Tarayıcının yoklama cevabını alma anı ayrıca damgalanmıyor; ilk görünme damgası onu kapsar. Gerçek eşitleme ölçümü canlı lab koşusuna kaldı.

## 5. Uyumluluk

- Yeni alanlar eklemelidir: `timing` (sinyal ve alarm sayfası) ve `latency` (alarm). Eski istemciler bunları yok sayar.
- Attack Lab sonuç kaydına eklenen alanlar: `runId`, `batchId`, `captureStopReason`, `reference`, `archive`, `archiveError`. DETECT-02A.1 adaptörü artık bunları isteğe bağlı kabul ediyor; eski durum dosyaları aynı biçimde okunur.
- Eşik, alarm politikası, `METRIC_GATE` ve güvenlik kontrolleri değişmedi.
