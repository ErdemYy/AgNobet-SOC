# AğNöbet v1.0 — Faz 4C Redis AOF kurtarması

29 Kasım 2026 · İzole Windows/Docker Desktop provası

**V1 PHASE 4C REDIS RECOVERY FIX VALIDATED — LIVE CHANGE REQUIRES APPROVAL**

**RC2 hazırlığı** Yerel Redis kurtarma düzeltmesi doğrulandı. RC2 oluşturulmadı. RC2 finalinde tam regresyon ve ayrı Windows kabulü gerekir. Phase 5C BLOCKED. Production NO-GO.

## 1. Hata ve gerçek kök neden

Redis 8.2.11, R9C profilinde aynı beş sentetik stream kaydını yükledi. Her iki grupta PEL’de olması gereken `4-0` kayboldu ve Redis ile API hazır raporladı. Detectors cursor’ı `4-0` yerine `2-0` kaldı. `entries-read` 4’ten 2’ye, lag 1’den 3’e döndü. Persisters grubunda cursor `4-0` kaldı, PEL farkı ayrı ölçüldü.

Redis 8.2.11 başlangıçta ACL dosyasını veri yüklemesinden önce uygular. Multipart AOF yükleyicisi bağlantısız bir iç istemci oluşturur. İlk kullanıcı bağlamı `default` olur. Incremental AOF, transaction dışındaki `XADD` ve `XACK` işlemlerini ve transaction içindeki `XCLAIM` / `XGROUP SETID` işlemlerini içeriyordu. Redis 8.2.11, iç istemcideki `EXEC` sırasında ACL denetimini yeniden uyguladı. PEL ve cursor güncellemeleri bu denetimde reddedildi. `ACL LOG` kaydındaki `multi` ve `default` bağlamı ile başlangıç kaydındaki ACL hatası bunu doğruladı. AOF manifestindeki base RDB ve incremental dosya ayrı ayrı envantere alındı. [Başlangıç sırası](https://github.com/redis/redis/blob/8.2.11/src/server.c#L7050-L7060) · [AOF yükleyicisi](https://github.com/redis/redis/blob/8.2.11/src/aof.c#L1340-L1360) · [EXEC davranışı](https://github.com/redis/redis/blob/8.2.11/src/multi.c#L163-L199)

## 2. Seçenekler ve uygulanan düzeltme

| Seçenek | Değerlendirme |
| --- | --- |
| 8.2.11 güvenli ACL ve planlı checkpoint | Planlı bakımda base RDB ve ayrı RDB snapshot işe yarar. Snapshot sonrası incremental grup durumunu koruma sorunu sürer. |
| Geçici recovery ACL veya farklı başlangıç sırası | Ek yetkili çalışma modu ve operatör hatası yüzeyi getirir. R9C rol kuralları aynen kalan sabit upstream düzeltme tercih edildi. |
| Redis 8.4.8 resmi Linux amd64 imajı | İç AOF istemcisinin yükleme yolu istemci ACL kurallarını koruyarak düzeltilmiş. Aynı 8.2.11 arşivi, düzeltme sonrasında eksiksiz açıldı. |
| Uygulama replay’i ve operatör kontrolü | Mevcut payload için çift yazımı önler. Kayıp stream yükünü geri getiremez. Tutarsızlıkta kaynakla uzlaştırma ve yazıları kapalı tutma gerekir. |

Yerel kabul ve prova imajı `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` olarak sabitlendi. Redis binary sürümü **8.4.8**. Paketleme envanteri aynı kaynaktan pin’i okur. Read-only runtime preflight canlı 8.2.11’i `legacy_aof_recovery_review_required` olarak gösterir. [Upstream düzeltme](https://github.com/redis/redis/pull/14545) · [8.4.8 kaynak doğrulaması](https://github.com/redis/redis/blob/8.4.8/src/multi.c#L167-L181) · [8.4.8 sürümü](https://github.com/redis/redis/releases/tag/8.4.8)

## 3. ACL, AOF ve plansız kesinti

Aynı 8.2.11 SIGKILL arşivi hem eski imajda hem adayda, yeni volume’lerde ve aynı R9C varsayılan kapalı/named rollerle ölçüldü. Adayda beş payload, her iki cursor, `entries-read`, lag, PEL ve tüketici sayaçları eşleşti. Adayın kendi incremental AOF’u, planlı checkpoint, ayrı SIGTERM ve SIGKILL, pending ile yeniden başlatma, AOF+RDB, RDB-only ve ikinci açılış aynı referansa göre yeniden doğrulandı.

Her senaryoda varsayılan bağlantı ve rastgele `AUTH default` reddedildi. Sağlık rolü yalnız PING’e izin verdi. Named API okuma geçti ve stream yazımı reddedildi. Named worker gerçek stream işlemlerini yaptı. API/worker yönetim komutu ve worker kapsam dışı key yazısı reddedildi. Salt okunur ACL tanılamasını izole, tek kullanımlık prova hesabı yaptı. Yapılandırma, ACL ve credential arşive kopyalanmadı. [Kurtarma matrisi](V1_REDIS_RECOVERY_MATRIX.md)

## 4. Replay ve PostgreSQL

Altın PCAP kuyruğunda checkpointsiz SIGKILL sonrasında stream, iki grup ve beş PostgreSQL tablo imzası eşleşti. AOF yüklemesi ACL hatası veya truncate bildirimi vermedi. Tam replay 1.331 kopyayı tanıdı ve sıfır yeni kalıcı gözlem, tespit veya vaka üyeliği yazdı. Ağ gözlemleri 1.330, tespitler 16, vakalar 3, vaka üyelikleri 8 ve audit kayıtları 3 olarak kaldı. İki grup ve dead-letter kuyrukları boşaldı.

Operatör denetimi eksik payload, PostgreSQL’de karşılığı bulunmayan ACK ve beklenmeyen consumer/PEL farkını ayrı nedenlerle durdurdu. Sağlıklı HTTP veya Redis PING tek başına replay onayı vermez. Kaynağa göre doğrulanmış inventory yoksa işçiler bekletilir. [Kurtarma kılavuzu](../runbooks/V1_LOCAL_RECOVERY.md)

## 5. Hedefli regresyon ve PCAP

- Yeni PostgreSQL ve Redis ile izole pytest koşusunda **191 geçti**, hata ve skip sıfır. Detector ve correlator uygulama testleri, ACL/rotasyon, e2e kaynak koruması, release/preflight ve rapor redaksiyonu kapsandı.
- İlk doğrudan pytest çağrısı geliştirme profilinden bağlantı ayarları aldı. PostgreSQL ve Redis kimlik doğrulamayı reddetti. Yeniden koşuda geçici ve açıkça atanmış loopback servisleri kullanıldı.
- `uv run --locked python -m scripts.v1_local_acceptance --prepare-images` geçti. 19.259 paket, Suricata 711, Zeek 619, 1.330 gözlem, 16 tespit, üç vaka. İki grupta pending/lag ve dead-letter sıfır. Faz 1B analist zinciri için 390 ve 1.440 px Edge ile yedi smoke geçti.
- Ruff ve format denetimi geçti. Daybreak / Codex Security Cloud **SKIPPED**. Bildirilen kimlik doğrulama engeli nedeniyle yerel prova ve karar Daybreak’e bağımlı tutulmadı.

## 6. Kalan risk ve canlı geçiş

`appendfsync everysec` altında gerçek OS veya fiziksel güç kesintisinde son yazılar kaybolabilir. Buradaki SIGKILL deneyleri süreç duruşunu kapsadı. Eski imaj için geri dönüşte değişmez geçiş öncesi yedek gerekir. Yeni imajın yazdığı dosyalar üzerinde eski imajla yerinde geri dönüş doğrulanmadı. Aday imajı canlıya almak, ayrı restore/uzlaştırma ve kullanıcının açık bakım onayı gerektirir.

## 7. Değişen dosyalar ve koruma

- `scripts/v1_local_acceptance.py`, `scripts/v1_local_rehearsal.py` ve `scripts/v1_local_release.py` imaj pin’i, güvenli prova ve preflight.
- `scripts/v1_redis_recovery.py` karşılaştırma, replay kapısı ve izole regresyon. `scripts/test_v1_local_release.py` preflight testleri.
- Faz 4C raporları, sekizinci checkpoint grubu ve yerel recovery runbook’u.

HEAD `c9b30d7` ve Git index boş. Phase 4C’ye ait dokuz yol dışında RC1’deki 942 dosya ve model artefact’ları bayt düzeyinde eşleşti. Checkpoint izin listesi toplam 111 benzersiz yolu kapsar. 943 kaynak yolunda 11 bilinen yerel değer ve anahtar/token kalıpları tarandı, bulgu çıkmadı. Canlı container kimliği, imaj, başlangıç zamanı ve mount bilgileri eşleşti. Canlı PostgreSQL 17.6/`0011` ve Redis 8.2.11 R9C korundu. Test sonuçları repo dışı `%LOCALAPPDATA%/AgNobet/v1-phase4c-20261129` dizinindedir. [Checkpoint planı](V1_RC1_TEST_MATRIX.md#faz-4c-tam-yol-izin-listesi)
