# AğNöbet RC2 — Bağımsız Windows kabul matrisi

30 Kasım 2026 · **BLOCKED / ENVIRONMENT REQUIRED**

Aday `Agnobet-1.0.0-rc.2-rc-review.zip` · SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` · checkpoint `899eb486c876b1bef73df699e1fc4a7079c294c5`.

## Koşu bilgisi

| Alan | Mevcut gözlem / hedefte doldurulacak |
| --- | --- |
| Gözlenen sistem | Mevcut geliştirme hostu, Windows 11 Home Single Language build 26300. Salt okunur kontrol. |
| Gözlenen çalışma zamanı | Python 3.12.16, uv 0.13.9, Node 26.13.1, pnpm 12.6.0, Docker Desktop CLI 4.100.1, Engine 29.9.3 Linux amd64, Compose 5.7.1. |
| Bağımsız hedef, sahiplik ve yetki | Sağlanmadı. Hedefte makine/VM için gizli bilgi içermeyen ad, operatör onayı, OS sürümü ve mimari kaydedilecek. |
| Hedef çalışma zamanı | Hedefte Python, uv, Node, pnpm, Edge, Docker Desktop, Engine ve Compose sürümleri ile dört imaj digest’i kaydedilecek. |
| Hedef izolasyon | Hedefte ayrı OS, yerel Docker data root, yeni volume’ler, ayrı QA dizini ve bağımsız yapılandırma doğrulanacak. |
| Hedef süre ve çalışma kimliği | Hedefte başlangıç/bitiş, saat dilimi, geçen süre ve izole Compose proje etiketi kaydedilecek. |
| Bu fazın kanıt dosyaları | `immutable-rc2-proof.json` ve `host-scope.json` aktarım paketinde, servis başı/sonu metadata yerel kanıt dizininde. |

Bir kayıt için `PASS`, `FAIL`, `BLOCKED` veya `NOT TESTED` yazın. Hedef kanıt sütununa dosya adı ve ilgili JSON alanı veya redakte edilmiş görüntü kimliği ekleyin. Arşiv ve checkpoint kontrollerinin PASS’i salt okunur mevcut host doğrulamasına aittir.

| Kontrol | Faz 4G durumu | Hedefte kabul ve kanıt |
| --- | --- | --- |
| ZIP SHA-256, harici checksum ve 951 üye | PASS | Taze hedefte yeniden doğrulayın. `zip-verify.json` |
| Git checkpoint ve CRLF/LF eşliği | PASS | `immutable-rc2-proof.json`. ZIP’i test kaynağı olarak kullanın. |
| Sürüm, kilitler, sekiz model, 0012, güvenli kurulum/recovery | PASS | Hedefte manifest, `preflight.json` ve `install-rehearsal.json`. |
| Bağımsız Windows 11, ayrı Docker ve veri izolasyonu | BLOCKED | `target-environment.json` ve operatör kaydı. |
| Kilitli temiz kurulum, dört sabit OCI imajı | NOT TESTED | Araç sürümleri, araçların çıkış kodları, pin’ler ve boş dizin kanıtı. |
| Yeni PostgreSQL/Redis volume’leri, 0012, R9C, API/BFF readiness | NOT TESTED | `install-rehearsal.json` ve named rol/ACL/health kontrolleri. |
| Giriş, çıkış, analist ve admin yetkileri | NOT TESTED | İki sentetik rol, anonim 401, analist admin erişimi 403, admin başarısı ve çıkışla oturum iptali. |
| Overview, Telemetry, Detections | NOT TESTED | Sayaç, motor kaynağı, gözlem ve davranış tespiti ayrıntısı. |
| Incidents, Incident Detail, Orbital, Incident Management | NOT TESTED | Aynı vaka ID’si ve kanıt bağlantılarıyla zincir. Yeniden başlatmadan sonra vaka durumu ve sentetik not. |
| Intelligence | NOT TESTED | Yerel fixture sağlayıcı/indikator ayrıntısı veya belgelenmiş boş durum. Gerçek dış feed etkinleştirilmez. |
| Sensors, Sensor Detail | NOT TESTED | Yerel sentetik sensör, durum ve ayrıntı. Gerçek uzak sensör bağlantısı kullanılmaz. |
| ML Research | NOT TESTED | Model registry, bir sentetik inference ve araştırma niteliği. |
| Audit, User Management | NOT TESTED | Admin erişimi, sentetik kullanıcı işlemi ve audit olayı. Yeniden başlangıçta kullanıcı ve audit kaydı. |
| PCAP altın sayıları, API + DB + UI | NOT TESTED | 19.259 / 711 / 619 / 1.330 / 16 / 3. UI incelemesi öncesi ek canary kayıtlarını ayırın. |
| Replay, pending, lag ve iki dead-letter kuyruğu | NOT TESTED | Sıfır yeni kayıt. İki grupta pending/lag sıfır. İki DLQ boş. |
| API/web ve PostgreSQL/Redis kontrollü restart | NOT TESTED | Önce/sonra satır imzaları, stream/cursor/PEL, readiness, vaka, audit, kullanıcı ve oturum sürekliliği. |
| Ayrı Redis restore ve PostgreSQL 40 tablo/FK/GIN | NOT TESTED | `install-rehearsal.json` ve varsa `redis-upgrade.json`. |
| Docker kapalı, port dolu, PostgreSQL hazır değil, Redis hazır değil | NOT TESTED | Senaryo başına durum kodu, beklenen tanı ve toparlanma kanıtı. |
| Yanlış Redis imajı, eksik model, yanlış ZIP hash’i, eksik bağımlılık, şema uyumsuzluğu | NOT TESTED | Senaryo başına güvenli ret/engelleme ve temiz kopyada doğrulama. |
| Manuel ekran okuyucu | NOT TESTED | Ekran okuyucu ve sürüm, odak sırası, duyurular, diyalog ve Orbital statik alternatif. |
| Fiziksel mobil GPU | NOT TESTED | Cihaz/OS/tarayıcı, 3B, dokunma, fallback, uzun oturum, bellek/performans. |
| Gerçek güç kesintisi | NOT TESTED | Gerçek güç kaybı gözlemi ayrı koşu ve ayrı değerlendirme gerektirir. |

[Uygulama kılavuzu](../runbooks/V1_INDEPENDENT_INSTALL_QA.md)
