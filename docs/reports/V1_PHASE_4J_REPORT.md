# AğNöbet v1.0 — Faz 4J PostgreSQL bakım hazırlığı

30 Kasım 2026 · **V1 PHASE 4J READY FOR LIVE POSTGRES MAINTENANCE APPROVAL**

Canlı PostgreSQL 17.6, Alembic `0011` olarak doğrulandı. Ayrı 17.6 hedeflerinde sentetik `0011` yedeği açıldı, `0012` geçişi ve yeniden başlatma geçti, kontrollü hata sonrası transaction ve ayrı geri dönüş hedefi doğrulandı. Canlı PostgreSQL için verilen yetki salt okunur incelemeyle sınırlıydı. Canlı migration, restart, yedek ve test yazısı uygulanmadı. Sonuç, canlı bakım için ayrı onay istemeye hazır olduğumuzu gösterir. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md) · [Yedek ve restore kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)

## Canlı envanter ve yazıcılar

| Kontrol | Ölçüm |
| --- | --- |
| Docker | `desktop-linux`, Linux amd64. Compose projesi `agnobet`, servis `postgres`, container `agnobet-postgres-1`. Temel Compose ve Redis güvenli overlay’i etkin. |
| PostgreSQL kimliği | Container `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`. İmaj etiketi `postgres:17.6-alpine`, image ID ve repository digest `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`. |
| Veri ve ağ | `agnobet_postgres-data` → `/var/lib/postgresql/data`, `agnobet_default` bridge, `127.0.0.1:5432` → 5432. |
| Sağlık ve sürüm | PostgreSQL, `pg_dump` ve `pg_restore` 17.6. Container `healthy`, restart policy `unless-stopped`, restart sayacı 0. Başlangıç 09:31:50 +03:00. |
| Şema | Tek Alembic satırı `0011`. Zincir `0001 → … → 0010 → 0011 → 0012`. `0012` tek head. Canlı şema taze izole `0011` ile katalog düzeyinde aynı. |
| Bağlantılar | Başlangıç ve son örneklerde gözlemci hariç 0 istemci backend’i, 0 açık veya hazırlanmış transaction, 0 gözlenen XID, 0 bekleyen lock, 0 uygulama tablosu lock’ı ve 0 adet 60 saniyeyi aşan aktif sorgu. |
| Uygulama ve otomatik başlangıç | API/BFF 8000/3000 dinleyicisi, eşleşen API/worker/producer süreci, zamanlanmış görev, Windows servisi veya başlangıç girişi gözlenmedi. Projede yalnız PostgreSQL ve Redis çalışıyordu. Başlatıcı mutex’i ve Docker restart policy’si bakım kılavuzunda ele alındı. |
| Kullanıcı oturumları | `user_sessions` içinde 6 satır. İptal edilmemiş ve iki zaman aşımı sınırını aşmamış oturum sayısı 0. |
| Disk ve kapasite | Son okumada Windows `C:` üzerinde 227,1 GiB, Docker veri dosya sisteminde 919,7 GiB boş. Docker backing dosyası da `C:` üzerinde. DB 9.858.195 bayt, `detection_signals` toplam 57.344 bayt. Faz 4J’nin 1 GiB arşiv ve 2 GiB Docker alt sınırları karşılandı. Aynı fiziksel disk için birleşik alt sınır 3 GiB. Güncel dump boyutu yetki sonrası ölçülür. |

İki tam ölçüm 10:35:26 ve 10:38:44 +03:00’da kaydedildi. Container/imaj/mount/başlama zamanı, revizyon, tablo imzaları, sequence durumu ve owner/ACL eşleşti. Bağlantı örnekleri kendi ölçüm zamanlarına aittir. Bakım penceresinde tahliye kapısı yeniden uygulanır.

## Canlı tablo baseline’ı

`REPEATABLE READ READ ONLY` snapshot, UTC, JSONB satır gösterimi ve `C` collation ile kararlı içerik sıralaması kullanıldı. Her satır için SHA-256 hesaplandı. Aynı sıradaki sabit uzunluklu hex özetlerin birleştirilmiş SHA-256 değeri tablo imzasıdır. Şema imzası sütunlar, constraint tanımları, indeksler, trigger’lar ve RLS/policy metadata’sından hesaplandı. 40 PK geçerli, 41 FK doğrulanmış ve yetim sayısı 0, 114 indeks geçerli ve hazır. Dört sequence değeri ve `is_called` durumları eşleşti. Canlı `0011` şemasında `ix_detection_signals_event_ids` bulunmuyor.

Tüm satırlar güncel ölçümdendir. `∅`, boş tablo SHA-256 değeri `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` anlamına gelir. `detection_signals` tespit ve sinyal kayıtlarını taşır, `detectors` dedektör kayıt defteridir. Sensör güveni ve TLS lineage, enrollments, credentials, receipts ve ilişkili kayıtlarla tutulur.

| Tablo (public) | Satır | İçerik SHA-256 | PK | FK | İndeks | Şema SHA-256 |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| `alembic_version` | 1 | `ece6034d2742d69826a3da892ad1a4ae8e816a959b2096ceb60fb780ec19edc0` | 1 | 0 | 1 | `97f47d0780aea4469fde889304f803b104c544b38bd7e7dbd71ef6b5e784ad90` |
| `analysis_runs` | 0 | ∅ | 1 | 0 | 3 | `8e3ce4e9f842a88630ae5b4441af89999733e99fac48b05916d22e3e01e1b599` |
| `audit_events` | 10 | `e55ba45af20d5615cc79ebc4bb638398a36d9a2ec0b05eabb849449ea8636c85` | 1 | 0 | 3 | `0e132badd996cf65ed16741fd529e39b073323dbdf816ee15dc8385bd077024c` |
| `correlation_processed` | 0 | ∅ | 1 | 1 | 3 | `a5743dc5c4e8a86d85da3fe74a58e57bc16e605e119769f3a5c9ab60c64a2087` |
| `correlation_state` | 0 | ∅ | 1 | 0 | 1 | `cad3b26583b03abb05bc9de80769d31e86b7a7c986b30f35f6dc8ec5f326f29b` |
| `detection_checkpoints` | 0 | ∅ | 1 | 0 | 1 | `1ad7188518e04b433a0081e865f2195a40aceeef213c2bc45ced9ec2716f8fde` |
| `detection_late_observations` | 0 | ∅ | 1 | 0 | 1 | `3b7e586558478a052b1e4a9bc1b1a3328977885b01dc5082ea7406b1f7e76087` |
| `detection_signals` | 0 | ∅ | 1 | 0 | 6 | `835c0a8828ed58073f86c7a674f861b490450433dcf92a84251cb801a1a97d54` |
| `detectors` | 0 | ∅ | 1 | 0 | 1 | `5fc77dc73da056c29ef7a60d7abd24eb76fc58c980dbf2abbacb25319ada601b` |
| `incident_entities` | 0 | ∅ | 1 | 1 | 2 | `f2a9dad8ed3c717d72e16a67d38f2241fafe0b814ca99ca0e5d91694a3053244` |
| `incident_history` | 0 | ∅ | 1 | 1 | 3 | `88f52759ba226d6162f572b3d7327bd1482bc872df732b9bba2fdfcedc91c46b` |
| `incident_notes` | 0 | ∅ | 1 | 2 | 3 | `fa8c730bd462cc38cdd563ebf2aec8f29a4ab5aaef6b00e224095696f36cd514` |
| `incident_signals` | 0 | ∅ | 1 | 2 | 2 | `70cd3c7080a3dec41ea188e4a0f398f58b2e72eafe5dd05f30a64a1c109ca1a6` |
| `incidents` | 0 | ∅ | 1 | 2 | 6 | `84a14eeeff5e3575ebf8a204a69ff36ecb62a5261bf2b8bf261df325091de0d4` |
| `ingestion_failures` | 0 | ∅ | 1 | 0 | 3 | `65333b9cdd91897efba6830cceda3c0d405e886d0cbc9f0a3ccdf6a7f3f71aec` |
| `intel_indicator_sources` | 0 | ∅ | 1 | 3 | 5 | `e330839f50a453ba6a4533ad41f17c16aa929fb618dea0fdfa00c4b264859bb2` |
| `intel_indicators` | 0 | ∅ | 1 | 0 | 5 | `b7202bfad356f24d2fa1d8ab87e8a9cbe9b640cdab1710b84355a93bef25e98a` |
| `intel_matches` | 0 | ∅ | 1 | 2 | 5 | `7c19491bae560afe6be9a69eb62c485e340f3ece7f53f4b24a75686b69de646d` |
| `intel_providers` | 0 | ∅ | 1 | 0 | 1 | `0eec9771456796f631f522486002d34fda70fa9b17ebd8e6b2345866ecdbe296` |
| `intel_refreshes` | 0 | ∅ | 1 | 2 | 3 | `56ad4c90c2aeb472c58a75869b94e261469f83f0cfd115538d0510a01e8744ea` |
| `intel_state` | 0 | ∅ | 1 | 0 | 1 | `caf8b03598159c0b6349c5da3b9c96cca66a7fb4bd19122e05a6d173efd23a91` |
| `intel_vulnerabilities` | 0 | ∅ | 1 | 1 | 1 | `139af6308a4086c42b032b15df47e6e5efb67244646454ec6dba02b7190087de` |
| `ml_drift` | 0 | ∅ | 1 | 1 | 2 | `f097cc239e3955096f4695c151055e76b318aa3006ba388daf049a3024cd27dd` |
| `ml_evaluations` | 0 | ∅ | 1 | 1 | 2 | `8c6ce53108986f1a431f1b11f94caff0ffa4f35d5350e6d8eeb78d76864833a8` |
| `ml_host_anomalies` | 0 | ∅ | 1 | 0 | 3 | `c3e22d807a72466ca136d12d4a1bae15258e0c49086dd76b7c68556403c7ffdf` |
| `ml_host_windows` | 0 | ∅ | 1 | 0 | 1 | `4084f0ec26cf37711461ad4841a44eeea17c64326fce6d28bcbbbcb51019e348` |
| `ml_inferences` | 0 | ∅ | 1 | 2 | 4 | `4435b3c793a48d6f9cdbe81d4b6fd4bbc26218df6929795817695022c3ec567c` |
| `ml_model_events` | 0 | ∅ | 1 | 1 | 2 | `e521e6553d988719e7d1d5e3aa2a6681789f8535d3eb82f63fbcec8563c4cf37` |
| `ml_models` | 0 | ∅ | 1 | 1 | 2 | `1e84e25cacb3aebc7c6302bc206165e06d7ffec6af2693291799803f1d4fa4eb` |
| `network_observations` | 0 | ∅ | 1 | 1 | 14 | `719196a55e59f6cd20efaeee598e1b2910d4fdf4dde72d08706be43d45fde3a0` |
| `sensor_batch_receipts` | 0 | ∅ | 1 | 3 | 3 | `688344f2e41e26dd1fab75660400385a337eb0d38e2d75764685f87f1bb1463e` |
| `sensor_credentials` | 0 | ∅ | 1 | 2 | 4 | `4d3c8643bcf1ed18105c3a7c1deeb94b7849bb37f5cc639be50b17494f09e28b` |
| `sensor_enrollments` | 0 | ∅ | 1 | 3 | 3 | `c6a801ee6b512d88c8d230b16b9be22021d5f1f9ea23ef8a1c80d8f8191b1043` |
| `sensor_event_keys` | 0 | ∅ | 1 | 1 | 2 | `3bc161b9b05b71730b6b73fc2b31ec867f16350d1e8416d932a20b0be6e15bad` |
| `sensor_heartbeats` | 0 | ∅ | 1 | 2 | 1 | `87e711d1e0c3f3bf023c1393e9c9124ac811a7022d14189b383b9abe4a31a864` |
| `sensor_ingestion_counters` | 0 | ∅ | 1 | 1 | 1 | `f4d9e0e0c63ee2cfb81a1250f6a4b549cd5f127f17c4bd557565ed68e90943a6` |
| `sensor_run_grants` | 0 | ∅ | 1 | 2 | 2 | `b4d3aa40bf286ea25923dfdd6f8288f655818b81ff7675b4aa8465051e0801d1` |
| `sensors` | 0 | ∅ | 1 | 1 | 3 | `59149093468d93bb1a32ca8ab6ece525fefac23a90cb0409c31db4584eacd366` |
| `user_sessions` | 6 | `09de42027997a4badf190659e779eb731ae7dc5aa8e6d32863c68e465c6c50e7` | 1 | 1 | 3 | `53cf55f4657b822930ad57a690af4ecdda4b8773b6398a7c1e140ed4c4ca6e35` |
| `users` | 1 | `853dd29a8e8d276ffafe9bebfb0efe59075549dabdf0262f79365ed61051042a` | 1 | 1 | 2 | `c8bf6793fa4aa52f17cb9cf95eaee67a90338ebb2a9c189a3d23fe9586cafd6f` |

## Alembic 0012 kod incelemesi

- Satır 1–8 migration amacını ve tek üst revizyonu tanımlar. `0011`, `0010` üzerine sensör kimlik bilgisinin sertifika son kullanma sütununu, batch receipt credential sütununu ve `ON DELETE RESTRICT` FK’sini ekler. `0011` downgrade’i TLS lineage kaybını engeller. Faz 4J provası bu sınırın altında işlem yapmadı.
- Satır 10–14 yalnız `detection_signals.event_ids` üzerinde `ix_detection_signals_event_ids` adlı GIN indeksini oluşturur. `event_ids` bir `uuid[]` sütunudur. Yeni tablo/sütun/FK, veri silme veya kayıplı dönüşüm yoktur. Beklenen katalog farkı `USING gin (event_ids)` ve Alembic revizyon değeridir.
- Satır 17–18 downgrade sırasında yalnız bu indeksi kaldırır. `env.py` online Alembic akışını transaction içine alır. PostgreSQL standard `CREATE INDEX`, `detection_signals` üzerinde `SHARE` lock alır ve yazıcılarla çakışır. Sıradan SELECT devam edebilir. Süre tablo boyutu, I/O ve bekleyen kilitlere bağlıdır. İzole 1,985 saniye Python/Alembic başlatma dahil duvar süresidir. Canlı bakım süresi bu sayıdan türetilmedi. [PostgreSQL 17 CREATE INDEX](https://www.postgresql.org/docs/17/sql-createindex.html) · [PostgreSQL 17 kilitler](https://www.postgresql.org/docs/17/explicit-locking.html)
- `detections.py` içindeki `event_id` filtresi, `@>` üyeliği ile kullanıcının erişebildiği gözlem için `EXISTS` koşulunu birlikte uygular. GIN `array_ops` hem `@>` hem `&&` sorgusunu destekler. Observation UUID listesi uygulama kanıtı olarak tutulur ve söz konusu liste fiziksel FK değildir. GIN görünürlük denetimini değiştirmez. `readiness.py` yerel geliştirmede `0011` ile beklenen `0012` arasındaki indeks farkını tolere eder. Katı kontrol `0011` için `schema_outdated`, `0012` için hazır döndürdü. İzole persister, detector, correlator ve replay, kolon/FK sözleşmesinin korunmasını doğruladı. [PostgreSQL 17 GIN](https://www.postgresql.org/docs/17/gin.html)

Migration dosyası SHA-256 `8ae06a68fcfa72edc566eff7877fbf83b5513b1c544ccf2f46874ca7030e9b8f`.

## İzole prova, kontrol edilen hata ve geri dönüş

| Kapı | Sonuç |
| --- | --- |
| İzolasyon | PASS. Proje `agnobet-v1r-0ea93a2b5df9`, ayrı ağ, PostgreSQL fixture, maintenance, rollback ve failure volume’leri, ayrıca ayrı Redis 8.4.8 ve credential volume’ü. Loopback dinamik portları ve sentetik kimlikler. Kaynaklar prova sonunda kaldırıldı. |
| Fixture ve baseline | PASS. Ayrı clean `0011` migration ile oluşturuldu, Faz 4D/4E altın PCAP ve sentetik hesap/model verileri aktarıldı. 19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka. |
| Yedek ve restore | PASS. AES-256-GCM, DPAPI CurrentUser ve ayrı anahtar. İki ayrı boş 17.6 hedefinde restore. 40 tablo, 41 FK, 114 indeks ve 4 sequence eşliği. Bilinen 43 CHECK gösterim farkı tam ifade çiftleriyle doğrulandı. |
| Kontrollü hata ve drift | PASS. Ayrı failure volume’ünde aynı adlı B-tree önceden oluşturuldu. Drift denetimi yakaladı. Kontrollü Alembic denemesi SQLSTATE `42P07` ile çıktı. `0011`, önceden var olan hata nesnesi, satırlar ve sequence’lar işlem sonrasında aynı. Ayrı rollback hedefi yeniden başlatıldı ve `0011` kanıtı eşleşti. |
| Şema ve restart | PASS. `0011 → 0012`, tek yeni geçerli ve hazır GIN, revizyon dışı 39 tablo imzası ile 41 FK ve dört sequence eş. İzole PostgreSQL restart sonrasında yeni şema ve tüm 40 tablo imzası aynı. |
| Gözlem → tespit | PASS. `@>` ve `&&` için bir pozitif ve sıfır negatif eşleşme. Her iki doğal plan `Seq Scan`. Oturuma özel uygunluk ölçümünde `Bitmap Index Scan`. Yerel runtime rolüyle yetkili HTTP filtresi 200 döndü. Pozitif UUID SQL sonucuyla eşleşti, bilinmeyen UUID 0 kayıt döndürdü. |
| Incident, Orbital ve readiness | PASS. API readiness 200, Incident liste/ayrıntı/kanıt ve kapsamlı Orbital bağlantıları, 3 vaka ve 1.330 Orbital gözlemi. Overview/Telemetry toplamları eş. Katı DB readiness `0011` sonrasında degraded, `0012` sonrasında up. |
| Owner ve runtime | PASS. Ayrı restore, `agnobet_owner_v1`, `agnobet_migrator_v1` ve `agnobet_runtime_v1` ayrımı ve 55 katalog ACL nesnesi. Migrator ile `-x role=agnobet_owner_v1`, GIN owner eşliği ve restart sonrası kısıtlı runtime erişimi. |
| Hedefli Python | PASS. Yedek bütünlüğü, arşiv üye yolu ve restore preflight için 12 test. Tam regresyon önceki değişmez RC2 kanıtına bağlıdır. |

İlk iki sentetik restore denemesi, CHECK ifadelerinin dump/restore sonrasında PostgreSQL tarafından eşdeğer biçimde yeniden gösterilmesi üzerine durdu. 42 sabit karakter dizisinde bileşen başına ve dizi düzeyinde aynı `text` dönüşümü, bir tamsayı CHECK’inde aynı `AND` koşullarının gruplanması gözlendi. Kabul yalnız 43 bilinen tablo/constraint ve tam ifade çifti ile sınırlı. Satır imzaları ilk tanılamada da eşleşti. Sapma listesi dışındaki tüm katalog farkları fail-closed kapısıdır. [Yedek kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)

## Redis 8.4.8 ve Git/RC2 koruma kanıtı

Canlı Redis `995589615ab2a7ed5559db1ccc6e87db8c3e7f63e0735486ab284800dd69f7e5`, `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`, `healthy`, `127.0.0.1:6380`, Faz 4I data volume’ü ve salt okunur R9C credential/config mount’ları ile korundu. 8.4.8 binary, AOF health, named API/worker TCP auth, ACL dry-run, `default off`, sıfır eski verifier ve anonim reddi yeniden doğrulandı. Önce/sonra 16 boş DB, stream/DLQ yokluğu, sıfır harici istemci ve mutation sayaçları eşleşti. Canlı stream boş olduğundan canlı replay/canary yürütülmedi. [Faz 4I kesim kanıtı](V1_REDIS_848_CUTOVER_EVIDENCE.md)

`main` HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, tree `c527fd02aa4521a83efb6c4852005600a00b8d1f`, index boş ve izlenen ağaç temiz. 115 yolun checkpoint’i, 951 arşiv üyesi, 943 Git blob eşliği ve sekiz model artefaktı doğrulandı. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Faz 4J raporları izlenmeyen dosyalardır. Git commit, tag veya push yapılmadı. [RC2 matrisi](V1_RC2_TEST_MATRIX.md) · [Faz 4F checkpoint](V1_PHASE_4F_CHECKPOINT_REPORT.md)

Ölçüm ve prova kanıtı `%LOCALAPPDATA%/AgNobet/v1-phase4j-20261130` altında. `live-before-v2.json`, `live-after.json`, iki ACL envanteri, `check-normalization.json`, `rehearsal.json`, `role-and-filter-rehearsal.json` ve `immutable-rc2-proof.json` ilgili kontrolleri kaydeder. Ham canlı satır, parola ve Redis verifier rapora kopyalanmadı.

## Canlı onay ve açık yayın kapıları

Canlı geçiş için operatör açık kullanıcı onayıyla bakım penceresini, tahliyeyi, güncel şifreli `0011` yedeğini, ayrı restore’u, `0012` migration’ını ve onaylı PostgreSQL restart’ını kayda almalıdır. Her P0 koşulu bakımı durdurur. Beklenmeyen kimlik/revizyon/hash, açıklanamayan yazıcı veya lock, alan yetersizliği, restore/hatalı FK/imza, geçersiz indeks, API/Redis readiness hatası ve güvenilir rollback eksikliği işlem yapılmasını engeller. Canlı kabul yalnız bakım sonrası matrisin tamamı geçtiğinde yazılır. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

RC2 yerel sentetik demo **GO**, Faz 4F yerel checkpoint **ACCEPTED**, Faz 4I canlı Redis 8.4.8 **ACCEPTED**. Canlı PostgreSQL `0012` ayrı onay bekliyor. Bağımsız Windows **Phase 4G BLOCKED**. Fiziksel mobil GPU, manuel ekran okuyucu ve gerçek güç kesintisi kanıtları açık. **Resmî yerel v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.** [Açık RC2 kapıları](V1_RC2_OPEN_ISSUES.md) · [Bağımsız Windows durumu](V1_PHASE_4G_REPORT.md)
