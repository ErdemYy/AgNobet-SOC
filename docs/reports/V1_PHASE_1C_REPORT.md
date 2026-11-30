# AğNöbet v1.0 — Faz 1C teslim raporu

**29 Kasım 2026 · yerel teslim hedefi 28 Aralık 2026.** Ölçümler 28 Kasım’da alındı. Faz 1A ve 1B ACCEPTED/CLOSED. Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç durumu

`main` başlangıçta `591e707489fac8b552f1bcbe0f1ebcdb05b0ff9e` üzerindeydi. 35 izlenen değişiklik, 4 izlenmeyen dosya ve boş index vardı. Mevcut yerel bağımlılıklar PostgreSQL 17.6 / Alembic `0011` ve Redis 8.2.11 / R9C idi. [Faz 1A](V1_PHASE_1A_REPORT.md) · [Faz 1B](V1_PHASE_1B_REPORT.md) · [Yol haritası](V1_30_DAY_ROADMAP.md) · [R9C](PHASE_5C_R9C_REPORT.md)

## 2. Git checkpoint

`c9b30d7` · `feat(v1): checkpoint deterministic PCAP acceptance and analyst investigation`

Tek yerel commit kullanıldı. Telemetry ve Overview’daki ilk kullanım durumları, URL filtreleri ve araştırma geçişleri aynı JSX bloklarını paylaşıyordu. Detections ve Incidents bileşenleri de ortak durum ve sorgu akışlarını içeriyordu. Tek commit iki fazın doğrulanmış çalışma ağacını aynen korudu. İzin listesinde yalnız 39 kaynak, test, script ve Markdown dosyası yer aldı. Staged blob’lar 14 bilinen gizli değere ve anahtar, token ve parola doğrulayıcısı imzalarına karşı tarandı. Eşleşme çıkmadı. Üç bağlantı dizesi çalışma anında üretilen sentetik kimliklere yapılan interpolasyondu. Staged whitespace kontrolü geçti. Git kimliği yapılandırılmadığından önceki commit’in kimliği yalnız bu komut için kullanıldı. Faz 1C çalışma ağacında ve index boş. [Checkpoint planı](V1_SAFE_CHECKPOINT_PLAN.md)

## 3. Değiştirilen kaynaklar

| Alan | Dosyalar |
| --- | --- |
| Başlatma | `scripts/desktop-launcher/Launch-AgNobet.ps1`, `README.md` (aynı dizinde) |
| Sorgular | `apps/api/src/agnobet_api/` altında `telemetry.py`, `incidents.py`, `visualization.py`, `detection_models.py` |
| Oturum ve servis hazırlığı | `apps/api/src/agnobet_api/` altında `auth.py`, `auth_routes.py`, `readiness.py`, `routes.py` |
| Şema | `apps/api/migrations/versions/0012_detection_evidence_index.py` |
| Web | `apps/web/src/lib/utc-range.ts`, `telemetry.ts`, Telemetry filtre ve liste bileşenleri ile TR/EN sözlükleri |
| Doğrulama | Orbital/API zaman sınırı, migration başı, ingest kalıcılığı, Telemetry istemcisi ve masaüstü/mobil Playwright testleri |

## 4. Yerel başlatma

Başlatıcı yerel Docker Desktop Linux motorunu, PostgreSQL ve güvenli Redis healthcheck’lerini, API readiness’i ve BFF üzerinden giriş sayfasını doğrular. Çalışan servisleri kullanır. Duran container’ı aynı kimlik ve volume’lerle açar. Eksik Redis’i yalnız R9C Redis-only Compose ve mevcut incelenmiş harici volume’lerle başlatır. 3000/8000 port çakışmasında portu, şema uyuşmazlığında migration adımını bildirir. Compose hatalarında önceden tanımlı kısa mesajlar kullanır. Yerel adres **http://127.0.0.1:3000**. Mevcut kısayol kullanılır. [Başlatıcı kılavuzu](../../scripts/desktop-launcher/README.md)

## 5. Sorgu performansı

PostgreSQL 17.6 üzerinde izole sentetik veri kullanıldı. Faz 1A PCAP zinciri, gözlem, tespit ve vaka satırları çoğaltılarak iki ölçeğe çıkarıldı. A veri seti 25.330 gözlem, 2.416 tespit, 603 vaka ve 2.408 vaka üyeliği içerdi. B veri setinde bu sayılar 149.330, 14.816, 3.703 ve 14.808 idi. Her ölçekte önce `c9b30d7` / `0011`, ardından Faz 1C / `0012` kullanıldı. Analist uç noktalarının gönderdiği SQL ve bağ değerleri `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` ile ölçüldü. Tablodaki milisaniye değerleri, ölçülen veri sorgularının bir ısınma ve üç tekrar sonrası medyanlarının toplamıdır. HTTP, tarayıcı ve ağ süreleri kapsam dışı. Bu veri dağılımı kurumsal yük kapasitesini doğrulamaz.

| İş yükü | A, önce → sonra (ms) | B, önce → sonra (ms) | Sonuç ve plan |
| --- | ---: | ---: | --- |
| Gözlem → tespit | 3,213 → 0,335 | 18,009 → 0,564 | 1 tespit. Tespit tablosu tam taramasından GIN bitmap taramasına geçti. Sayfa sıralaması 1 satırda. |
| Tespit → vaka | 0,317 → 0,309 | 0,343 → 0,394 | 1 vaka. `ix_incident_signals_signal` ve birincil anahtar okumaları. Offset 1 boş. |
| Vaka → delil | 0,380 → 0,504 | 0,485 → 0,659 | 2 üye tespit ve 122 aday delil satırı. Üyelik ve gözlem birincil anahtarları kullanıldı. Tek UUID dizi parametresi bağ sayısını sabitledi. |
| Overview · Telemetry | 70,398 → 21,719 | 237,128 → 149,049 | Sayılar eşit. Altı kapsamlı gözlem sorgusu tek toplama sorgusuna indi. Faz 1C’de toplama 12 satır verdi. Son çalışma sayısı `ix_obs_run` ile ayrı okundu. |
| Overview · Tespit | 7,553 → 7,782 | 48,445 → 46,995 | Toplam sayaç eşit. Kapsamlı sayım taramaları devam ediyor. |
| Overview · Vaka | 3,721 → 2,909 | 15,083 → 14,954 | Açık vaka sayıları 603 ve 3.703. Kesin sayım taramaları ve son 10 değişiklik korundu. |
| Orbital · Vaka, sayfa 1 | 384,225 → 0,956 | 2.261,694 → 1,170 | B’de önce HTTP 503, sonra HTTP 200. Faz 1C’de 2 gözlem ve cursor. Tam gözlem taramasının yerini vaka üyeliği üzerinden PK okumaları ve adaylarla sınırlı top-N sıralama aldı. |
| Orbital · Vaka, sayfa 2 | 1,898 → 0,999 | 9,606 → 1,083 | 2 farklı gözlem. B’de cursor sıralaması için `ix_obs_observed_id`, iki ölçekte ilişki yüklemesi için GIN kullanıldı. |
| Orbital · Önem filtresi | 2.877,492 → 42,889 | >6.000 → 320,912 | A’da 50 gözlem. B’de önce HTTP 503, sonra HTTP 200 ve 50 gözlem. Tahmini eski B planında iki büyük tablonun taraması ve sıralama var. Yeni planda tespit dizileri bir kez açılıyor ve aday gözlemler PK ile okunuyor. |
| Orbital · Genel sayfa | 4,600 → 4,653 | 26,342 → 25,310 | 50 gözlem, 5 tespit bağı ve 5 vaka üyelik satırı. Gözlem sayfası `ix_obs_observed_id` ile açıldı. Genel ilişkiler için plan iki ölçekte de tespit tablosunu taramayı seçti. |
| Telemetry · Sayfa 1 ve 2 | 0,238 → 0,229 | 0,276 → 0,235 | Her sayfada 50 farklı kayıt. Anahtar tabanlı sayfalama `ix_obs_observed_id` kullanıyor. Ayrı sort yok. |

Orbital’in 2 saniyelik sorgu bütçesi korundu. B’deki eski vaka sayfasının süresi, API’nin çalıştırabildiği ilk iki SQL ifadesinin tek bağımsız ölçümüdür. İkinci sayfayı doğrulamak için ilk cursor, sentetik çoğaltmaları dışarıda bırakan açık tarih üst sınırıyla alındı. Eski B önem sorgusunun bağımsız ölçümü 6 saniyede durduruldu. O satır için tahmini plan ve timeout kaydı, diğer sorgular için gerçekleşen satır, düğüm, buffer ve süre bilgileri mevcut. Ham sentetik planlar `%LOCALAPPDATA%/AgNobet/v1-phase1c-20261128/plans-final-*.json` altında.

## 6. SQL ve indeks iyileştirmeleri

- Gözlem kimliğiyle tespit araması mevcut kesin `@>` koşulunu, Orbital ilişki yüklemesi mevcut `&&` koşulunu kullanır. `0012` ikisine de GIN UUID dizi indeksi ekler.
- Tespit → vaka üyeliğinde mevcut ters `signal_id` indeksi ve vaka görünürlük koşulları kullanılır. Vaka delilleri tek UUID dizi parametresiyle gözlem tablosuna bağlanır.
- Telemetry Overview özeti toplam, sentetik toplam, zaman sınırları ve dağılımları tek `GROUPING SETS` sorgusunda hesaplar. Protokol ilk 10’u SQL’de seçilir. Vaka ve tespit sayaçları mevcut görünürlük kapsamındaki tam sayımları kullanır.
- Orbital vaka ve önem sorguları ayrı ayrı görünür tespitlerden aday gözlem kimliklerini çıkarır. Gözlem görünürlüğü, zaman filtresi, sabit bağlayıcı sıralama ve cursor uygulanır.
- Yerel geliştirme readiness’i, sadece indeks ekleyen `0012` için `0011` şemasını da kabul eder. Üretim ve test profilleri Alembic başını ister. Daha eski şemalar uyumsuzluk olarak bildirilir.

## 7. UTC ve zaman filtreleri

Telemetry formu UTC girilmesini ister. Paylaşım URL’si UTC ISO 8601 değeri taşır. Açık ofsetli URL değerleri aynı UTC anına çevrilir. Form altında tarayıcının yerel saat karşılığı IANA saat dilimi ve ofsetiyle gösterilir. Ofsetsiz eski URL’lerde aralık uyarısı gösterilir ve liste isteği gönderilmez. Başlangıç ve bitiş isteğe bağlı ve dahildir. Eşit sınırlar tek bir anı seçer. Ters aralık ve takvimde olmayan tarihler reddedilir. API’nin UTC kontratı korunmuştur.

Playwright’ta aynı URL ve aynı oturum İstanbul ile New York’ta aynı sıralı gözlem kimliklerini verdi. Vitest’te New York’un 1 Kasım 2026 geri geçişindeki iki 01.30 girdisi `05:30Z` ve `06:30Z` olarak ayrı kaldı. API testi eşdeğer UTC/ofsetli sınırların aynı kayıtları kapsadığını ve ters aralığın 422 verdiğini doğrular.

## 8. Kesinti ve toparlanma

Windows PowerShell 5.1 provası ayrı Compose projesi, portlar, runtime dizini ve sentetik R9C profili kullandı. Docker Engine açıkken hazır şemalı durdurulmuş PostgreSQL, eksik Redis container’ı ve kapalı uygulama ile başlandı. Temiz Windows kurulumu ve kapalı Docker Desktop’tan açılış final QA kapsamında. Ölçüm ve başlatıcı çıktıları `%LOCALAPPDATA%/AgNobet/v1-phase1c-20261128/` altında.

| Senaryo | Gözlenen sonuç |
| --- | --- |
| A. Temiz başlangıç | Güvenli Redis-only Compose harici test volume’leriyle Redis’i oluşturdu. PostgreSQL, API ve web hazır. **24,234 sn**. |
| B. İkinci başlatma | Aynı API ve web süreç kayıtları, aynı container kimlikleri ve başlangıç zamanları. **3,547 sn**. Yabancı port dinleyicisi port numarasıyla ve çıkış kodu 1 ile bildirildi. |
| C. PostgreSQL kesintisi | BFF readiness 503. Oturum doğrulaması güvenli HTTP 503. |
| D. Redis kesintisi | BFF readiness 503. Mevcut analist oturumu PostgreSQL’deki Telemetry kayıtlarını okumaya devam etti. |
| E. Toparlanma | İki ayrı kesintide de readiness yeniden HTTP 200. PostgreSQL, Redis, API ve web kapatılıp aynı izole volume’lerle açıldığında yeniden hazır olma **22,265 sn**. |
| F. Oturum | Yeniden başlatma sonrası geçerli oturum korundu. Etkin istekte idle süre yenilendi. Süresi geçen oturum HTTP 401 aldı. |
| G. Yönetim yetkisi | Analist hesabıyla yönetim okuma ve yazma istekleri HTTP 403. |
| H. PCAP tekrar işleme | `--reuse-existing` mevcut çalışmayı kullandı. 1.330 kalıcı gözlem ve tekrar teslim dahil 1.331 stream kaydı sabit kaldı. |
| I. Vaka kalıcılığı | Analist notu ve `investigating` durumu tam yeniden başlatmadan sonra bulundu. |

İlk kesinti testinde PostgreSQL duraklatılınca oturum doğrulama API’si HTTP 500 verdi. Oturum ve giriş işlemlerinin veritabanı adımları mevcut bağımlılık süresiyle sınırlandı. Veritabanı hataları güvenli `503 auth_unavailable` yanıtına çevrildi.

## 9. Frontend ve backend testleri

- TypeScript, Next production build, hedefli ESLint ve Ruff kontrolleri geçti. Altı dosyada **104 Vitest** geçti.
- Gerçek PostgreSQL ve Redis ile **32** motor/kalıcılık/stream, **64** API/yetki/migration ve **27** oturum testi geçti. Son Orbital ve şifreli sentetik geri yükleme odak koşusunda **12**, readiness ve şema uyumu koşusunda **11** test geçti. Bu koşular arasında ortak testler var.
- Edge/Chromium’da **2 Playwright** araştırma senaryosu, 1440 ve 390 pikselde geçti. Yükleme göstergesi korundu. Telemetry liste isteği ağ hatasından ayrı zaman aşımı mesajı ve yeniden deneme sunuyor. Filtre değişince eski sayfa isteği iptal ediliyor.

## 10. PCAP ve analist regresyonları

Faz 1A kabulü `data/v1-acceptance/89363453dc1c.json` ile geçti. 1.330 gözlem, 16 tespit ve 3 vaka doğrulandı. Replay yeni tespit veya vaka üyeliği oluşturmadı. Analist akışı Overview → Telemetry → Detections → Incidents → Orbital geçişlerini, vaka işlemlerini, yenilemeyi ve çıkıştan sonra erişim reddini doğruladı.

## 11. Korunan veri ve servisler

Mevcut PostgreSQL ve Redis container kimlikleri, başlangıç zamanları ve volume’leri korundu. `0012` yalnız izole test veritabanlarına uygulandı. Mevcut geliştirme PostgreSQL’i `0011` üzerinde kaldı. API ve BFF readiness bitişte HTTP 200. Mevcut R9C ACL ve credential’ları, masaüstü kısayolu ve uygulama verileri korundu. GitHub push, geçmiş değişikliği, yayın, canlı yakalama, public ingestion ve uzak sensör kullanımı yapılmadı.

29 Kasım’daki devam oturumunda aynı PostgreSQL ve Redis container’ları sağlıklıydı. Başlatıcı bu servisleri kullandı ve kapalı API ile web süreçlerini açtı. İki readiness adresi de HTTP 200 verdi. Başlatıcı günlüğü `%LOCALAPPDATA%/AgNobet/v1-phase1c-20261128/launcher-resume-20261129.log` altında.

## 12. Açık P0/P1 maddeleri

Hedefli kabulde açık P0 bulunmadı. P1 olarak mevcut geliştirme veritabanındaki performans indeksinin onaylı bakımda devreye alınması ve 28 Aralık için temiz makine kurulumu ile final regresyonu açık. Daha büyük, farklı veri dağılımlarında Orbital genel ilişkileri ve tam sayaç sorguları ayrıca ölçülmeli.

## 13. Kullanıcı manuel QA

1. İzole PCAP kabulünü depo kökünde `uv run --locked python -m scripts.v1_local_acceptance` ile çalıştırın. `PASSED` ve kanıt yolunu kontrol edin.
2. Mevcut kısayolu iki kez açın ve aynı adresin hazır olduğunu kontrol edin. Performans indeksinin mevcut `0011` veritabanında etkinleşmesi için `0012` geçişini onaylı bakım adımına alın.
3. Telemetry’de UTC aralığı girin. URL’yi farklı saat dilimli bir Chromium oturumunda açarak yerel saat etiketlerini ve aynı sonuç sırasını kontrol edin. Ters aralık uyarısını deneyin.
4. Bir QA vakasında not ve durum kaydedin. İzole ortamda servisleri yeniden başlatıp aynı kayıtları ve analist hesabının yönetim reddini doğrulayın.

## 14. Faz 2 önerisi

Önce Faz 1C incelemesini ve onaylı yerel şema bakımını tamamlayın. Ardından Faz 2 için yol haritasındaki temiz kurulum ve final regresyon kapılarını planlayın. Phase 5C BLOCKED. Production NO-GO.

V1 PHASE 1C READY FOR REVIEW
