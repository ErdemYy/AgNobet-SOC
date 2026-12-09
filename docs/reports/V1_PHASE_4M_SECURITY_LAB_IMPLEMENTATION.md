# AğNöbet v1.0 — Phase 4M izole laboratuvar uygulaması

**V1 PHASE 4M INFRASTRUCTURE PREPARED — EXECUTION BLOCKED**

1 Aralık 2026 · Kullanıcının onayı yerel Compose altyapısını, ayrı veri servislerini ve asgari sağlık denetimlerini kapsıyordu. `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` üzerinden dosyalar hazırlandı. Son preflight üç örnekte yaklaşık 4,24–4,28 GiB boş host RAM gördü. Phase 4L’deki 6 GiB kapısı altında kaldığı için `LAB_START_ALLOWED = FALSE`. Container, network, volume, secret veya kullanıcı oluşturulmadı. Phase 4N, motor analizi, trafik kaydı ve canlı bakım çalıştırılmadı. [Makine kanıtı](../../deploy/security-lab/acceptance-20261201.json)

## Uygulama kapsamı

Phase 4L tasarımı, tespit matrisi, test kartları ve akademik akış incelendi. Ürünün CLI, PCAP validator, Suricata/Zeek çalıştırıcısı, Redis stream/ACL ve PostgreSQL rol/migration sözleşmeleri kaynakta karşılaştırıldı. Repo kökünde Phase 4M dosyalarına kapsam uygulayan bir `AGENTS.md` bulunmadı. Doğrulanan ürün farkları, iki offline motorun mevcut CLI’da paralel çalışması ve Correlator’ın kalıcı tespitleri PostgreSQL’den tüketmesidir. Phase 4M bu giriş noktalarını değiştirmedi. [Lab tasarımı](V1_PHASE_4L_SECURITY_LAB_DESIGN.md) · [Tespit matrisi](V1_DETECTION_CAPABILITY_MATRIX.md) · [Test kartları](V1_SECURITY_LAB_TEST_CASES.md) · [Akademik akış](V1_ACADEMIC_DEMO_PLAN.md) · [PCAP pipeline](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [Correlator worker](../../apps/correlator/src/agnobet_correlator/worker.py)

| Teslim | İçerik |
| --- | --- |
| `deploy/security-lab/compose.yml`, `compose.env` | Sabit proje, digest pinleri, iç ağlar, lab volume’leri, salt okunur bind listesi ve servis sınırları. |
| `controller.py`, `secure-directory.ps1`, `reviewed-files.json` | Korumalı durum klasörü, ön kontrol, sahiplik doğrulaması, aşamalı başlatma ve yalnız lab container’larını durdurma. |
| `postgres-roles.sh`, `migrate.sh`, `redis.conf`, `target.py` | PostgreSQL bootstrap ve lab rollerinin kurulumu, mevcut Alembic ile `0012` işi, Redis ve sentetik HTTP sağlık fixture’ı. |
| `test_policy.py`, `acceptance-20261201.json` | Salt okunur policy testi ve ölçülen kabul/koruma verileri. |
| Dört Phase 4M Türkçe raporu | Uygulama, kabul matrisi, işletim ve Phase 4N hazırlığı. |

## Topoloji ve veri ayrımı

`agnobet-security-lab` çakışması bulunmadı. Compose iki ayrı `internal` bridge tanımlar. `data` ağında `postgres`, bir defalık `migrate` ve `redis`, `traffic` ağında `target` ve başlangıçta pasif `client` vardır. IPv4 `isolated` gateway modu, IPv6 ve host yayınlarının kapalı olması ve ayrıca çalışma zamanı üyelik/default route kontrolü tasarıma dahil. Docker socket, host ağı, privileged, harici volume ve port yayını bulunmaz. `target:8080/health` sentetik sabit gövdeyi HTTP/TCP üzerinden verir, tek sunucu ve kısa socket zaman aşımı kullanır, request verisi kaydetmez. Client kendi başına bağlantı kurmaz. Ayrıca kontrollü bir sağlık doğrulaması, yalnız `start` sonunda bu servise tek istek gönderir. [Compose](../../deploy/security-lab/compose.yml) · [Controller](../../deploy/security-lab/controller.py) · [Hedef](../../deploy/security-lab/target.py)

PostgreSQL `agnobet-security-lab_postgres-data` ve `agnobet_lab` kullanır. Ayrı `lab_bootstrap`, `agnobet_lab_migrator`, `agnobet_lab_runtime` hesapları ve ürünün `SET ROLE` sözleşmesi için yalnız lab DB’de `agnobet_owner_v1` vardır. Runtime’a şema oluşturma, audit güncelleme veya truncate yetkisi verilmez. Alembic işi yerel checkout’taki `0012` ile sınırlandırılmıştır. Redis `agnobet-security-lab_redis-data`, kapalı default erişim, `lab_health`, `lab_api`, `lab_worker` ve bağımsız stream namespace’i (`agnobet:lab4m:*`) kullanır. Ürün varsayılan stream ve DLQ anahtarları, ileride entegrasyon yapılacaksa lab profiliyle ayrı ayrı ayarlanmalıdır. [PostgreSQL bootstrap](../../deploy/security-lab/postgres-roles.sh) · [Migration rol sözleşmesi](../../apps/api/migrations/env.py) · [Redis](../../deploy/security-lab/redis.conf)

Sağlık, DB ve ACL secret’ları başarılı kapasite kapısından sonra üretilir. `%LOCALAPPDATA%/AgNobet/security-lab-4m` altında korumalı NTFS DACL, reparse denetimi ve Windows kullanıcı/SYSTEM sınırı uygulanır. Redis ACL dosyasında SHA-256 verifier yer alır. Düz parolalar yalnız gerekli ayrı dosyalarda, ilgili servise salt okunur bağlanır. Bu koşumda klasör açılmadığı için NTFS ve container mount erişiminin uçtan uca doğrulaması bekliyor. Canlı `.env`, bağlantı URL’si, veri ve credential dosyaları Compose’a aktarılmadı. [ACL aracı](../../deploy/security-lab/secure-directory.ps1) · [Kabul matrisi](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md)

## İmajlar ve kaynak bütçesi

Beş referans yerel cache’de Linux/amd64 olarak digest üzerinden doğrulandı. `pull_policy: never` ve explicit `--pull never` kullanılır. İmaj çekme veya build yapılmadı.

| Kullanım | Yerel imaj digest’i |
| --- | --- |
| PostgreSQL 17.6 Alpine | `ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Redis 8.4.8 | `35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` |
| Sabitlenmiş yorumlayıcı ve migration bağımlılıkları | `85769bb86713665f03e4a4f8c3fb12fb7ef1e290f917164033c1c4346a8399d6` |
| Suricata offline önkoşulu | `23ce8a329e7789affedb7127d23ec677a54f573686af8beace20a57872c1b7d8` |
| Zeek offline önkoşulu | `fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737` |

| Servis | RAM | CPU | PID |
| --- | --- | --- | --- |
| postgres | 512 MiB | 0,75 | 64 |
| migrate, tek sefer | 384 MiB | 0,50 | 64 |
| redis | 256 MiB | 0,50 | 64 |
| target | 96 MiB | 0,25 | 24 |
| client | 64 MiB | 0,25 | 16 |

Normal tepe dört çalışan container, 928 MiB ve 1,75 vCPU. Migration için temiz başlangıç tepe bütçesi 896 MiB. Her çalışan serviste 16 MiB `/tmp`, log başına 2 MiB ve iki dosya, sınırlı sağlık zaman aşımı ve otomatik restart kapalıdır. Faz 4L’nin kararlı 6 GiB boş host RAM kapısı korundu. Docker Desktop 29.9.3, Compose 5.7.1, daemon 16 CPU ve 7,38 GiB RAM bildirdi. Son WSL kullanılabilir RAM 6,62 GiB, host diski yaklaşık 220,6 GiB ve Docker diski yaklaşık 919,5 GiB boştu. CPU örnekleri %17/%15/%8. Lab container tüketimi ölçülmedi çünkü lab başlatılmadı. [Preflight ölçümleri](../../deploy/security-lab/acceptance-20261201.json)

## Açık riskler ve yayın durumu

| Öncelik | Durum |
| --- | --- |
| P0 | Host RAM kapısı kapalı. Yapılandırma geçti, ağ üyeliği, route, NTFS bind, DB/ACL, resource limit, gerçek sağlık ve çalışan stop kanıtı bekliyor. |
| P1 | `migrate` için pinlenmiş bağımlılıklar ile güncel `0012` çalışma zamanı birlikte denenmedi. API/UI ve tüketiciler compose kapsamına alınmadı. Demo runtime profilinin lab anahtarlarıyla tam uyumu ve RBAC test kullanıcılarının oluşturulması ayrı kapı. |
| P1 | RC2 beklenen PCAP hash’i kayıtlı. İncelenen yerel PCAP dosyaları farklı hash’lerde. Kaynağı doğrulanan RC2 dosyası yeniden erişilebilir olmadan A modu replay yapılmaz. |
| P2 | Phase 4L’de yerel DNS isteğe bağlıydı. Bu fazda eklenmedi. Test DNS’i ile API/UI ekranları için henüz canlı kanıt yok. |

PostgreSQL 17.6 / canlı Alembic `0011`, Redis 8.4.8/R9C, Git HEAD, RC2 ZIP ve model/backup hash’leri önce/sonra eşleşti. Phase 4K-T ve 4G **BLOCKED**, Phase 5C **BLOCKED**, resmî yerel v1.0 ve production **NO-GO**. [Kaynak koruması](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md) · [İşletim](V1_SECURITY_LAB_OPERATIONS_RUNBOOK.md) · [Phase 4N hazırlığı](V1_PHASE_4N_EXECUTION_READINESS.md)
