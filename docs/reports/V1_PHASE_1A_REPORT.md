# AğNöbet v1.0 — Faz 1A teslim raporu

**28 Kasım 2026 · yerel v1.0 hedefi 28 Aralık 2026.** Phase 5B ACCEPTED/CLOSED, Phase 5C-R9C LOCAL REDIS CUTOVER ACCEPTED, Phase 5C BLOCKED, Production NO-GO.

## 1. Başlangıç durumu

Faz 0 kabulü, yerel PostgreSQL 17.6 ve migration `0011`, Redis 8.2.11 R9C profili ve 17 rota temel alındı. Başlangıç HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`. Faz 0 planında 36 izlenen değişiklik, 68 izlenmeyen dosya ve üç denetim raporu yer alıyordu. [Ürün denetimi](V1_PRODUCT_AUDIT.md) · [Yol haritası](V1_30_DAY_ROADMAP.md)

## 2. Git checkpoint

`591e707489fac8b552f1bcbe0f1ebcdb05b0ff9e` · `chore: preserve recovered phase 5c work and local v1 baseline`

Yalnız izin listesindeki 107 yol ayrı ayrı stage edildi ve tek yerel commit oluşturuldu. Staged blob taramasında gerçek credential, anahtar/token imzası, Redis ACL verifier veya PostgreSQL SCRAM verifier bulunmadı. 16 URL örneği yer tutucu, interpolasyon veya test fixture’ı olarak incelendi. En büyük blob `pnpm-lock.yaml`, 176.262 bayt. Önceki Markdown satır sonları ve satır kırımı boşlukları korunarak whitespace kontrolü yapıldı. Git kimliği yapılandırılmadığı için bu commit’te önceki depo commit’inin yazar kimliği komuta özel kullanıldı. [Checkpoint izin listesi](V1_SAFE_CHECKPOINT_PLAN.md)

Faz 1A uygulama değişiklikleri ve bu rapor çalışma ağacında. Git index boş ve push yapılmadı.

## 3. Kod değişiklikleri

- `scripts/v1_local_acceptance.py` doğrulanmış motor ve ayarları seçer, kendine ait geçici kaynakları açar, mevcut CLI analiz/persist/detect/correlate komutlarını ve oturum korumalı gerçek API’yi çalıştırır.
- Aynı olayın ikinci Redis teslimi, tespit ve korelasyon replay’i, kuyruk/PEL/DLQ ve kalıcı vaka kanıtı karşılaştırılır. Uyumlu zincir referans sayaçlardan ayrılırsa JSON farkı kaydeder ve `REVIEW_REQUIRED` verir.
- Overview, Telemetry, Detections ve Incidents bileşenleriyle TR/EN metinleri güncellendi. Testler boş çalışma alanı, devam eden işleme ve sınırlı hata ayrıntısı için genişletildi. [Kurulum ve çalıştırma](../../README.md#v10-yerel-pcap-kabulü)

## 4. Motor imajları ve digest’ler

| Profil | Bileşen | Sürüm ve çalıştırılan digest |
| --- | --- | --- |
| Taşınabilir | `jasonish/suricata` | 8.0.8 · `sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` |
| Taşınabilir | `zeek/zeek` | 9.0.1 · `sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |
| Faz 0 tam | Yerelde hazırlanmış Suricata | 8.0.8 · `sha256:23ce8a329e7789affedb7127d23ec677a54f573686af8beace20a57872c1b7d8` |
| Faz 0 tam | R8 Ubuntu `runtime-minimal` Zeek | 9.0.1 · `sha256:fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737` |
| Her iki profil | `postgres` | 17.6 · `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Her iki profil | `redis` | 8.2.11 · `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |

Taşınabilir profil sabit registry referanslarını kullanır. Faz 0 profili için incelemesi yapılmış yerel imajların hazır olması gerekir. Docker imaj kimliği, platform ve motor binary sürümü çalışmadan önce kontrol edilir. Suricata kural/override, Zeek script, detector/correlator TOML ve R9C Redis config SHA-256 değerleri sürüm kilidinde. Motorlar ağsız, salt okunur kök dosya sistemiyle ve mevcut ayrıcalıksız UID’lerle çalışır. Her iki profil de yerel laboratuvar içindir. [R8 aday değerlendirmesi](PHASE_5C_R8_REPORT.md) · [Üretim kabul matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)

## 5. Tek komutla kabul

Windows Docker Desktop Linux container modunda ve `uv` hazırken depo kökünden:

```powershell
uv run --locked python -m scripts.v1_local_acceptance --prepare-images
```

Yalnız ön kontrol için `--preflight`. Faz 0 imajlarını seçmek için `--phase0-images`. Çıkış kodları 0 kabul, 1 doğrulama hatası, 2 referans incelemesi. JSON kanıtı `data/v1-acceptance/` altında ve Git dışındadır.

## 6. PCAP analiz çıktısı

Korelasyon fixture’ı 19.259 paket. Üretilen dosyanın, motorlara verilen kopyanın, manifestin ve telemetri API’sindeki dosya SHA-256 değeri `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Sınıflandırma `lab_fixture`, köken `lab_simulation`. İki motor da çıkış kodu 0. Suricata 711, Zeek 619 normalize kayıt. Zeek bir yardımcı `packet_filter` kaydını atladı. Normalizasyon reddi veya tekrar yok.

## 7. Telemetri, sinyal ve vaka

| Kontrol | Her iki profilde gözlenen |
| --- | --- |
| Telemetri | Redis’e 1.330 yayımlandı ve PostgreSQL’e 1.330 yazıldı |
| Tespit | 16 davranışsal sinyal |
| Korelasyon | 3 yeni vaka, 2 ek iliştirme, 11 korelasyon dışı karar |
| Risk | 55,0 · 64,4 · 74,5. API, sezgisel bileşenler ve üye sinyalleriyle eşleşti |
| İkinci teslim | 1 tekrar tespit edildi, yeni kalıcı satır 0 |
| Replay | 16 mevcut tespit, 0 yeni tespit ve 0 yeni vaka üyeliği. Risk ve delil eşliği korundu |
| Kuyruk | 1.331 stream girdisi ikinci teslim dahil. İki tüketici grubunda pending ve lag 0. Telemetri ve detector DLQ 0 |

## 8. Overview ve Orbital

Anonim API talebi HTTP 401, gerçek sentetik analyst oturumu başarılı. Overview’ın kullandığı telemetri, tespit, vaka ve sensör endpoint’lerinden sırasıyla 1.330 / 16 / 3 açık / 2 kayıtlı sensör alındı. Tarayıcı mobil görünümündeki sayaçlar API ile eşleşti. Orbital tüm sayfalar birlikte 1.330 ayrı sentetik gözlem ve 82 yönlü kaynak/hedef/protokol ilişkisi verdi. Her vaka filtresinde risk, sinyal üyeliği ve olay delili bağlandı. İlişki sayısı servis gözlemlerinden hesaplandı. Sahne sınırı ve aynı ilişkinin gruplanması nedeniyle ekranda görünen çizgi sayısı farklı olabilir.

## 9. Boş, hata ve yükleme durumları

Overview’da görüntülenebilir PCAP çalışması olmadığında Telemetry’ye yönlendirme. Telemetry’de gerçek boş kurulum, sonuç bekleyen çalışma ve filtreyle sıfır sonuç ayrı metinlerle gösteriliyor. Başarısız motor çalışması için güvenli kod ve preflight yönlendirmesi var. Detections ve Incidents boş durumda sonraki yararlı işlemi, filtre boşluğunda kapsamı genişletmeyi ve geçici hatada yeniden denemeyi gösteriyor. Hata ayrıntılarında HTTP durum kodu veya sınırlı güvenli kod kullanılıyor.

## 10. Hedefli testler

- Python motor/adapter, PCAP normalizasyon, detector ve risk/correlation **175 geçti, 1 atlandı**. Windows symlink yetkisi bulunmadığı için ilgili test atlandı. Ayrı Redis test profiliyle gerçek motor, persistence/idempotency ve stream seti **32 geçti**. Visualization API rol, kapsam ve delil bağlantıları **10 geçti**.
- TypeScript, Next production build ve Ruff geçti. Hedefli Vitest **95 geçti**.
- Playwright mevcut seçili senaryolar **18 geçti**. Ek mobil ilk kullanım, kontrollü 503 ve toparlanma smoke’u ile dolu Overview, işleniyor, motor hatası ve masaüstü Orbital smoke’u geçti. Ekran kanıtı `%LOCALAPPDATA%/AgNobet/v1-phase1a-20261128/browser/` altında.
- Taşınabilir profil `ab851cfd7a6b.json`, Faz 0 profili `e8c95029e182.json` ile geçti. Referans sayacı test kopyasında bir artırıldığında `091a4a510413.json` farkı kaydetti ve komut `REVIEW_REQUIRED` ile 2 döndü. Yerel olmayan Docker endpoint’i reddedildi. Ham JSON ve QA logları Git dışında.

## 11. Korunan veri ve servisler

Her koşu ayrı Docker ağı ve yalnız loopback’e yayınlanan geçici PostgreSQL/Redis kullanır. Redis’in `default` hesabı kapalı, API ve worker ayrı, health hesabı PING ile sınırlı. API rolünün stream yazma reddi test edildi. Credential’lar sentetik, ACL/hash dosyaları ayrı geçici volume’da ve komut çıktısında değer yok. Koşu sonunda Faz 1A container, ağ ve credential volume’u kalmadı. Mevcut PostgreSQL/Redis container kimlikleri ve mount’ları korundu. Yerel API ve web readiness bitişte HTTP 200. [R9C yerel kabulü](PHASE_5C_R9C_REPORT.md)

## 12. Açık koşullar

Yerel Windows Docker Desktop üzerinde boş ve ayrı veritabanları ile doğrulandı. Yeni bir Windows kurulumunda baştan bağımlılık kurulumu ve Faz 0 arşivinden tekrar yükleme bu koşuya dahil değildi. Varsayılan profil registry digest’iyle hazırlandığı için Faz 0 arşivini gerektirmez. Phase 5C üretim imajı güvenlik/tedarik kabulü ve final v1.0 regresyonu ayrı kapılardır.

## 13. Kullanıcı manuel QA

1. Docker’ı açın, depo kökünde tek komutu çalıştırın ve `PASSED` ile yazılan JSON yolunu kontrol edin.
2. JSON’da `observed`, `duplicate`, `detector_replay`, `correlation_replay`, `queue` ve `dashboard_and_orbital` alanlarını yukarıdaki değerlerle karşılaştırın.
3. Uygulamada kendi kayıtlarınız için Overview → Telemetry → Detections → Incidents ve Orbital arasında geçiş yapın. Vaka risk bileşenlerinden bir kaynak gözleme gidin. Geçici kabul örneğinin ekranlarını QA dizinindeki PNG’lerden karşılaştırabilirsiniz.

## 14. Sonraki geliştirme önerisi

Faz 1B’de install/restart ve analist araştırma geçişlerini kapsayan yayın adayına yönelik regresyon senaryosunu genişletin. Tekrarlanabilir fixture, köken ve gözlem-vaka bağını kabul kapısında koruyun. [30 günlük plan](V1_30_DAY_ROADMAP.md)

V1 PHASE 1A READY FOR REVIEW
