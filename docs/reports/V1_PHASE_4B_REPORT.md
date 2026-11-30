# AğNöbet v1.0.0-rc.1 — Faz 4B

29 Kasım 2026 · Windows yerel inceleme · kaynak kapsamı `rc-review`

## Karar

**V1 PHASE 4B RC1 READY FOR REVIEW**

**GO** · doğrulanmış kaynak paketi ile yerel inceleme ve sentetik demo.

Karar yalıtılmış, çevrimdışı Windows incelemesini kapsar. Resmî v1.0 ve production için NO-GO. Phase 5C BLOCKED. [Açık işler](V1_RC1_OPEN_ISSUES.md)

## Aday kimliği ve Git

Web/ürün sürümü `1.0.0-rc.1`, Python API sürümü `1.0.0rc1` (PEP 440). Bağımsız şema, üretici ve model sürümleri veri kökenini korur. Paketleme Web ve Python metadata uyumunu denetler, Windows için güvenli yolları ve her üyenin boyutunu/SHA-256 değerini doğrular. Kaynak tabanı `c9b30d7`, çalışma ağacı overlay’i etkin ve Git index boş. Commit, tag veya push yapılmadı. [Checkpoint ve test matrisi](V1_RC1_TEST_MATRIX.md)

Arşiv `Agnobet-1.0.0-rc.1-rc-review.zip` ve dış `.zip.sha256` dosyasıyla teslim edilir. Paket tam arşiv SHA-256 değerini dış checksum’da, dosya başına hash’leri ve payload SHA-256 değerini `V1_LOCAL_MANIFEST.json` içinde taşır. Son kanıtlar `candidate-proof.json` ve `checkpoint-plan.json` dosyalarındadır.

Gerçek kullanıcı verisi, credential, özel anahtar, QA çıktıları ve çalışma zamanı yedekleri paket dışında. İki model için dörder artefakt ve kabul imajlarının OCI digest’leri doğrulandı. 940 kaynak yolunda 11 bilinen yerel değer ve anahtar/token kalıpları tarandı, eşleşme çıkmadı. Tarama Git geçmişi veya bilinmeyen her parolayı kapsamaz.

## Temiz Windows kurulumu

Windows 11 Home Single Language build 26300 üzerinde ZIP boş bir dizine çıkarıldı. Python 3.12.16, uv 0.13.9, Node 26.13.1, pnpm 12.6.0, Docker Desktop CLI 4.100.1, Linux amd64 Docker Engine 29.9.3 ve Compose 5.7.1 kullanıldı. `uv sync --locked --all-packages` ve `pnpm install --frozen-lockfile` başarılı. Mevcut paket ve OCI önbellekleri kullanıldı. PostgreSQL 17.6, Redis 8.2.11, Suricata 8.0.8 ve Zeek 9.0.1 sabit digest’lerinden çalıştı.

Yeni Compose projesi, yeni volume’ler ve dinamik loopback portlarıyla API ve production Next.js hazır oldu. İlk oturum, analist/admin yetkileri, kullanıcı işlemleri ve PCAP zinciri sınandı. Anonim BFF isteği 401, analist yönetim isteği 403, PostgreSQL veya Redis hazır değilken readiness 503 ve toparlanınca 200 döndü. İkinci başlangıçta önceki analist oturumu, PostgreSQL özeti ve checkpoint’li Redis state eşleşti. Ayrı Windows VM veya bilgisayara bu oturumda erişim sağlanamadı. [Windows kurulumu ve tanılama](../runbooks/V1_LOCAL_INSTALL.md)

## Regresyon ve PCAP

Python 753 benzersiz test topladı. 750 geçti, üçü skip, hata sıfır. OpenSSL katı doğrulaması için laboratuvar CA’ya SKI, uç sertifikalara AKI eklendi. İzole mTLS senaryoları düzeltme sonrası geçti. Üretim ayarı testi, HTTPS kökenini açık vererek Redis parola kontrolünü ayrı doğrular. Windows symlink ve opt-in iki dış istihbarat testi skip oldu.

TypeScript, ESLint, production Next.js derlemesi ve 568 Vitest testi geçti. Black-box Edge E2E 187 benzersiz testte 187 başarı ve sıfır skip verdi. İlk koşudaki sensör metni ve kanıt dosyası beklentileri güncellendi, Orbital’in yazı tipi yüklenirken etiket yerleşimi düzeltildi. Ayrı temiz kurulum provasında yedi browser smoke geçti. [Test matrisi](V1_RC1_TEST_MATRIX.md)

Sabit çevrimdışı fixture SHA-256 `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Aday 19.259 paket, Suricata 711 ve Zeek 619 satır, 1.330 kalıcı gözlem, 16 davranışsal tespit ve üç vaka üretti. Gösterge API sayaçları ve Orbital’in 1.330 kanıtı eşleşti. İlk tekrar teslim bir kopyayı eledi. Detector replay 16 mevcut tespit ve sıfır ekleme, korelasyon sıfır yeni üyelik döndürdü. İki grupta lag/pending ve iki dead-letter sayısı sıfırdı. Sonraki E2E hazırlığı ayrı küçük canary, yerel sentetik istihbarat ve deneysel ML fikstürleri kullandı. Altın sayaçlar bu eklemelerden önce alındı.

## PostgreSQL 0012

Sabit 17.6 imajıyla yeni veritabanına şema ve sentetik kayıtlar kuruldu. Ayrı bakım kopyası `0011` şemasına alındı. AES-256-GCM ile mühürlenen logical backup’ın hash’i doğrulandı ve boş rollback hedefinde `0011` şeması ve tablo imzaları eşleşti. Kontrollü indeks çakışması revizyon ve satırları korudu. Çakışma kaldırıldığında `0012` tamamlandı. İkinci başlangıçta 40 tablo imzası, FK kontrolleri ve 1.330 gözlemlik yetkili API sorgusu eşleşti. Küçük fixture üzerinde doğal plan Seq Scan seçti. Uygun koşulda GIN `ix_detection_signals_event_ids` için Bitmap Index Scan görüldü. [Kurtarma kılavuzu](../runbooks/V1_LOCAL_RECOVERY.md)

## Redis kalıcılık ve yeniden teslim

| Senaryo | Sonuç |
| --- | --- |
| A · Planlı duruş ve checkpoint | AOF rewrite + RDB snapshot sonrasında 1.331 stream satırı, hash, cursor, entries-read ve lag/pending eşleşti. |
| B · Proses SIGKILL | Önceki doğrulanmış checkpoint ile aynı 1.331 satır ve grup durumu. |
| C · Pending ile restart | Checkpoint’e dahil 1.332 satır ve her grupta bir pending ID sahibi ve teslim sayısıyla korundu. Ayrı checkpoint sonrası pending deneyinde payload korundu, PEL ve cursor geriledi. |
| D · Snapshot sonrası cursor ve SIGKILL | 1.333 satır ve stream hash’i eşleşti. İki cursor da 1.332’nci kayda döndü. İki grupta lag 1, pending 0. |
| E · Yeniden teslim ve tam replay | D sonrasında bir kopya, sıfır yeni gözlem/tespit/vaka. Checkpoint’siz tam koşuda 1.331 kopya, 1.330 kalıcı gözlem, 16 tespit ve üç vaka korundu. İki grup ve dead-letter temiz. |
| F · Ayrı arşivler | AOF+RDB ve yalnız RDB boş hedeflerinde 1.333 satır, hash, iki cursor, entries-read, lag/pending ve rol doğrulaması eşleşti. |

A–D’de kalıcı gözlem, tespit, vaka ve audit tablo özetleri eşleşti. E’de üç audit kaydının hash’i korundu. Detector checkpoint işlem sırasında güncellendi. F ayrı Redis volume’lerinde yapıldı ve PostgreSQL’e restore yazısı uygulanmadı.

Sentetik karşılaştırmada Redis 8.2.11 incremental AOF’a `XADD` ile birlikte `MULTI/EXEC` içindeki `XCLAIM` ve `XGROUP SETID` kayıtlarını yazdı. R9C yüklemesinde ACL LOG, bu iki iç komutun `default` bağlamında `multi` denetiminde reddedildiğini gösterdi. Ayrı kontrol koşusunda bu ret oluşmayınca cursor ve PEL korundu. Docker stop ile SIGKILL aynı yükleme davranışını gösterdi. Checkpoint AOF base RDB ve ayrı RDB snapshot cursor/PEL’yi taşır. [Redis 8.2.11 AOF yükleme kodu](https://github.com/redis/redis/blob/8.2.11/src/aof.c) · [EXEC ACL denetimi](https://github.com/redis/redis/blob/8.2.11/src/multi.c)

Kurtarma kılavuzu kaynak stream/ID uzlaştırması, eksik payload veya ileri cursor halinde işçileri durdurma ve kayıtlar tam olduğunda kontrollü replay adımlarını içerir. `appendfsync everysec` son yazılar için gerçek host/güç kesintisi riski taşır. Proses SIGKILL deneyi fiziksel güç kaybını kapsamaz. Replay mevcut kayıtları sınar. [Redis kalıcılık seçenekleri](https://redis.io/docs/latest/management/persistence/) · [Kurtarma kılavuzu](../runbooks/V1_LOCAL_RECOVERY.md)

## Orbital ve erişilebilirlik

Edge Chromium, başsız SwiftShader ve 1.440 px genişlikte önceki sentetik 24/180/500 gözlem yükleri tekrarlandı. Büyük sahnede 96 uç ve 160 ilişki vardı. 10 ölçümün ilk çizim medyanı/p95’i 372,9/445,0 ms, seçim 31,5/43,3 ms ve filtre 201,7/231,7 ms. API’nin 20 ASGI ölçümü medyan/p95 46,9/53,4 ms, SQL 15,2/18,2 ms. Faz 3B büyük sahne ilk çizim medyanı 363,1 ms, seçim 27,8 ms ve filtre 175,2 ms idi. Aday örnekleri diğer yerel regresyon işlerinin çalıştığı hostta alındı.

140,9 saniyelik reduced-motion oturumunda üç adet 45 saniyelik boşta aralık ve 15 statik → 3B geçişi yapıldı. Boşta üç aralıkta da sıfır frame. 16 renderer temizliğinde sıfır geometri ve texture kaldı. Zorunlu GC sonrası JS heap 8,08 → 9,80 → 10,13 → 10,28 MB. GPU proses çalışma seti 98,68 → 113,12 → 112,21 → 113,07 MB. Aynı prosesin private baytları 303,48 → 313,75 → 285,59 → 292,81 MB. Bu iki GPU proses metriği host RAM’idir. Donanım VRAM’i ölçülemedi. JS heap artışı bu süreyle eğilim olarak sınıflandırılamaz.

Axe 4.11.1, 17 sayfa × TR/EN × 375/1.440 px olmak üzere 68 sayfa görünümünde WCAG 2.0/2.1 A/AA kural setiyle sıfır ihlal bildirdi. Yatay taşma veya ana başlık hatası görülmedi. Klavye, dialog focus tuzağı ve geri dönüş, menü, reduced motion, zorunlu renkler, static fallback ve WebGL context loss/restore gerçek Edge otomasyonunda sınandı. Manuel ekran okuyucu ve fiziksel mobil testleri açıktır.

## İşletim ve kullanıcı kararları

Geliştirme servislerinin container kimliği, başlangıç zamanı ve bağlamaları son kontrolde karşılaştırıldı. PostgreSQL 17.6 üzerinde `0011` ve canlı Redis 8.2.11 R9C korundu. Yerel inceleme sonrası Git checkpoint için ayrı onay, bağımsız Windows erişimi ve gerçek `0012` bakım penceresi kararı gerekir. Fiziksel mobil GPU ve manuel ekran okuyucu doğrulamaları açıktır.
