# AğNöbet — Faz 4K-S migrator profil güvenliği test matrisi

1 Aralık 2026 · **Profil düzeltmesi ve kimlik doğrulama PASS · MIGRATION_ALLOWED = FALSE**

Sentetik testler gerçek migrator parolasını kullanmadı. Windows ACL testi bir geçici profil dosyasına önce beklenen iki erişim girdisini, sonra genişletilmiş bir okuma girdisini uyguladı. Bağlantı testleri sahte fabrika kullandı. [Faz 4K-S raporu](V1_PHASE_4KS_MIGRATOR_REMEDIATION_REPORT.md)

| Alan | Gözlenen sonuç |
| --- | --- |
| Doğru kaynak | Yürütücü yalnız kanonik yerel profil yolunu okudu. |
| Eski kaynak engeli | Sentetik eski JSON varken korumalı profil eksikse bağlantı fail-closed durdu. |
| Bozuk veya eksik profil | Eksik URL anahtarı, duplicate/ek anahtar, bozuk dotenv, placeholder, bozuk percent kodu ve boyut sınırı reddedildi. |
| ACL ve owner | Yetkisiz ACL, dosya açılmadan reddedildi. Gerçek Windows DACL adaptörü sentetik korumalı dosyayı kabul etti, ek Windows Users okuma iznini reddetti. |
| Dosya yolu bütünlüğü | Dosya ve üst dizin reparse bayrağı, dosya kimliği değişimi ve Known Folder ile çelişen LOCALAPPDATA reddedildi. |
| Rol | Migrator için runtime, owner ve admin URL’leri reddedildi. Mevcut runtime çağrısı ayrı profili kullandı. |
| Hedef | Sürücü, rol, host, port ve database sapmaları, URL query veya fragment reddedildi. Geçerli percent kodlaması aynı değere çözüldü. |
| Override | DB URL, dosya URL, migrator profil değişkeni, PGHOST ve PGSSLMODE ile çakışma fail-closed durdu. |
| Secret redaksiyonu | Bozuk profil ve sahte `28P01` için mesaj, log ve stdout/stderr’de sentetik secret yok. `28P01` tek denemede güvenli kod olarak kaldı. |
| Bağlantı ve yetki | Fabrika bağlantıdan önce read-only başlangıç ayarı aldı. Tek SELECT, yanlış rol, DB, sürüm, revizyon, yazılabilir oturum ve hatalı yetki sonuçlarını reddetti. |
| Migration engeli | CLI upgrade argümanını reddetti, migration ve bakım girişleri bağlantı kurmadan kapandı. Kanıt işareti ikinci canlı probe çağrısını engelledi. |
| Canlı salt okunur smoke | Bir TCP oturumu, migrator rolü, 17.6, `0011`, `transaction_read_only=on`, owner üyeliği PASS. Başlangıç ve son koruma kanıtı eşleşti. |

## Koşu sonuçları

- **48 PASS** · Yeni profil, Windows ACL ve yürütücü testleri. İlk sentetik koşularda Windows, dosya yolu ve açık dosya tanıtıcısı için farklı `ctime` bildirdi. Kimlik karşılaştırması cihaz, inode, boyut ve son yazma zamanına sabitlendi. Dosya değişimi ayrı bir testle doğrulandı.
- **27 PASS, 24 deselected** · Mevcut Settings ve dosya tabanlı secret regresyon seçkisi.
- **PASS** · Yeni loader ve testler için proje Ruff denetimi. Tarihsel yürütücüden türetilen kopya ve envanter aracı için derleme/sözdizimi denetimi.
- **PASS** · Önce/sonra PostgreSQL, Redis, Docker envanteri, Git/RC2, şifreli yedek ve durdurulmuş rollback eşliği.

Yerel kanıt dizini `%LOCALAPPDATA%/AgNobet/v1-phase4ks-20261201`. `synthetic-results.xml`, `auth-attempt.json`, `auth-result.json`, `before.json` ve `after.json` sonuçları kaydeder. Faz 4K’nın onay kapısı `FALSE` kaldı.
