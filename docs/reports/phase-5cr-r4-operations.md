# Phase 5C-R4 — onay bekleyen işletim adımları

**CREDENTIAL ROTATION PENDING. Canlı PostgreSQL upgrade PENDING.** Bu belge canlı işlem onayı değildir. Hazırlık, sentetik rotation ve tam-cluster restore testleri ayrı tutulur. Production NO-GO.

## Credential olayının doğrulanan kapsamı

Etkilenen `agnobet` rolü: LOGIN, SUPERUSER, CREATEROLE, CREATEDB, REPLICATION, BYPASSRLS; süre sonu ve bağlantı limiti yok. Bu yalnız bir test kullanıcısı değildir; development cluster’ının tamamında ayrıcalıklıdır. Aktif parola, şifreli karantinadaki iki özgün pytest artifact’inde bellekte doğrulanarak eşleştirildi. Secret veya SCRAM verifier rapora yazılmadı. Dış paylaşım kanıtı bulunması ile yerel dosyaya yazılma olayı birbirinden ayrıdır.

| Kaynak / tüketici | Saptanan durum | Rotation sırasında |
|---|---|---|
| `.env` POSTGRES_PASSWORD ve operator database URL | Aynı credential; Compose init ayarı ve operator araçları | İki alan da atomik güncellenir; init değişkeni tek başına DB parolasını değiştirmez |
| `data/phase5b/laboratory-operator.json` | Aynı rol/parola, Phase5B restore DB bağlantısı | Profil güncellenir; yeniden çağrıldığında yeni değer kullanılır |
| `data/phase5c/latest.json` | database_url/operator_url/soc_url aynı rol/parola | Üç URL birlikte güncellenir; bu profile bağlı lab süreçleri quiescent olmalı |
| Etkin API `.env.local` | `agnobet_runtime_v1`; credential farklı | Ayrı rol/parola korunur; bağlantısı ayrıca doğrulanır |
| Migrator / lab runtime / Redis / sensör | Aynı credential olduğu doğrulanmadı; incelenen DB profilleri farklı roller | Toplu rotation/restart uygulanmaz |
| Çalışan PG container environment | Init parolası container metadata’sında kalır | Parola değişince bu eski değer iptal edilmiş olur; yalnız onaylı sonraki recreate ile metadata yenilenir |
| Özgün karantina, backup ve özel config’ler | SID/SYSTEM korumalı; karantina erişimi ve AES-GCM doğrulaması başarılı | Tarihsel kanıtlar yeniden yazılmaz; eski verifier içeren backup restore’u credential’ı tekrar aktifleştirebilir |

665 özel JSON/log/XML/config/text/SQL dosyasında bilinen değer aramasında iki aktif profil bulundu; root `.env` ayrıca doğrulandı. Yeni private rotation staging dosyaları bu exposure aramasından bilinçli ayrı tutuldu. İncelenen anda harici operator application oturumu yoktu; bu gelecekteki/kapalı süreçlerin yokluğu garantisi değildir. OS/environment override ve çalışan istemciler işlem anında yeniden kontrol edilmelidir.

## Çalıştırılabilir staged rotation

CLI: [phase5cr_rotate_operator.py](../../scripts/phase5cr_rotate_operator.py). Bu tur yalnız **prepare** çalıştırıldı. Gerçek plan:

`data/phase5cr/r4/rotation/39f775e8a4974fbbab49c1a6633e98dd`

Yeni yüksek entropili değer ve original/staged config kopyaları yalnız ACL korumalı plan dizinindedir. Credential değeri veya verifier hash’i public plan/rapora yazılmaz. Plan üç aktif dosyaya, container kimliği/image’ine ve veri referansına bağlıdır. Hazırlanan authorization örneği **approved=false**; uygulanmış onay yoktur. Aynı source/context ile hazırlanmış staged dosyalar final script’e karşı tekrar doğrulandı.

Repo kökünden hazırlık komutu (yeni, ayrı plan üretir; canlıyı değiştirmez):

```powershell
.venv/Scripts/python.exe -m scripts.phase5cr_rotate_operator prepare
```

**Ayrı kullanıcı onayı gerektiren kapsam:** `agnobet` rol parolasını değiştirmek ve yukarıdaki üç dosyayı yeni credential’a geçirmek. Operatör istemcileri kısa bakımda durdurulmuş olmalıdır. Servis restart, session termination, rol yetkisi değiştirme veya PostgreSQL upgrade bu receipt’in kapsamında değildir.

Kullanıcı review sonrasında planın `authorization.example.json` dosyasını ayrı `authorization.json` olarak kopyalar; approved, approved_by, approved_at (timezone içeren gerçek UTC zaman) ve operator_clients_quiesced alanlarını açık onayına göre doldurur. plan_id/container_id/role ve iki operation değiştirilmez. Approval en fazla24 saat geçerli; stale config/data/container durumunda yeni prepare/review gerekir.

**Bu tur çalıştırılmayan, onay sonrası komutlar:**

```powershell
.venv/Scripts/python.exe -m scripts.phase5cr_rotate_operator apply --plan data/phase5cr/r4/rotation/39f775e8a4974fbbab49c1a6633e98dd --authorization-file data/phase5cr/r4/rotation/39f775e8a4974fbbab49c1a6633e98dd/authorization.json
.venv/Scripts/python.exe -m scripts.phase5cr_rotate_operator verify --plan data/phase5cr/r4/rotation/39f775e8a4974fbbab49c1a6633e98dd
```

Apply öncesinde bağımsız DBA erişim kanalı ve backup erişimi doğrulanmalı. Script yerel trust socket DBA kanalını kullanır; bu kanal TCP parola auth’undan bağımsızdır, bağımsız bir DBA kimliği değildir. Plan hedefi sabit local development PostgreSQL’dir. SQL stdin üzerinden gider; credential argv/environment/terminal/log’a basılmaz. Oturumda statement/error SQL ve parameter logging’i kapatılır. Hatalar yalnız tür olarak gösterilir; raw SQL stderr kaydedilmez. Config dosyaları private dizinde oluşturulup aynı volume’de atomik replace ile yayımlanır; Windows geniş repo ACL’si miras alınmaz.

Apply/verify kapıları:

1. Explicit güncel receipt, sabit role/container/image ve tam dosya allowlist’i; stale veya değiştirilmiş original/staged dosya reddi.
2. Operator TCP istemcileri quiescent; kayıt snapshot’ı değişmemiş olmalı. Oturumlar otomatik sonlandırılmaz.
3. Yeni credential ile host TCP/SCRAM bağlantısı başarılı olmalı. Eski credential **özellikle InvalidPasswordError** ile reddedilmeli; timeout/connection failure iptal kanıtı sayılmaz. Container-local trust bağlantısı negatif kanıt değildir.
4. Üç config ve içlerindeki operator DB bağlantıları doğrulanır; ayrı uygulama runtime bağlantısı kontrol edilir. Gerçek bir çalışan uygulama havuzunun HTTP recovery’si bu CLI tarafından test edilmiş sayılmaz. İstemci envanteri aktif servis bulursa onun bakım/restart/reload onayı ve health/ready kontrolü ayrıca gerekir.
5. Development40 tablo hash’i ve PCAP’ler aynı kalmalı. Yetki/grant/schema değişikliği yapılmaz. Secure local journal fsync ile aşamaları kaydeder; uygulamadaki27 audit satırına ekleme yapmaz. Bu journal harici immutable audit değildir.

Sentetik uçtan uca prova ayrı PostgreSQL17.12/127.0.0.1:15436 üzerinde PASS: gerçek yeni-parola kabul/eski-parola ret, üç config publish, bağlı bağlantılar, iki sentinel satırının korunması, beş audit aşaması ve server log’unda secret yokluğu doğrulandı. Canlı hedef yalnız test sürecinde ayrı resource’a yönlendirildi; gerçek plan onaysız kaldı. İlk test container-start denemesi host/Docker gecikmesinde timeout oldu; ikinci ayrı sahiplikli kaynakta PASS. 33 hedefli unit/boundary testi de PASS; tekrarlar benzersiz sayıya eklenmez.

### Rotation hata/geri dönüş prosedürü

Parola değişmeden preflight hatası: dur, staged planı koru; canlıya işlem yapılmamıştır. Parola değiştikten sonra config yayımı/health hatası: eski parolayı yeniden aktifleştirme. Private journal’dan son aşamayı belirle; yerel DBA kanalını koru. Yeni-parola TCP erişimi doğrulanıyorsa original/staged hash’lerini kontrol edip yalnız onaylı üç staged config’i ACL korumalı geçici dosyalardan atomik yeniden yayımla, sonra verify çalıştır. Başka config değişikliği varsa overwrite etmeden operatör incelemesi gerekir; apply’ın yeniden çalıştırılması stale guard’a takılabilir.

Yeni credential da geçersizse DBA yeni bir üçüncü değer üretip kontrollü planı yeniden hazırlar. Açığa çıkan değeri restore etmek güvenli rollback değildir. Eski physical/logical backup’taki verifier’ın geri gelmesi eski credential’ı tekrar etkinleştirebilir; her restore sonrasında negatif TCP probu ve gerekirse yeniden rotation şarttır. Mevcut açık oturumlar parola değişimiyle kapanmaz; yalnız ayrıca onaylı istemciler için sonlandırma yapılabilir.

## PostgreSQL — bütün development cluster için yeni kanıt

20 DB envanterlendi:17 AğNöbet DB’si, postgres, template0 ve template1. Altı rol AğNöbet kapsamındadır. `agnobet_postgres-data` volume’ünü başka project container’ı kullanmıyor; `agnobet_default` ağında yalnız development PG/Redis var. Bilinmeyen harici istemciler işlem anında tekrar kontrol edilmelidir.

Kaynak17.6’dan `pg_basebackup` ile WAL dahil tam cluster online backup alındı. Fast checkpoint kullanıldı; canlı server durdurulmadı, config/migration/rol değiştirilmedi. **20 DB’nin tamamı** aynı untouched arşivden iki ayrı yeni volume’e açıldı: pinned17.12 upgrade ve pinned17.6 rollback. Her ikisi PASS:

- 20 database kataloğu, owner/encoding/collation/database ACL aynı.
- Bağlanılabilen19 DB’de654 tablo içerik hash’i; relation/schema owner/ACL, sequence, constraint ve extension bilgileri aynı. template0 bağlantıya kapalı kaldı; fiziksel yedeğe ve catalog karşılaştırmasına dahildir.
- Altı rol, üyelik/grantor ve parola verifier eşitliği bellekte doğrulandı; verifier değerleri raporlanmadı.
- Ana DB migration0011 ve40 tablo/24 gözlem/2 analiz/27 audit korunur; diğer DB’lerin kendi migration durumları eşitlik içinde korunur, zorla0011’e yükseltilmedi.
- Kaynak cluster snapshot’ı önce/sonra aynı. Upgrade/rollback test container’ları durduruldu; volume’ler ve yedek korundu.

Tam sonuç ve archive hash’i [R4 makine raporundadır](phase-5cr-r4-results.json). Power-loss, WAL archiving/PITR, HA ve uzun süreli uygulama yükü denenmedi. Backup’tan sonraki yazılar pre-upgrade arşivle geri getirilemez.

## Canlı17.12 cutover — ayrı onay

[R3 ayrıntılı runbook](phase-5cr-r3-operations-runbook.md) korunur; yalnız all-DB restore eksikliği bu R4 kanıtıyla giderildi. Yeni [inaktif Compose override](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml) `docker compose config` ile doğrulandı; **up/recreate çalıştırılmadı**.

1. Önce credential olayını onaylı ayrı bakımda çöz. Sonra yeni verifier’ı da içeren güncel tam backup al; bu turdaki arşiv rotation öncesidir. Backup key/ACL ve yeterli disk/RAM doğrulanır. Bağımsız bakım tarihindeki fresh backup’tan restore kontrolü tekrarlanır; bugünün eski backup’ını otomatik canlı geçiş kaynağı yapma.
2. **Kullanıcı ayrı olarak onaylamalı:** PostgreSQL yazarlarının durdurulması, canlı17.6 container’ın kontrollü durdurulup pinned17.12 ile yeni restore volume’üne geçirilmesi, bağlı istemcilerin yeniden bağlanması ve rollback aralığı. Diğer projeler/Redis bu işlemin hedefi değildir.
3. 17.6 digest’i `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, eski `agnobet_postgres-data` volume’ü, redakte config ve tam backup korunur. Yeni volume adı **agnobet_postgres-data olamaz**. PG_VERSION17, UID70, mevcut DB’ler, extensions ve locale kontrol edilir. Hiçbir live data volume’ü yeniden init/chown edilmez; iki server aynı volume’ü kullanamaz.
4. Override hedefi pinned `agnobet-postgres@sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076`; yeni external volume açıkça seçilmelidir. Loopback port ve proje ağı ana Compose’tan gelir; readonly/UID70/capsiz/socket tmpfs/768MiB/CPU1/PID128 prova profilidir. Bu kaynak bütçesi production kapasite kabulü değildir. Rendered config secret redaksiyonuyla tekrar incelenmeden up yapılmaz.
5. Yazarlar kapalıyken20 DB/654 tablo referansı, ana DB0011,6 rol/verifier/grantor/ACL, extensions, locale, efektif config, version17.12 ve TCP yeni credential kontrolleri yapılır. API read-only health/ready ve runtime yetkileri kontrol edilir; sonra yalnız onaylı servisler kademeli açılır.
6. Hata halinde17.12 durdurulur; untouched17.6 volume/eski digest’e dönülür veya tam pre-upgrade arşiv yeni rollback volume’e açılır. Kaynak volume/backup silinmez. Backup eski verifier içeriyorsa exposure’ı tekrar etkinleştirmeden rotation doğrulanır. Yazılar açıldıktan sonraki rollback, yeni kayıtları ayrıca uzlaştırma planı olmadan yapılmaz.

Bu iki bakım onayı Phase5C risk kabulü veya production deploy onayı değildir. Zeek HIGH kapısı ve üretim önkoşulları açık kalır.
