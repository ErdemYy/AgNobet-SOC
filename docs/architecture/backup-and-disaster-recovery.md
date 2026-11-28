# Yedekleme ve felaket kurtarma — Phase 5C

Laboratuvar kabulü sentetik logical backup/restore içindir. Üretim backup servisi,
WAL arşivi, PITR, replica failover ve off-host immutable saklama kurulmuş değildir.
SQL dump tek başına tam DR değildir. Ortak development PostgreSQL durdurulmaz.

`backup_archive.py`: 256 MiB üst sınır, AES-256-GCM, rastgele 96-bit nonce,
sürümlü authenticated header; şifrelenmiş arşivin içinde metadata manifest'i,
her dosyanın boyutu/SHA-256'sı, PostgreSQL custom dump ve açıkça seçilmiş kaynak
dosyaları bulunur. Manifest de şifrelenir/doğrulanır. Anahtar 32 byte olmalıdır.
Yanlış anahtar, bozulma, eksik dosya, path traversal, duplicate archive adı,
migration uyumsuzluğu ve eksik/değişmiş kanıt reddedilir. Genel extract işlemi
yoktur; dosyalar bellekte açılır. Dump hiçbir zaman plaintext dosyaya yazılmaz.
Bu bounded yöntem büyük üretim backup'ı için streaming çözümü değildir.

## Prosedür

1. Kaynak sahipliğini ve veri sınıfını doğrula; testte yalnız yeni AuthKit sentetik
   DB kullan. Backup için salt okuma operatör erişimi seç; servis secret'ı verme.
2. Logical `pg_dump --format=custom --no-owner --no-acl` tutarlı PostgreSQL
   snapshot'ı alır. Harici kaynak dosyalarını ve manifest'i ayrıca seç/hashle.
   Quiescent kaynakta önce/sonra REPEATABLE READ tablo özetlerini karşılaştır;
   canlı üretimde ortak exported snapshot koordinasyonu ayrıca uygulanmalıdır.
3. Dump, migration, audit checkpoint ve kaynak hash manifest'ini bellekte birleştir,
   şifrele; yalnız ciphertext'i özel dizine yaz. Anahtarı arşivden ayrı, servis
   hesabıyla sınırlı kaynaktan sağla. Log/argv/rapora anahtar koyma.
4. Restore öncesinde AES authentication, manifest, gerekli kaynaklar ve beklenen
   migration head'i doğrula. Mevcut DB'ye restore yapma. Yeni, benzersiz
   `agnobet_phase5c_restore_<uuid>_test` oluştur; mevcut ad varsa işlemi reddet.
5. `pg_restore --exit-on-error --single-transaction --no-owner --no-acl`; tüm
   tablo adet/özetlerini, FK validation, audit checkpoint ve migration sürümünü
   karşılaştır. Kanıt dosyalarını kayıtlı hash'lerle karşılaştır.
6. Production restore sonrası owner/runtime grant'leri ve Redis ACL/namespace
   ayrıca yeniden provision edilmelidir; `--no-acl` bunları geri getirmez.
   Receipt canonical içeriği PostgreSQL'dir; Redis'i körlemesine otorite sayma.
7. Başarı/ret ve restore hedefini audit'e kaydet; dış backup operasyon audit'i ve
   off-host doğrulama işletimi henüz **BLOCKED**. Tatbikat kanıtı ayrı JSON/log'dur.

Tekrar üretim: `uv run python -m scripts.phase5c_validate pytest
apps/api/tests/test_phase5c_hardening.py -q` (önce yeni Phase 5C kaynakları
provision edilir). Yeni restore DB inceleme için korunur; eski kaynak silinmez.
Test anahtarı süreçte üretilir, saklanmaz; bu gerçek anahtar escrow'u değildir.

## Saklama ve işletim

Öneri önizlemesi: günlük 7, haftalık 4, aylık 12 şifreli kopya; kanıt/legal hold
ve hukuki politika onayı bunların önüne geçer. **Uygulanmış otomatik purge yoktur.**
Anahtar kaybı backup kaybıdır. Ayrı anahtar envanteri, escrow, recovery tatbikatı,
off-host kopya, şifreli physical backup/WAL ve ölçülmüş RPO/RTO üretim engelleridir.
Tatbikat süresi üretim RTO taahhüdü değildir. Host power-loss ve donanım fsync
garantisi **NOT TESTED**; process/consumer kurtarma bundan ayrıdır.
