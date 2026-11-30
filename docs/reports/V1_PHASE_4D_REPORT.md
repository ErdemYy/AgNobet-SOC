# AğNöbet v1.0 — Faz 4D RC2 inceleme raporu

29 Kasım 2026 · Yalıtılmış Windows ve Docker Desktop provası

**V1 PHASE 4D RC2 READY FOR REVIEW**

**GO** · RC2 kaynak paketinin yerel incelemesi ve sentetik demo. **NO-GO** · Canlı bakım ve production. Phase 5C **BLOCKED**. Yerel v1.0 hedefi 28 Aralık 2026.

## 1. Aday kimliği ve kaynak

| Alan | Değer |
| --- | --- |
| Web / Python API | `1.0.0-rc.2` / `1.0.0rc2` |
| Dağıtım kapsamı | `rc-review`, çalışma ağacı overlay’i |
| Git tabanı | `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7` |
| Arşiv | `Agnobet-1.0.0-rc.2-rc-review.zip` |
| Tam ZIP SHA-256 | `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` |
| Payload SHA-256 | `bc9bfd25e1eec96d6bf26e6ffcac93d2d829ebd5b321b2e83b89835041f6fbb4` |

Başlangıç Git index’i boştu ve 111 değişmiş yol izin listesiyle birebir eşleşti. Fazlar arası ortak dosyalar ilk gruplarında son içerikleriyle korundu. Faz 4D, önceki 111 yoldan dokuzunu güncelledi. Bir vaka testi ve üç rapor ek checkpoint kapsamına girdi. Son Git index’i boş ve HEAD aynı. Checkpoint planındaki 115 yolun tamamı hash ile kayıtlı. [Checkpoint grupları ve komutlar](V1_RC2_TEST_MATRIX.md#git-checkpoint)

Başlangıçtaki 951 paket kaynağından 941’i bayt düzeyinde eşleşti. Sekiz model artefaktı önceki doğrulanmış hash’leriyle aynı. Var olan yerel PCAP fixture hash’i eşleşti. Altın kabul için ayrı geçici dizinlerde deterministik PCAP üretildi.

## 2. Redis imajı ve tedarik

Docker Hub’ın `docker.io/library/redis` deposundan `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` OCI manifesti doğrulandı. Manifest `amd64`, yerel imaj `linux/amd64`, çalışan binary `Redis server v=8.4.8` ve build `4a461b82230aee57`. OCI metadata’sında `8.4.8-alpine`, temel `alpine:3.22` ve kaynak revizyonu `e94aa08a9e3b50a1bd7fd44768dbac9c79a56ead` kayıtlıdır. Tedarik doğrulaması registry digest’i, kaynak metadata’sı, platform ve binary kapsamındadır. [Docker Official Image](https://hub.docker.com/_/redis) · [İmaj kaynak revizyonu](https://github.com/redis/docker-library-redis/tree/e94aa08a9e3b50a1bd7fd44768dbac9c79a56ead) · [Redis 8.4.8 sürümü](https://github.com/redis/redis/releases/tag/8.4.8)

## 3. Redis yükseltme, ACL ve geri dönüş

Faz 4C’nin saklanan kanıtı arşiv envanteri ve hash’lerden oluşuyor. O provanın AOF baytları geçici kaynakla birlikte kaldırılmıştı. RC2, aynı sentetik referansı sabit 8.2.11 imajında yeniden oluşturdu. 8.4.8 adayı bu provada alınan donmuş multipart AOF kopyasını ayrı Redis volume’ünde açtı. İzole PostgreSQL ayrı volume kullandı.

| Deney | Doğrulanan sonuç |
| --- | --- |
| 8.2.11 → 8.4.8 AOF | Beş kayıt, her ID’nin payload SHA-256 değeri, stream tipi ve TTL `-1` eşleşti. İki grupta cursor `4-0`, `entries-read=4`, lag 1. `2-0` ve `4-0` beta’ya ait, teslim sayıları 3 ve 1. Alpha ve beta consumer kayıtları korundu. |
| 8.4.8 yeni AOF | `6-0` eklendi. AOF rewrite, RDB snapshot ve yeniden başlatma sonrasında altı kayıt ve tüm grup/PEL karşılaştırmaları eşleşti. |
| Ayrı 8.2.11 geri dönüşü | Geçiş öncesi 8.2.11 RDB snapshot’ı bağımsız volume’de AOF kapalıyken açıldı. Beş kayıt, cursor’lar, PEL, TTL ve roller eşleşti. Kaynak arşiv provanın sonunda aynı baytlara sahipti. |
| Geri dönüşte yeni yazılar | `6-0` eski snapshot’ta bulunmadı. Yeni yazılar PostgreSQL ve üretici kaynaklarıyla uzlaştırılmadan geri dönüş ilerletilmez. Eksik veya değişmiş payload otomatik replay’i durdurur. |

İki AOF’un base RDB’si ve ayrı dump dosyaları `REDIS0012` başlığını taşıdı. Başlık eşitliği incremental AOF komutlarının ve ACL bağlamının geriye dönük uyumluluğu için yeterli kanıt sağlamaz. Geri dönüşte kullanılacak kopya, geçiş öncesi 8.2.11 snapshot’ıdır. Ayrı restore bu provada **PASS**. 8.4.8 dosyalarıyla 8.2.11’e sürüm düşürme kanıtı açık. [Kurtarma kılavuzu](../runbooks/V1_LOCAL_RECOVERY.md#redis-848-aday-doğrulaması)

Paketin Redis-only Compose dosyası, 8.4.8 ve yeni data/credential volume’leri ile çalıştırıldı. Container `healthy`, port loopback, ACL ve health dosyası salt okunur. Health PING geçti, INFO ve stream erişimi reddedildi. Named API stream okudu, yazma ve yönetim reddedildi. Named worker stream yazdı, grup işlemleri yaptı ve kapsam dışı yazma ile yönetim reddedildi. Anonim erişim ve rastgele parola ile `default` reddedildi. AOF restore’larında yükleme reddi veya truncate bildirimi yoktu. Named API readiness HTTP 200 verdi. Provalarda yeni sentetik parolalar kullanıldı. [R9C Compose](../../docker-compose.redis-secure.yml)

## 4. PostgreSQL 0012

RC2 temiz kurulumundaki 17.6 şemasından ayrı bakım kopyası oluşturulup `0011` eşdeğerine alındı. AES-256-GCM mühürlü logical backup ayrı rollback volume’ünde açıldı ve `0011` şeması ile satır imzaları eşleşti. Kontrollü indeks çakışması revizyonu ve satırları korudu. Çakışma kaldırılınca `0012` geçti. Yeniden başlatma sonrasında 40 tablo imzası eşleşti ve doğrulanmamış FK sayısı sıfırdı.

`ix_detection_signals_event_ids` GIN indeksi doğrulandı. Gözlem → tespit üyelik sorgusu küçük fixture’da doğal olarak `Seq Scan` seçti. `enable_seqscan=off` ile `Bitmap Index Scan` görüldü. `0012` bakım kopyasında yetkili Incident API üç vaka ve kanıt ayrıntılarını, Orbital API 1.330 gözlemi döndürdü. [Test matrisi](V1_RC2_TEST_MATRIX.md#izole-kabul)

## 5. PCAP, analist, sensör ve ML

Altın fixture SHA-256 `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. 19.259 paket işlendi. Suricata 711, Zeek 619 kayıt üretti. PostgreSQL’de 1.330 gözlem, 16 davranışsal tespit ve 3 vaka oluştu. Checkpoint’siz Redis proses duruşundan sonra AOF ile dönüşte stream ve PostgreSQL imzaları eşleşti. Tam replay 1.331 kopyayı tanıdı. Yeni gözlem, tespit veya vaka üyeliği sıfır. Persisters ve detectors için pending ve lag sıfır. İki dead-letter sayısı sıfır.

Paket kaynaklarından çalışan Next.js ve API üzerinde Overview → Telemetry → Detection → Incident → Orbital → Incident Management zinciri kalıcı sentetik verilerle Edge’de 390 ve 1.440 px’te doğrulandı. Yedi temiz kurulum smoke testi sensör hazırlığı, sensör kanıt bağlantısı, ML kanıt dönüşü ve Orbital context loss kontrollerini kapsadı. İki deneysel model kaydı ve hash doğrulaması ile bir inference geçti.

## 6. Regresyon ve arşiv bütünlüğü

| Koşu | Geçti | Hata | Skip |
| --- | ---: | ---: | ---: |
| Hedefli Python | 191 | 0 | 0 |
| Tam Python | 753 | 0 | 3 |
| Vitest, son ZIP | 568 | 0 | 0 |
| Tam Playwright | 187 | 0 | 0 |
| Temiz kurulum Edge smoke | 7 | 0 | 0 |

Python skip’leri Windows symlink izni ve opt-in iki dış istihbarat kontrolü. İlk Vitest koşusu 567 geçti ve bir timeline zamanlama hatası verdi. Test aynı iki sayaç beklentisini koruyarak ilk isteği bekleyecek şekilde düzeltildi. Son ZIP’ten Vitest bütünüyle tekrar geçti. İlk ve son RC2 ZIP arasında 949 payload dosyası bayt düzeyinde eşleşti. Değişen iki dosya zamanlama testi ve paketleyicinin izin listesiydi. Python ve Playwright tam koşuları ilk RC2 ZIP’ten bir kez çalıştırıldı. Son paketleme değişikliği 11 hedefli Python testi ve yeniden paketleme ile doğrulandı. TypeScript, ESLint, production Next.js build, mypy, Ruff ve Ruff format geçti. [Test matrisi](V1_RC2_TEST_MATRIX.md)

İki son üretim aynı tam ZIP SHA-256 değerini verdi. 951 payload dosyasının SHA-256 değerleri ve boyutları doğrulandı. İnceleme raporları dışarıda teslim edildi ve arşivin hash’ini referans alır. `uv sync --locked --all-packages` ile `pnpm install --frozen-lockfile` önbellekten başarılı. Manifest Redis 8.4.8, PostgreSQL 17.6, Suricata 8.0.8 ve Zeek 9.0.1 için sabit digest’leri, `0012` ve model hash’lerini kaydeder. R9C Compose, kurulum ve kurtarma kılavuzları arşivde yer alır.

Kaynak ve arşiv bilinen yerel kimlik bilgileri, SHA-256 verifier’ları, ACL ve parola hash biçimleri, seçili token ve özel anahtar kalıpları bakımından tarandı. Bulgu sıfır. `.env` çalışma dosyaları, gerçek yedekler, çalışma zamanı credential/ACL dosyaları ve PCAP arşiv kapsamı dışında. Tarama bilinmeyen keyfî parolaları veya Git geçmişini kapsamaz. Ayrıntılı kanıtlar `%LOCALAPPDATA%/AgNobet/v1-phase4d-20261129` dizininde.

## 7. Açık yayın kapıları ve karar

Aynı Windows 11 Home build 26300 hostunda temiz dizin, yeni volume’ler ve dinamik loopback portlarıyla kurulum ve yeniden başlatma geçti. PostgreSQL veya Redis duraklatıldığında BFF readiness 503, toparlandığında 200 döndü. Mevcut analist oturumu ikinci başlangıçta geçerliydi. Bağımsız Windows kurulumu, fiziksel mobil GPU, manuel ekran okuyucu ve gerçek güç kaybı **kanıtlanmadı**. `appendfsync everysec` altında gerçek güç kaybı son yazıları kaybettirebilir.

Geliştirme PostgreSQL’i 17.6 / `0011` ve Redis’i 8.2.11 / R9C. Container kimlikleri, imajları, başlangıç zamanları ve mount’ları karşılaştırıldı. Geçerliği süren ayrı onay kapıları Git checkpoint, gerçek Redis 8.4.8 geçişi ve gerçek PostgreSQL `0012` bakımıdır. Daybreak kullanılmadı. [Açık yayın kapıları](V1_RC2_OPEN_ISSUES.md)

**V1 PHASE 4D RC2 READY FOR REVIEW**
