# INTEG-02 · Ana API testlerinin kurtarılması

21 Aralık 2026 · Windows 11 · Python 3.12.16 · PostgreSQL 17.12 · Redis 8.2 · Alembic 0012

**269 test, 268 geçti, 1 başarısız, 1 kapanış hatası.** Çıkış kodu 1. Kapanış ayrı test sayılmadı. INTEG-01'de 262 geçmiş, 7 başarısız olmuş ve 2 kapanış hatası görülmüştü. Test dosyaları, ürün yetkileri ve kök süreç koruması değişmedi.

## Dokuz bulgunun ayrımı

Önce INTEG-01'in yerel pytest çıkışı, ardından testlerin kullandığı anahtarlar, relay, stream tüketicisi ve kapanış fixture'ı incelendi. Eski hesapta birden çok izin eksikti. `finally` içindeki DEL reddi asıl işlem hatasını örtebildiğinden, günlükte yalnız anahtar reddi görülen her satırı tek bir komuta bağlamak mümkün değil.

| Test veya aşama | Kök neden ve doğrulanan sonuç | Sınıf |
|---|---|---|
| phase5c · relay_backoff_and_commit_before_ack_reconciliation | Test akışı izin kapsamı dışındaydı. Geri çekilme, yeniden kuyruklama ve veritabanı commit'i sonrası ACK uzlaştırması geçti. | Test ortamı |
| sensor_inbox · redis_refusal | İlk bağlantı reddi testin beklenen girdisi. Ardından gerçek test akışına erişim reddediliyordu. TLS kabul ve kurtarma geçti. | Test ortamı |
| sensor_inbox · partial_redis_write | Test anahtarı reddi kısmi yazma sonrası toparlanmayı engelledi. Lua ile hata enjeksiyonu ve yeniden teslim geçti. | Test ortamı |
| sensor_inbox · consumer_before_metadata | Aynı test anahtarı kısıtı. Tüketicinin metaveriden önce çalıştığı sıra ve uzlaştırma geçti. | Test ortamı |
| dead_letter_retention_and_authorized_recovery | Test akışı ve temizleme anahtarları kapsam dışıydı. Saklama, yetkisiz denemenin reddi ve yetkili kurtarma geçti. | Test ortamı |
| conflicting_persistent_evidence_is_quarantined_without_overwrite | XGROUP CREATE reddedildi. Yeni koşuda çelişen kayıt karantinaya alındı, mevcut kanıt korunarak test geçti. | Test ortamı |
| encrypted_synthetic_database_and_evidence_restore | Docker alt süreci engellendi. Geri yükleme BLOCKED. | Ortam kısıtlaması |
| Aynı testin kapanışı | Kök fixture engellenmiş başlatma girişimini ayrıca kaydedip kapanışı başarısız kılıyor. | Ortam kısıtlaması |
| intelligence_is_exact_observation_context_and_sensor_scoped kapanışı | Oturum kapsamlı scratch_settings içindeki SCAN reddi son testin adına yazılmıştı. Bu kapanış geçti. API Redis indeksinde sonda 0 anahtar vardı. | Test ortamı |

Bu dokuz bulguda doğrulanmış uygulama hatası yok. [Önceki rapor](INTEGRATION_TEST_REPORT.md) tarihsel karşılaştırmadır.

## Yeniden çalıştırma ve yetki sınırı

1. Yalnız bu işe ait etiketli, geçici servisler ve özel Docker ağı kullanıldı. Ana makinede dinleme yalnız 127.0.0.1 üzerinde dinamik portlara bağlandı. PostgreSQL veri dizini ve Redis /data tmpfs kullandı. Redis kalıcılığı kapalı, kök dosya sistemi salt okunur, kullanıcı 999, Linux yetenekleri kaldırılmıştı. Geliştirme veritabanı, kullanıcıları ve 6380 kullanılmadı.
2. Test başına yeni rastgele sır üretin. Aşağıdaki ACL kapsamı yalnız ayrılmış test sunucusu içindir. Varsayılan kullanıcı kapalı. Başlangıçta API indeksinin boş olduğu doğrulandı. SCAN anahtar adı keşfini önekle güvenli biçimde sınırlamaz. Paylaşılan Redis'te bu reçeteyi uygulamayın.
3. `AGNOBET_ENV=test`, `AGNOBET_DATABASE_URL`, `AGNOBET_REDIS_URL` ve `AGNOBET_PG_TOOLS_CONTAINER` yalnız test sürecinde sağlandı. Sahiplik etiketli `agnobet-phase5cr-<tag>-postgres` ve `agnobet_phase5cr_api_test` kullanıldı. `python -m alembic -c apps/api/alembic.ini upgrade head` ardından `python -m pytest apps/api/tests -v --tb=short` çalıştırılır. Bu koşuda ayrıca önceki yerel `-p bounded` eklentisi iki öncelikli modülün asenkron testlerine 35 saniye üst sınır koydu. Süre aşımı ve atlama olmadı.
4. AuthKit kendi rastgele veritabanını açıp kaldırdı. Yalnız testlere ait event/DLQ anahtarları ve fixture'ın taradığı giriş sayaçları silindi. Genel silme ve ACL yönetimi yok. E2E için ayrı veritabanları ve farklı Redis indeksleri kullanıldı.

| Yetki alanı | İzinler |
|---|---|
| API test bağlantısı, indeks 14 | PING, SELECT, SCAN |
| `agnobet:auth:fail:*` | MGET, TTL, INCRBY, EXPIRE, DEL ve MULTI/EXEC işlemi |
| `agnobet:test:*:events`, `agnobet:test:*:dlq` | XGROUP CREATE, XINFO GROUPS, XADD, XLEN, XRANGE, XPENDING, XREADGROUP, XACK, EVAL ve DEL |
| Son E2E hesabı | PING, SELECT, yukarıdaki giriş işlemleri, yalnız `agnobet:network-events:v1` için XLEN ve XINFO GROUPS, yalnız `agnobet:network-events:dlq:v1` için XLEN. SCAN ve stream yazımı yok. |

İzinler Redis seçicileriyle ayrıldı. API hesabında kapsam dışı XLEN, stream anahtarında SET, giriş anahtarında GET ve ACL WHOAMI reddedildi. İlk tarayıcı hesabında telemetri okuması eksikti. `telemetry.py` doğru biçimde degraded döndürdü. Ayrı geçici Redis'te yalnız yukarıdaki iki okuma eklendi. Üretim ayarı değişmedi.

### Tekrar koşusu için Redis 8.2 şablonu

Her koşuda yeni, yalnız AğNöbet testlerine ait örnek kullanın. Aşağıdaki ortak satırlara yalnız ilgili kullanıcı satırını ekleyin. Yer tutucu yerine o örnek için üretilen rastgele parolanın küçük harfli 64 karakterlik SHA-256 özetini koyun. Parolayı veya üretilen dosyayı depoya yazmayın.

```text
save ""
appendonly no
user default off
```

API pytest için

```text
user api on #<sha256> -@all +ping +select +scan ( +del +mget +ttl +multi +exec +incrby +expire ~agnobet:auth:fail:* ) ( +del +xgroup|create +xinfo|groups +xadd +xlen +xrange +xpending +xreadgroup +xack +eval ~agnobet:test:*:events ~agnobet:test:*:dlq )
```

Playwright için

```text
user web on #<sha256> -@all +ping +select +multi +exec ( +mget +ttl +incrby +expire +del ~agnobet:auth:fail:* ) ( +xlen +xinfo|groups ~agnobet:network-events:v1 ) ( +xlen ~agnobet:network-events:dlq:v1 )
```

Yapılandırmayı salt okunur bağlayın. Testten önce konteyner kimliğini, görev etiketini ve loopback port eşlemesini doğrulayın. Başka projeye ait bağlantı veya veri görülürse çalıştırmayın. Bitirirken yalnız kaydedilen görev kimliklerine ait geçici kaynakları kapatın. İndeks seçimi tek başına erişim sınırı sağlamaz.

## Geri yükleme ve bütünlük sınırı

`apps/api/tests/test_phase5c_hardening.py` kaynak tablo özetini, denetim kontrol noktasını ve migration eşliğini alıyor. Ardından `scripts/phase5b_database.py:postgres` sahipliği denetlemek için docker inspect çağırıyor. Kök `conftest.py` bu çağrıyı süreç başlamadan engelledi. `run_real_engine_tests.py` onayı da Docker'ı kapsamıyor. Koruma altında desteklenen tam yol bulunmadı. Dump, hedef veritabanı, pg_restore ve geri yükleme sonrası eşitlik doğrulanamadı. Bu testin sonucunu PASS saymayın.

Bağımsız kontrol için tamamlanmış ilk E2E veritabanı iki kez okundu. 40 tablo, 1.978 satır, 0012 ve doğrulanmamış yabancı anahtar sayısı 0. Her iki okumada da aynı sonuç alındı.

- Sıralı tablo özetleri JSON SHA-256 `359bdb0a7d7a8dc330f62d455c8b43c54db799574e13711e238c409a26f902e2`
- Denetim kontrol noktası SHA-256 `ac56cfaca464900f4a9734cb8d7ce056bcd78624ddf8d18df8ed741fc6292143`

Yanlış anahtar, bozulmuş veya kesilmiş arşiv, yanlış başlık, yol geçişi, eksik ve değişmiş kanıt ile migration uyumsuzluğu reddedildi. Kanıt üyeliği, tekrar ve çelişen delilin korunması geçti. Tam geri yüklemenin kabulü için desteklenen izole yürütmede kaynak/hedef tablo ve denetim özetleri, sentetik kanıt baytları, migration ve yabancı anahtarlar birlikte doğrulanmalı.
