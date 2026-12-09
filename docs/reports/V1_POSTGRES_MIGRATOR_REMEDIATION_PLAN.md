# AğNöbet — PostgreSQL migrator düzeltme planı

1 Aralık 2026 · **Seçenek A — yanlış profil seçimini düzeltme · Açık kullanıcı onayı bekliyor**

Faz 4K yürütücüsü tarihsel rol kurulum JSON’unu seçti. Faz 4K-R, repo dışındaki mevcut korumalı migrator profilinin doğru canlı hedefte salt okunur TCP erişimi verdiğini doğruladı. Plan yalnız kaynak seçimini düzeltir. [Faz 4K-R raporu](V1_PHASE_4KR_MIGRATOR_AUTH_REPORT.md)

## Onay kapsamı ve uygulama

1. Operatörden bakım yürütücüsünün migrator kaynağını değiştirmek için açık onay alın. Talep edilen kaynak `%LOCALAPPDATA%/AgNobet/local-dev/migrator.env` içindeki `AGNOBET_DATABASE_URL`. Bu onay parola rotasyonu, rol/HBA değişikliği ve canlı migration yetkisi vermez.
2. Faz 4K’nın kanıt dosyalarını ve önceki yürütücüyü arşivsel olarak koruyun. Onaylı sonraki çalıştırma için yeni özel çalışma dizininde hazırlanan yürütücü, yalnız belirtilen dosyayı okuyup URL’yi süreç belleğinde doğrulasın. Yalnız `postgresql+asyncpg`, `agnobet_migrator_v1`, `127.0.0.1:5432`, `agnobet` ve beklenen bağlantı seçenekleri kabul edilir. Operatör/SYSTEM ACL, dosya sahipliği ve yönlendirilmemiş gerçek yol kontrol edilir. Dosya yoksa, ACL saparsa veya parse hatası varsa durulur.
3. Bakım child process’ine yalnız doğrulanmış DB URL’sini süreç ortamından verin. Bu iş için miras alınmış `AGNOBET_DATABASE_URL_FILE`, DB URL ve dotenv kaynaklarının seçimi değiştirmediğini kontrol edin. Çözülen URL’nin girişle eşleşmesini bellekte doğrulayın. Tarihsel JSON, runtime profili veya operator hesabı için otomatik fallback yoktur. Parolayı ve URL’yi argv, stdout/stderr, trace, evidence veya çalışma dosyasına yazmayın. Kanıta yalnız kaynak adı, ACL özeti, redakte hedef ve sonuç girer.
4. Güncel kaynak kimliği ve `0011` doğrulandıktan sonra, yeni yedek veya ayrı restore adımları başlamadan önce tek sınırlı TCP bağlantısı doğrulayın. İşlem salt okunur olmalı. Beklenen `session_user` ve `current_user`, DB, PostgreSQL 17.6, Alembic `0011`, CONNECT/USAGE ve owner için `SET` üyeliğini doğrulayın. Uygulama runtime rolünün DDL ve owner sınırları korunur. Test başarısız olursa bir sonraki parola veya role geçmeyin. Oturumu kapatıp kapı sonucunu kaydedin.
5. Profil düzeltmesi sonrası canlı migration ayrı uygulama kararıdır. Bu aşamaya izin verilirse mevcut Alembic sözleşmesi `-x role=agnobet_owner_v1 upgrade 0012` olarak korunur. Doğrulama ve rutin uygulama süreçleri migrator profilini kullanmaz. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

## Etki ve geri dönüş

Etki, yalnız bakım sürecinin mevcut yetkili profili seçmesidir. Kalıcı uygulama profili, PostgreSQL roller ve yetkiler, HBA ve Redis değişiklik kapsamı dışındadır. Eski JSON zaten reddedildiği için onu otomatik geri dönüş hedefi olarak kullanmayın. Yeni yürütücünün kaynak seçimi veya tek bağlantı testi başarısız olursa işlemi sonlandırın. Geçici süreç ortamı süreçle birlikte kapanır. Canlı bağlantıları yeniden yönlendirmeden `0011` durumunu ve mevcut yedek/rollback kanıtını koruyun. Onaylı profil tekrar açılana kadar bakım durur.

URL encoding ve rol düzeltmesi seçenekleri için yeni kanıt yok. Parola rotasyonu ancak korumalı mevcut credential ileride geçersiz kalır ve ayrı yetki verilirse değerlendirilir. Bu durumda yeni credential güvenli kaynağa bağlanıp eski erişim kontrollü bir iptal planıyla ele alınır. Aynı bakım yürütmesinde otomatik rotasyon uygulanmaz.

## Bakımın yeniden açılması için kapılar

- Yetkili profil ve ACL doğrulandı, tek yeni salt okunur TCP bağlantısı geçti, migrator/owner/runtime ayrımı korundu. Log ve kanıt kayıtlarında sır bulunmadığı kontrol edildi.
- Canlı kaynak kimliği yeniden doğrulandı. `desktop-linux`, beklenen container/imaj/volume, PostgreSQL 17.6, Alembic `0011`, `0012` migration hash’i, indeks ve ACL baseline’ı, Redis health, Git ve RC2 eşleşiyor.
- Yazıcı, transaction, lock ve otomatik restart envanteri yeniden alındı. Faz 4K arşivi ve durmuş rollback hedefi korunuyor. Güncel baseline ve yazar tahliyesiyle eski yedeğin uygunluğu bakım penceresinde yeniden ölçülür. Canlı geçiş için runbook uyarınca o pencereye ait güncel şifreli yedek ve ayrı restore kanıtı alınır.
- Gerekli açık onaylar kaydedilir. `MIGRATION_ALLOWED` sıfırdan hesaplanır. Fail-closed `FALSE` kaydı yeni bakımın olumlu kararı yerine kullanılamaz. [Faz 4K kesim kanıtı](V1_POSTGRES_0012_CUTOVER_EVIDENCE.md) · [Yedek ve restore kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)

**Bu belge uygulama planıdır. Faz 4K-R hazır, canlı 0012 bakımı blokeli.**
