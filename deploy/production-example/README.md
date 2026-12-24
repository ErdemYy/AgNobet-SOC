# Güvenli dağıtım hazırlığı — çalıştırılmamış örnek

Bu dizin production GO değildir. Developer Compose değişmedi. Varsayılan
profil servis açmaz; `reviewed-example` bile host portu yayımlamaz. `docker
compose ... up`, push veya deploy bu fazda çalıştırılmadı. Yalnız image build,
network-none smoke ve yapılandırma doğrulaması yapıldı.

API non-root UID 10001, read-only, capsiz, no-new-privileges; DB/queue ağları
internal ve ayrıdır. Docker socket API'ye verilmez. Log boyutu/adedi ve kaynak
bütçeleri tanımlıdır. Restart `no`: bu inceleme örneği servis açılışını otomatik
tekrarlamaz. Gerçek servis restart/HA politikası işletim incelemesi gerektirir.

`AGNOBET_DEPLOY_SECRETS_DIR` yalnız mutlak, korumalı bir dizin yoludur. API
yalnız kendi iki URL dosyasını; PG yalnız bootstrap password; Redis ACL ve
health rolüne ait ayrı password alır. Secret değerleri örnekte bulunmaz.
Linux'ta API URL dosyalarını UID 10001 için 0400/0600 hazırlayın; Compose
file-backed secret uid/mode davranışı host'a göre ayrıca doğrulanmalıdır.
Dosya okuyucu uygunsuz izinlerde başlamayı reddeder. Health ACL kullanıcısı
`health` yalnız PING yetkisi taşımalıdır; anonim erişim kapalı olmalıdır.

Bootstrap PG kimliği API kimliği değildir. ADR-013 rol ayrımı, migration owner,
runtime grants ve Redis ACL operatör tarafından provision edilmeden örnek
hazır sayılmaz. Migration otomatik startup işi değildir; ayrı migrator hesabı,
backup, schema rehearsal ve head doğrulaması gerekir. Volume sahipliği
(PG Alpine UID 70, Redis UID 999) başlatmadan önce doğrulanmalıdır.

TLS sonlandırıcı ve public frontend bu örnekte yoktur. Proxy headers devre dışı;
bir proxy IP'si loopback kimliği yapılarak local erişim sınırı aşılmaz. Gerçek
TLS edge, CA, Redis/PG network TLS, image CVE kapısı, harici secret manager,
backup mounts/escrow, disk/health alarmı ve off-host audit production blockers'dır.
Backup secret'ları API'ye bağlanmaz. Kalıcı volumes kendi başına backup değildir.

Image digest'leri sabittir; güncellik/CVE incelemesi ayrıca gerekir. CI image
build + HIGH/CRITICAL Trivy kapısı içerir; hiçbir advisory ignore edilmez.
Yerel scanner socket'i yalnız operatör aracıdır; container'a read-only socket
mount'u Docker API üzerinde yetki sınırı oluşturmaz. Production uygulamasına
aynı erişim verilmemelidir.

## Phase 5C-R — 19 Kasım 2026

Kabul hâlâ BLOCKED, production NO-GO. [Remediation raporu](../../docs/reports/phase-5c-remediation.md)
ve [CVE/digest/SBOM envanteri](../../docs/reports/phase-5cr-image-findings.json)
güncel kanıttır. Eski Phase 5C raporları tarihsel ilk taramayı korur.

Repo kökünden yalnız image hazırlamak için:

```powershell
docker build -f deploy/production-example/Dockerfile.api -t agnobet-api:prepared .
docker build -f deploy/production-example/Dockerfile.postgres -t agnobet-postgres:17.12-runtime .
docker build -f deploy/production-example/Dockerfile.redis -t agnobet-redis:8.2-runtime .
docker build -f deploy/production-example/Dockerfile.zeek-ubuntu --target runtime-minimal -t agnobet-zeek:9.0.1-runtime .
docker build -f deploy/production-example/Dockerfile.suricata -t agnobet-suricata:8.0.8-runtime .
```

Engine varsayılanları bu yerel etiketleri kullanır; ilk kullanımdan önce build
gerekir. `Dockerfile.zeek-ubuntu` Zeek'i kaynaktan ve Node.js olmadan derler (ilk seferde 30-60 dakika).
Üreticinin hazır dosyasını kullanan `Dockerfile.zeek` yalnız karşılaştırma içindir: 24 Aralık 2026
taramasında 5 CRITICAL/131 HIGH, çoğunun düzeltmesi yok. Güncel sayılar CI'daki taramadan okunur.
Zeek label'ı güvenli kabul edilmiş bir image anlamına gelmez. Her yeni build'in
paket envanteri ve digest'i yeniden doğrulanmalıdır; OS repository snapshot'ı
sabitlenmiş ve imzalı yayın provenance'ı hazırlanmış değildir.
PostgreSQL image'i gosu içermez; UID 70 veri/socket dizinleri önceden doğru
sahiplikle hazırlanmalıdır. Root ile başlatma desteklenmez. CI ayrı tmpfs DB
kullanır; development Compose/volume otomatik yükseltilmez. Restore testi aynı
major 17 içinde yapılmıştır. Gerçek deployment owner/migrator/runtime grant'leri
ayrıca provision/doğrulama gerektirir.
