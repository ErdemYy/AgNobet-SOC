# AğNöbet — Format sonrası kurtarma raporu

**Denetim tarihi** 27 Kasım 2026, Europe/Istanbul  
**Son doğrulanabilir commit** Phase 5B, `79cc26c4262885b2e0171070c6e83d14624bcea8`  
**Diskteki durum** Phase 5C-R4’e kadar kaynak kod, hazırlık ve kanıt dosyaları mevcut  
**Faz kararı** Phase 5C **BLOCKED**, Production **NO-GO**

## Proje yolu, Git ve GitHub

- Windows Belgeler bilinen klasörü ve kayıt defterindeki `Personal` değeri `C:\Users\Erdem\Documents` yolunu gösteriyor. OneDrive mevcut. Belgeler klasörü OneDrive’a yönlendirilmemiş ve kontrol edilen OneDrive Belgeler klasöründe ikinci bir AğNöbet kopyası bulunmadı. Önceki `C:\Projeler\AgNobet` yolu mevcut değil.
- Proje `C:\Users\Erdem\Documents\AgNobet` altında. Burada `.git` bulunmuyor ve `git rev-parse --show-toplevel` başarısız oluyor. Aktif branch, HEAD, index, reflog ve kayıtlı `origin` URL’si yok.
- `__git_history__/agnobet-b34095dc.bundle` geçerli. Geçici bare repository’de `git bundle verify` ve `git fsck --full` başarılı oldu. Bundle 15 commit içeriyor. Hem `refs/heads/main` hem `HEAD`, 17 Kasım tarihli `79cc26c4262885b2e0171070c6e83d14624bcea8` commit’ine işaret ediyor. Commit başlığı `feat: establish controlled mTLS sensor ingestion foundation`. Dosya adındaki `b34095dc` nesnesi bundle’da bulunamadı.
- İncelenen 15 commit’te Phase 5C commit’i, başka branch, tag, erişilemeyen nesne, submodule gitlink’i, `.gitmodules` veya Git LFS pointer’ı bulunmadı. Geçici index üzerinden Phase 5B ile karşılaştırmada **35 izlenen dosya değişmiş, 167 dosya izlenmeyen** olarak göründü. Sayım bu rapordan önce yapıldı. Bundle, yeni kod, raporlar ve görseller 167 dosyaya dahil. Git’in yoksaydığı `data/`, secret dosyaları ve bağımlılıklar sayım dışında.
- GitHub CLI oturumu açıktı. Erişilebilen depo listesi, depo adı araması, `ErdemYy/AgNobet` sorgusu ve Phase 5B hash’iyle commit araması doğrulanabilir depo döndürmedi. GitHub bağlayıcısı da depo adı eşleştiremedi. GitHub’daki güncel HEAD ve varsayılan branch, yerel/uzak branch farkları ve eski bilgisayarda push edilmemiş başka branch olup olmadığı belirsiz.
- Kök `CLAUDE.md`, `apps/web/AGENTS.md`, README, [yol haritası](../roadmap/development-phases.md), [sistem mimarisi](../architecture/system-overview.md) ve [ADR-014](../adr/ADR-014-operational-hardening.md) incelendi. Kök `AGENTS.md` bulunmadı. Bundle Phase 5B teslimini gösteriyor. Kullanıcının verdiği son karar Phase 5B **ACCEPTED/CLOSED**. Yol haritası daha eski bir durumu, R4 raporu disk görüntüsünde bulunan daha sonraki kararı kaydediyor.

## Korunan kod, yedekler ve kayıp olabilecek işler

| Alan | Diskte bulunan |
| --- | --- |
| PKI ve sensör operasyonları | Sertifika süre ve durum hesabı, heartbeat’ten bağımsız görünüm, laboratuvar PKI ve güncellenmiş sensör operasyon API’si |
| Secret ve audit | Fail-closed dosya tabanlı secret yükleme, redaksiyon, audit checkpoint ve yönetim kontrolleri |
| Yedek ve süreklilik | AES-GCM arşiv ve restore ön kontrolleri, relay backoff ve reconciliation, receipt gözlemlenebilirliği, retention dry-run |
| SOC ve testler | TR/EN sertifika ve recovery görünümleri, backend hardening testleri, web birim ve E2E kaynakları, ekran görüntüleri |
| Dağıtım ve operasyon | Üretim Compose örneği, API/PostgreSQL/Suricata/Zeek Dockerfile’ları, Zeek R3/R4 adayları, PostgreSQL cutover ve credential rotation hazırlığı |

- [Phase 5C teknik raporu](phase-5c-technical-report.md), [remediation](phase-5c-remediation.md), [devam notu](phase-5cr-resume.md), `Continuation 2` kayıtları, [R3 runbook](phase-5cr-r3-operations-runbook.md) ve [R4 sonuçları](phase-5cr-r4-results.md) mevcut. `Continuation 2` dosyaları, R2 olarak anılan ikinci iyileştirme turu için eldeki kayıtlar. JUnit XML, JSON, SBOM, tarama, görsel QA ve crash/restore kanıtları da var.
- `data/phase5cr/20261119/initial-tree` arşivindeki **159/159** dosya, `initial-files.json` SHA-256 kayıtlarıyla eşleşti. Aynı 159 yol güncel kaynak ağacında da var. **148** dosya arşivle birebir eşleşiyor, **11** dosya farklı. `initial.diff`, R4 başlangıç patch’i ve önceki rapor kopyaları kaynak kurtarma için kullanılabilir. Karşılaştırma, 11 dosyanın hangi turda değiştiğini tek başına göstermiyor.
- `data/` altında **15 PCAP**, **14 `.dump`**, bir şifreli arşiv, laboratuvar PEM/KEY materyali ve eski çalışma profilleri bulundu. Phase 5B kanıt ZIP’i okunabiliyor ve iki PCAP içeriyor. R4 PostgreSQL fiziksel arşivinin SHA-256 değeri tarihsel JSON kaydıyla eşleşti. Arşiv listesinde `PG_VERSION` ve WAL girdileri görüldü. Restore yapılmadı. Eski DB kayıtları, kullanıcı parolaları, enrollment token’ları ve anahtarların çalışır durumda olup olmadığı doğrulanmadı. PCAP’lerin sentetik veya yetkili kayıt sınıflandırması için ilgili manifest esas alınmalı.
- Kaybolmuş olabilecek işler bundle dışındaki branch/reflog/stash, arşivlenmemiş uncommitted dosyalar ve R4 sonrasındaki değişiklikler. Eski Docker volume ve image’leri bu Engine’de görünmüyor. Mevcut R4 dosyaları, eski çalışma ağacının eksiksiz kurtarıldığını kanıtlamıyor.

## Geliştirme araçları ve bağımlılıklar

| Bileşen | Gereksinim ve mevcut durum |
| --- | --- |
| Git / GitHub CLI | Git 2.56.1 ve oturum açık GitHub CLI çalışıyor. Git LFS komutu yok ve incelenen bundle için gerekmiyor. |
| Python / uv | Proje Python ≥3.12 ve uv ≥0.12 istiyor. CI Python 3.12 kullanıyor. Varsayılan Python 3.14.10, uv 0.13.9. API kurulumunda mevcut CPython 3.12.16 seçildi. |
| Backend | Proje kökünde `.venv` oluşturuldu. API, schema ve geliştirme araçları kilitli sürümlerden kuruldu. `uv pip check` 58 pakette başarılı. Yorumlayıcı AFET360 klasöründeki mevcut Python 3.12 kurulumuna bağlı. Bu yorumlayıcı taşınırsa `.venv` yeniden oluşturulmalı. Ingest, detector, correlator, intel ve ML paketlerinin tamamı kurulmadı. |
| Node.js / pnpm | Node 26.13.1, ≥24 koşulunu karşılıyor. CI 24.x kullanıyor. PATH’teki pnpm 11.25.0. Pinli **12.6.0**, resmî npm registry üzerinden `npm exec` ile çalıştırıldı. Global sürüm değiştirilmedi. |
| Frontend | `node_modules` yoktu. Pinli pnpm, 528 lockfile girdisini tedarik zinciri politikalarına göre doğruladı. Frozen kurulum 434 paket ekledi. TypeScript kontrolü geçti. |
| Docker / WSL | Desktop 4.100.1, Docker istemci ve Linux Engine 29.9.3, Compose v5.7.1. README, Docker 29.x ve Compose v2 komut biçimini kullanıyor. Denetimde gereken komutlar kurulu sürümle çalıştı. WSL 3.0.5.0 ve Docker dağıtımı WSL2. |
| PostgreSQL / Redis | Host CLI veya servisleri bulunmadı. Proje PostgreSQL 17.6 Alpine ve Redis 8.2 Alpine’ı Compose ile sağlar. Image’ler yerel Engine’de bulunmadı. |
| Suricata / Zeek | Host’ta ve yerel image envanterinde yok. Çevrimdışı analiz için README, Suricata 8.0.8 ve Zeek 9.0.1 image’lerini tanımlıyor. API ve web başlangıcı için gerekmiyor. |
| Graphify | Çalıştırılabilir komut ve uv tool kurulumu yok. `graphify-out/graph.json` ve rapor mevcut. CLAUDE ile Phase 0 raporu sorgu/güncelleme komutlarını ve eski 0.9.90 sürümünü veriyor. Doğrulanabilir paket kurulum komutu bulunmadığı için CLI kurulmadı. |

## Environment, servisler ve migration

- Kök `.env` ve `.env.local` dosyaları mevcut. `.env.example` ile değişken adları karşılaştırıldı ve API ayarları yüklenebildi. `.env.local` aynı Redis URL değişkenini iki kez tanımlıyor. Etkin Redis portu loopback **6380**. Temel `.env` tek başına kullanıldığında Compose portu **6379**. Etkin PostgreSQL hedefi loopback **5432**. API ve worker Redis hedefleri loopback. R4’te kaydedilen credential olayı nedeniyle eski profiller yeni DB kurulumu için kullanılmamalı.
- Docker Engine başlangıçta erişilemezdi ve denetim sırasında hazır duruma geçti. `desktop-linux` üzerinden erişim doğrulandı. AğNöbet adına veya proje etiketine bağlı container ya da volume ve beklenen AğNöbet/database/engine image’leri görülmedi. Başka bir projeye ait duran bir container ve bir volume var. Bunlara işlem yapılmadı.
- Development Compose yalnızca PostgreSQL ve Redis tanımlıyor. API ve Next.js host üzerinde `127.0.0.1:8000` ve `127.0.0.1:3000` kullanıyor. Temel, `.env.local` override’lı, Redis ACL overlay ve izole sensor-test profili için `docker compose config --quiet` başarılı. ACL overlay, önceden provision edilmiş ACL dosyası gerektiriyor.
- [Üretim Compose örneği](../../deploy/production-example/compose.yml), `AGNOBET_DEPLOY_SECRETS_DIR` tanımlı olmadığında duruyor. [PostgreSQL cutover örneği](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml) açık restore volume adı `AGNOBET_UPGRADE_VOLUME` istiyor. İkisi de eksik değerle beklenen şekilde hata verdi. Üretim secret mount yolları ve [laboratuvar TLS/mTLS yapılandırması](../architecture/sensor-connectivity-and-enrollment.md) kaynakta mevcut. Opt-in mTLS listener varsayılanı `127.0.0.1:8443`. Listener başlatılmadı ve sertifikalarla handshake yapılmadı.
- Alembic kaynak head’i tek ve **0011**. Windows Uygulama Denetimi venv’in `alembic.exe` giriş dosyasını engelledi. `python -m alembic -c apps/api/alembic.ini heads` çalıştı. Proje DB’si bağlı olmadığından canlı `alembic_version` ve development kullanıcıları doğrulanamadı. Migration uygulanmadı, kullanıcı yaratılmadı ve proje container’ı başlatılmadı.

## Yeni ortamda doğrulanan testler ve güvenlik

| Kontrol | Sonuç |
| --- | --- |
| Git ve arşiv bütünlüğü | Bundle verify, fsck ve diff whitespace kontrolü PASS. Git bazı dosyalarda EOL normalizasyon uyarısı verdi. |
| Python | Lockfile, frozen API kurulumu ve `uv pip check` PASS. Mevcut ayarlarla uygulama oluşturma ve sertifika, secret, checkpoint, arşiv modüllerinin import’u PASS. |
| API smoke | Geçici loopback sunucusunda `/health/live` **200**, PostgreSQL ve Redis kapalıyken `/health/ready` **503**. Geçici süreç kapatıldı. |
| Backend testleri | HTTP ve güvenlik başlıkları **10 geçti**. Phase 5C hardening **24 geçti**, **5 entegrasyon testi seçilmedi**. |
| Frontend | Pinli pnpm ile frozen kurulum ve `pnpm typecheck` PASS. |
| Hızlı bağımlılık taraması | `uv audit --frozen` OSV’de 68 Python paketi için bilinen açık veya olumsuz proje durumu bildirmedi. `pnpm audit --audit-level moderate` sıfır bulgu döndürdü. Kapsam kilitli uygulama bağımlılıkları. |

Tam E2E, DB/Redis entegrasyonu, engine PCAP koşusu, yeni image/SBOM taraması, image rebuild, Zeek derlemesi ve veri seti indirmesi yapılmadı. Önceki backend, E2E ve browser QA sayıları tarihsel kanıt.

| Bileşen | Format öncesi kayıt | Yeni ortam |
| --- | --- | --- |
| API adayı | 0 Critical / 0 High | Python bağımlılık kontrolü temiz. Image ve digest taraması bekliyor. |
| PostgreSQL 17.12 adayı | 0 Critical / 0 High | Image ve restore volume’ü bulunmadı. Tarama ve fresh/restore testleri bekliyor. |
| Zeek R3/R4 | 0 Critical / 100 High, 27 benzersiz High CVE. R4 Kerberos adayında da gate FAIL. | Dockerfile, paket ve raporlar var. Image digest, vendor advisory ve offline parser eşdeğerliği yeniden doğrulanmalı. |
| Development PostgreSQL 17.6 | 3 Critical / 57 High | Base Compose hâlâ 17.6 Alpine etiketli. Yeni image taraması bekliyor. |
| Suricata, Redis ve OS paketleri | Önceki SBOM ve taramalar arşivde | Gerçek digest ve tarihli tarayıcı veritabanıyla tekrar doğrulanmalı. |
| Credential rotation | R4’te **OPEN/PENDING**. Sentetik prova geçti. Gerçek rotasyon onaysız kaldı. | Canlı hedef ve rotasyonun uygulandığı doğrulanmadı. Eski profiller ve yedekler erişimi kısıtlı tutulmalı. |

[Üretime hazırlık kararı](phase-5c-production-readiness.md) ile [R4 operasyon runbook’u](phase-5cr-r4-operations.md) dış PKI/KMS, harici değiştirilemez audit, şifreli off-host yedek, WAL/PITR, HA, izleme ve kapasite koşullarını kaydediyor. Phase 5C kabulü ve production kararı değişmedi.

## Kurtarma ve Phase 5C’ye devam sırası

1. **GitHub kaynağını doğrula.** Doğru GitHub depo URL’si veya owner/repo adı, gerekiyorsa erişim sağlanınca uzak HEAD, branch ve tag’leri ayrı bir inceleme klonunda karşılaştır. Remote erişilemezse bundle, Phase 5B geçmişini ayrı bir yerel klonda geri getirebilir. Mevcut kaynakları ve arşivlenen farkları bu geçmişe karşı incele. Git’e alınacak dosyaları belirlerken `data/`, env, özel anahtarlar ve audit bundle kopyasını commit dışında tut.
2. **DB hedefini ve veriyi belirle.** Eski veri gerekliyse hash’i doğrulanan R4 fiziksel arşivini, yeni ve açıkça adlandırılmış izole bir volume’e restore etmek için planla. Eski veri gerekmiyorsa yeni ve boş bir development DB oluştur. Her iki durumda image kaynağını, indirme boyutunu, volume sahipliğini ve loopback portlarını başlamadan kontrol et. Büyük indirme veya mevcut kaynak üzerine yazma için kullanıcı onayı al.
3. **Localhost başlangıcını tamamla.** Uygun PostgreSQL ve Redis image’leri belirlendikten sonra yalnızca bu projenin gerekli iki servisini aç. `.env.local` kullanılacaksa Compose’a önce `.env`, sonra `.env.local` ver ve 6380 eşleşmesini koru. Hedef DB’nin boş veya restore edilmiş olduğunu doğrula. Restore’da önce `python -m alembic -c apps/api/alembic.ini current` çağır. Gerekli migration’ı yalnız doğrulanmış hedefte uygula. İlk yöneticiyi yalnız yeni DB’de `agnobet-admin bootstrap` ile oluştur. API ve web’i README’deki loopback komutlarıyla aç, `/health/ready` 200 ve web login akışını doğrula. Gereken ek Python paketleri için `uv sync --all-packages --frozen`, web için pnpm 12.6.0 kullan.
4. **Rotation ve cutover’ı ayrı yürüt.** Korunmuş bir operatör hesabı varsa gerçek credential rotasyonu için R4 runbook’undaki ayrı yetkiyi al. Restore’un eski credential’ı tekrar etkinleştirmesini önle. Gerçek veri hedefi için PostgreSQL cutover/rollback ve bakım aralığını ayrıca onaylat. Boş DB yolunda yeni development kimlik bilgileri kullan.
5. **Phase 5C kapılarını yeniden doğrula.** Önce API, Redis, Suricata, PostgreSQL 17.6/17.12 ve Zeek adaylarının digest ve SBOM’larını topla. Tarihli tarayıcı DB’siyle özellikle Zeek’in 27 High CVE’sini ve development PostgreSQL bulgularını yeniden ölç. Ardından izole veride mTLS, RBAC/CSRF/CSP, Redis ACL, audit/restore, PCAP ve SOC testlerini koş. Eksik kod doğrulanırsa önce mevcut snapshot ve patch’lerden kurtar. Bunlarda da bulunamayan davranışları ilgili testlerle birlikte yeniden uygula. Phase 5C kabulünü incelemeye sun.

**Kullanıcıdan gerekenler** Doğru GitHub depo URL’si veya owner/repo adı ve gerekirse erişim. Sonraki altyapı adımı için eski verinin kullanılacağı veya boş bir development DB ile başlanacağı kararı. Bu denetimde Phase 5C geliştirmesi ve Phase 5D başlatılmadı.

**POST-FORMAT RECOVERY BLOCKED — USER ACTION REQUIRED**
