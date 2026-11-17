# Backup, restore, retention ve işletim — Phase 5B

## Değişmez sınırlar

Geliştirme DB'si reset/clean edilmez. Mevcut PCAP, engine output, audit ve kanıt
referansları silinmez. `destructive_cleanup_enabled` hâlâ `Literal[False]`.
Retention önizlemesi deterministik, en fazla 50 aday ve yalnız dry-run'dır.

Signal → incident ilişkisi olan, intelligence/ML referansı bulunan veya sensor
receipt event key'iyle bağlı gözlem `evidence_dependency` olarak korunur.
Diğerleri de otomatik silinmez: `manual_review_required`. Audit silme/prune
yolu eklenmedi. İnceleme/hold ve kaynak bağımlılıkları çözülmeden destructive
cleanup tasarlanmamalıdır; bu faz hukuki compliance garantisi vermez.

## Gerçek doğrulama

İlk DB seviyesi 0007 idi. 0008 yalnız enrollment/credential tabloları ekliyordu.
0009 heartbeat/TLS evidence; 0010 inbox/grant/counter; 0011 credential lineage
ve gerçek sertifika expiry ekler. Eski observation kimlikleri/hash/kökenler
değiştirilmez. Dolu yeni kanıtı kaybettiren downgrade reddedilir.

`phase5b_database` repeatable-read snapshot'ında bütün public tabloların kayıt
sayısı ve canonical JSON satır SHA-256 özeti alınır. `pg_dump --format=custom
--no-owner --no-acl` yalnız AğNöbet container'ında operator hesabıyla çalışır;
parola argv/stdout'a girmez. Restore yalnız yeni isimli izole DB'dir; mevcut DB
üzerine yazılmaz. Upgrade/downgrade/upgrade ayrıca yeni scratch DB'de denenir.

Başlangıç 33 tablo, 24 sentetik observation, iki run ve 27 audit kaydıdır.
Eski 32 veri tablosunun hash paritesi ve iki orijinal PCAP hash'i doğrulanmıştır.
`phase5b_evidence_backup` özgün run dizinlerindeki 24 dosyayı (29700 byte)
ayrı özel arşive alıp yeni dizine geri yükledi; her dosyanın hash'i eşleşti.
PG dump tek başına PCAP/log dosyalarını yedeklemez; bu ayrım korunur.

## Komutlar ve özel artefaktlar

Kök dizinden `uv run python -m scripts.phase5b_validate ...` kullanılır.
Test kaynağı `*_test` DB ve ayrı Redis'tir; `.env` eski operator URL'si yalnız
yerel upgrade uyumluluğudur. Yeni şablonda `AGNOBET_OPERATOR_DATABASE_URL`
ayrıdır. Runtime URI ve worker Redis kimlikleri `.env.local` ile ayrılır.

* `backup data/phase5b/<yeni-ad>.dump`: operator snapshot + yeni dosya.
* `migrations`: başlangıç yedeğinden **yeni** scratch DB; kalıcı QA lab'ını
  downgrade etmez. Var olan yedek/test kayıtlarını reset etmez.
* `development-final-migrate <manifest>`: mevcut hash'ler doğrulanmadan çalışmaz;
  migration rolü ve açık `-x role=agnobet_owner_v1` ile head'e gider.
* `python -m scripts.phase5b_role_checks`: rollback-only privilege ve row hash kontrolü.

Özel yedekler/config/anahtarlar `data/phase5b` altındadır; SID/SYSTEM ACL'siyle
korunur ve Git dışıdır. DB/arşiv dosyalarının uygulama düzeyinde şifrelemesi,
off-host yedeği ve key escrow bu fazda yoktur. Bunlar üretim önkoşuludur.

## Roller ve restore sınırı

`agnobet_owner_v1` NOLOGIN; migrator LOGIN fakat NOSUPERUSER/NOCREATEDB/
NOCREATEROLE; API/worker runtime NOSUPERUSER ve DDL/audit overwrite yetkisizdir.
Browser API kimlik doğrulaması veya heartbeat/inbox kanıtı üretemez; credential
UPDATE'i revocation alanıyla sınırlıdır. Test dışı runtime engine ayrıcalıklı
rolü bağlantıda reddeder. Migration bypass yalnız Alembic control plane'dedir.

Lab machine rolü ayrı DB'ye sınırlı grants alır; user/session yönetemez, audit
değiştiremez, DDL yapamaz. API Redis auth counter yazabilir, stream yazamaz.
Worker Redis anahtar/komut ACL'si ayrıdır. Redis ACL DB-index izolasyonu değildir;
lab stream namespace'i ve ayrı fault-test instance ayrıca kullanılır.

Dump restore owner/ACL'yi otomatik production'a uygulamaz. Restore DB'si
karantina laboratuvarıdır; işletmen veri/hash/audit/role kontrolü yapmadan servis
yönlendirilmez. PG crash/power-loss/HA, dış WORM ve platform disaster recovery
test edilmiş gibi gösterilmez.

## İzole Redis arıza ortamı

`docker-compose.sensor-test.yml`, opt-in `sensor-lab` profili,
`agnobet-phase5b-redis-test`, host `127.0.0.1:16380`, ayrı persistent volume ve
`appendfsync always` kullanır. `phase5b_test_redis` portu almadan önce denetler;
secret/ACL dosyaları Git dışıdır. Fault testleri yalnız bu container'ı restart
eder. Paylaşılan geliştirme Redis'i 6380, başka projenin 6379'u değiştirilmez.
Servis işi bitince durdurulabilir; volume/test kanıtları otomatik silinmez.
