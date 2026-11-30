# AğNöbet v1.0 — Faz 4A teslim raporu

**29 Kasım 2026 · hedef 28 Aralık 2026.** Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç

Faz 1A–3B yerel ürün kapsamında ACCEPTED/CLOSED. Başlangıçta `main` HEAD `c9b30d7`, Git index boş ve önceki checkpoint planına ait 87 yol çalışma ağacındaydı. Mevcut Docker PostgreSQL 17.6 ve Redis 8.2.11 R9C servisleri çalışıyordu. PostgreSQL şeması `0011` idi. Bu fazın başlangıç preflight’ında canlı 3000 ve 8000 portlarında uygulama dinlemiyordu. Uygulama kabulü izole API ve web süreçlerinde yapıldı. [Faz 1C](V1_PHASE_1C_REPORT.md) · [Faz 2A](V1_PHASE_2A_REPORT.md) · [Faz 2B](V1_PHASE_2B_REPORT.md) · [Faz 3A](V1_PHASE_3A_REPORT.md) · [Faz 3B](V1_PHASE_3B_REPORT.md)

## 2. Uygulanan araçlar

- `scripts/v1_local_release.py` Python standart kütüphanesiyle salt okunur preflight, kaynak ZIP üretimi ve manifest doğrulaması sağlar. Eksik araç, sürüm uyumsuzluğu, Docker, port, imaj, model, şema ve güvenli Redis durumlarını ayırır.
- `scripts/v1_local_rehearsal.py` ayrı Compose projesi, rastgele sentetik kimlikler, bağımsız veri volume’leri ve yerel portlar kullanarak kurulum, yaşam döngüsü ve kurtarmayı prova eder. Mevcut çevrimdışı PCAP kabul komutunu, Redis ACL rollerini, Alembic’i, Playwright’ı ve AES-GCM yedekleme kodunu yeniden kullanır.
- `scripts/test_v1_local_release.py` port çakışması, imaj eksikliği/digest uyuşmazlığı ve değiştirilmiş veya geçersiz ZIP yollarına yönelik regresyonları içerir. [Kurulum](../runbooks/V1_LOCAL_INSTALL.md) · [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

## 3. Git checkpoint

Faz 1C–3B için 87 tam yol ve beş grup korunur. Faz 4A için yedi ek yol ve commit sırası ayrı listelendi. Ortak Telemetri ve Orbital dosyaları önceki planın bağımlılık gruplarında kalır. Git commit ve uzak gönderim için kullanıcı kararı beklenir. [Önceki izin listesi](V1_RELEASE_READINESS_CHECKLIST.md) · [Faz 4A izin listesi ve mesaj](V1_RELEASE_CANDIDATE_PLAN.md)

## 4. Bağımlılıklar ve sabit imajlar

Ölçüm makinesi Windows 11 Home Single Language, build 26300. Python 3.12.16, uv 0.13.9, Node 26.13.1, pnpm 12.6.0, Linux amd64 Docker Engine 29.9.3 ve Compose 5.7.1 gözlendi. Proje sözleşmesi Python 3.12+, uv 0.12+, Node 24+ ve pnpm 12.6.0. `uv.lock` ve `pnpm-lock.yaml` paket içinde doğrulanır.

| Servis | Sürüm | Sabit OCI referansı |
| --- | --- | --- |
| PostgreSQL | 17.6 | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Redis | 8.2.11 | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |
| Suricata | 8.0.8 | `jasonish/suricata@sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` |
| Zeek | 9.0.1 | `zeek/zeek@sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |

R9C yapılandırması ve motor dosya digest’leri mevcut kabul pinleri ile eşleşti. Varlık manifestleri iki deneysel modelin kabul edilmiş bileşik SHA-256 değerine bağlıdır. [Faz 2B model kimliği](V1_PHASE_2B_REPORT.md) · [R9C](PHASE_5C_R9C_REPORT.md)

## 5. Aynı hostta boş çalışma alanı

Doğrulanmış kaynak ZIP boş bir dizinde açıldı. `uv sync --locked --all-packages` yeni Python sanal ortamı oluşturdu. `pnpm install --frozen-lockfile` bağımsız `node_modules` kurdu ve 434 paketi yerel pnpm deposundan aldı. Docker pinleri host önbelleğinde mevcuttu. Model kaynak dosyaları yalnız hash doğrulamasıyla pakete alındı.

## 6. Bağımsız Windows kurulumu

Prova mevcut Windows hostunda temiz dosya ağacı ve ayrı Compose projesiyle yapıldı. Ayrı temiz Windows VM’si veya ikinci bilgisayar kullanılmadı. İşletim sistemi, paket önbelleği ve Docker Desktop kurulumu paylaşıldı. Bağımsız Windows kurulumu final kapısıdır.

## 7. PostgreSQL 0012 bakım provası

Boş PostgreSQL'de Alembic head oluşturuldu. PCAP, vaka, oturum, sensör, audit ve model kayıtları olan kaynak custom dump ile ayrı bakım volume'üne kopyalandı. Alembic downgrade bu kopyada `0011` şemasını oluşturdu. `0011` yedeği AES-256-GCM ile bellekte şifrelendi, ayrı boş rollback volume'ünde doğrulandı ve restore edildi.

Kontrollü indeks adı çakışması gerçek `0012` migration'ını başarısız kıldı. Revizyon ve satır imzaları `0011` ile eşleşti. Çakışma kaldırıldıktan sonra `0012` uygulandı. Yeniden başlatma sonrasında **40 tablonun** adet ve SHA-256 özetleri temiz `0012` kaynağıyla eşleşti. Ayrı rollback hedefi `0011` imzasını korudu. FK kontrolü geçti. Kayıtlar 1.330 gözlem, 16 tespit, 3 vaka, 3 sensör, 11 oturum, 26 audit kaydı, 2 model ve 390 çıkarım içeriyordu. Yetkili API göç etmiş kopyadan 1.330 gözlem okudu.

16 tespitle doğal plan sequential scan seçti. İndeks uygunluğu tanısında `Bitmap Index Scan on ix_detection_signals_event_ids` görüldü. Önceki büyük veri ölçümleri Faz 1C raporunda. [Faz 1C sorgu ölçümleri](V1_PHASE_1C_REPORT.md) · [Kurtarma prosedürü](../runbooks/V1_LOCAL_RECOVERY.md)

## 8. Redis AOF ve RDB kanıtı

Checkpoint'siz izole duruşta 1.331 stream kaydı ve içerik hash'i korundu. `detectors` ve `persisters` cursor'ları `0-0`'a döndü ve lag 1.331 oldu. Ayrı bir yeniden işleme koşusu 1.331 kopya, sıfır yeni gözlem, sıfır yeni tespit ve sıfır yeni vaka işlemi kaydetti. İki grup yeniden boşaldı ve API kapsamı değişmedi.

Planlı duruşa yazılar durduktan sonra AOF yeniden yazımı ve RDB snapshot doğrulaması eklendi. Checkpoint'li duruş, ayrı AOF+RDB ve yalnız RDB restore hedeflerinde 1.331 kayıt, grup cursor'ı, entries-read, lag ve pending eşleşti. Restore başına şifreli arşiv hash'i kaydedildi. ACL ve sağlık kimliği veri yedeklerinin dışındaydı. Sağlık hesabı, varsayılan erişim reddi ve API stream yazma reddi her restore hedefinde sınandı. Ham kayıtlar `redis-diagnosis.json`, `redis-checkpoint.json` ve `uncheckpointed-replay.json`.

## 9. Uygulama yaşam döngüsü

Boş API kapsamı PCAP kabulünün başlangıcında doğrulandı. Üretim Next.js ve loopback API, tamamlanan fixture ile harici HTTP üzerinden hazır oldu. BFF anonim isteği HTTP 401, analistin yönetim isteğini HTTP 403 ile reddetti. PostgreSQL ve Redis ayrı ayrı duraklatıldığında BFF readiness **503 → 200** döndü. Uygulama süreçleri kapatıldı, Compose bağımlılıkları checkpoint'ten sonra yeniden açıldı ve aynı analist oturumu geçerli kaldı. Hem PostgreSQL tam satır özeti hem Redis stream durumu ikinci başlangıçta eşleşti.

## 10. PCAP ve SOC regresyonu

Sabit çevrimdışı fixture **19.259 paket, 711 Suricata, 619 Zeek, toplam 1.330 gözlem, 16 tespit ve 3 vaka** üretti. Yeniden teslim ve replay yeni kayıt ya da vaka üyeliği oluşturmadı. Ölü mektup, pending ve lag sıfırdı. API kapsamı, Overview, Telemetry, Detections, Incidents ve Orbital delil eşliği geçti.

**7 Edge Chromium Playwright** senaryosu geçti. 390/1440 piksel analist vaka zinciri, UTC filtreleri, ML kaynak gözlem dönüşü, sensör trust hazırlama/onay/iptal, sensör kapsamı ve Orbital WebGL kurtarma kapsamdaydı. Model CLI iki kabul edilmiş artefaktı doğruladı ve izole araştırma modeliyle 390 çıkarım üretildi. Ayrıca **8 araç pytest** ve **3 izole sensör heartbeat/rol pytest** geçti. Ruff lint ve biçim kontrolü temizdi. [Faz 2B araştırma sınırları](V1_PHASE_2B_REPORT.md)

## 11. Yerel aday arşivi

İnceleme kaynak ZIP'i `0.1.0` sürümünü, `c9b30d7` tabanını ve çalışma ağacı katmanını belirtir. Manifestte 945 dosya, kilitler, migration head, dört imaj kimliği, sekiz doğrulanmış araştırma model dosyası ve dosya başına SHA-256 bulunur. ZIP SHA-256 ve iki üretimin eşlik kanıtı `candidate-proof.json` kaydındadır. Paket deployment çıktısı yerine kilitli tekrar derleme komutlarını taşır. [Paket planı](V1_RELEASE_CANDIDATE_PLAN.md)

## 12. Koruma ve bütünlük

Başlangıçtaki 87 checkpoint dosyası ve 81 model alanı dosyası SHA-256 ile eşleşti. 937 yolda bilinen 11 yerel değer ve anahtar/token imzaları taramasında bulgu çıkmadı. İzole hesaplar, yedekler, QA çıktıları ve canlı yapılandırma kaynak paketi dışında kaldı. Mevcut PostgreSQL ve Redis container kimlikleri, başlangıç zamanları ve bağlama noktaları eşleşti. Geliştirme veritabanı `0011` ve Redis R9C üzerinde. HEAD `c9b30d7` ve index boş. Commit ve push yapılmadı.

## 13. Açık P0/P1

- **Final P0 kapıları** Onaylı checkpoint, bağımsız temiz Windows kurulumu, gerçek bakım kararı ve aday kimliğinde tam regresyon.
- **Final P1 doğrulamalar** Fiziksel mobil, manuel ekran okuyucu ve plansız Redis kesintisinde grup cursor dayanıklılığı. Planlı checkpoint ve sentetik tam replay doğrulandı.

## 14. Final QA

Aynı SHA-256 kimlikli paketi ayrı Windows makinesinde kurun. Bağımlılık kilidi ve imaj eşliğini, ilk ve ikinci açılışı, gerçek tarayıcı akışını ve ayrı kurtarma hedeflerini aynı adayla sınayın. [Hedef takvim](V1_30_DAY_ROADMAP.md)

## 15. Kullanıcı onayı

Git checkpoint, canlı PostgreSQL bakım penceresi ve yerel sürüm etiketi ayrı onay bekler. Uzak gönderim ve üretim yayın kararı bu faz kapsamında değildir.

Ham test ve kurtarma kanıtları repo dışındaki `%LOCALAPPDATA%/AgNobet/v1-phase4a-20261129/` dizinindedir. Başarılı birleşik prova `clean-verified.json` dosyasında.

**V1 PHASE 4A READY FOR REVIEW**
