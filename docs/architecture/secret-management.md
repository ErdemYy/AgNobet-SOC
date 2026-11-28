# Secret envanteri ve rotation — Phase 5C

| Materyal | Mevcut kaynak | Erişim / rotation |
|---|---|---|
| PostgreSQL URL | SecretStr; env / özel runtime dosyası | API/runtime/migrator ayrı; yeni rolü provision et, test et, servisi yeniden başlat, eski LOGIN'i iptal et |
| Redis URL | SecretStr; API/worker ayrı ACL; env / dosya | Yeni ACL kimliğini ekle, ilgili servisi değiştir, ping/izin testi, eski kimliği iptal |
| TLS private key | LaboratoryPKI özel dizini; CA at-rest şifreli | Sensöre ait anahtar PG/Redis/UI'ye gönderilmez; yeni sertifika/enrollment |
| Enrollment token | Bellekte SecretStr, DB yalnız SHA-256; özel one-use dosya | 10 dk; tek kullanım; iptal sonrası yeni açık hazırlama/onay |
| Kullanıcı session | Rastgele opaque token; DB hash | Ayrı session-signing secret kullanılmaz; logout/credential değişimiyle session iptali |
| Intel servis materyali | Mevcut sağlayıcı secret ayarları | İlgili intel operatörü; API yapılandırması secret döndürmez |
| Backup anahtarı | Sentetik restore için bellek; artifact karantinası için ayrı özel ACL dosyası | AES-256; gerçek KMS/escrow/otomatik rotation yok |

`AGNOBET_DATABASE_URL_FILE`, `AGNOBET_REDIS_URL_FILE`,
`AGNOBET_WORKER_REDIS_URL_FILE` mutlak dosya yollarıdır. Açık constructor
değerlerinden sonra dosya mount'u, env, dotenv sırası uygulanır. Dosya seçilmişse
geçersiz/eksik dosyadan env'e sessiz fallback yoktur. Symlink, boş/çok satırlı,
placeholder, >8 KiB ve POSIX group/world erişimli dosya reddedilir. Pydantic
hatalarında input değerleri bastırılır. Windows'ta dosya ACL'si bu okuyucu
tarafından değerlendirilmez; korumalı üst dizin/provisioner zorunludur. Üretim
Windows ACL hardening bağımsız olarak doğrulanmamıştır.

Örnek: `AGNOBET_DATABASE_URL_FILE=/run/secrets/api_database_url`; dosya değerini
örneğe koyma. Dosyayı ilgili servis UID'sine okunur, diğer kimliklere kapalı
provision et. Docker Compose bind-file secret'larında uid/mode eşlemesinin host
desteğini doğrula; destek yoksa fail-closed başlatma hatasını izin gevşeterek
geçme. Windows geliştirme `.env` dosyaları değiştirilmedi.

Rotation otomatik değildir. Eski credential'ı silmeden yeni erişimi izole probe
ile doğrula; başarısız geçişte eski hâl yalnız hâlâ yetkiliyse kullanılabilir.
Compromise durumunda eski kimliği derhal revoke et; continuity adına bypass yok.
Vault/KMS/HSM, cihaz keystore ve OS servis hesabı izolasyonu **BLOCKED**.

Raporlama düzeltmesi sırasında oluşmuş iki ham hata artifact'inin şifreli aslı
özel Phase 5C karantinasında korunur. Bunun ayrı yerel anahtarı SID/SYSTEM ACL
altında bir dosyadır; üretim backup anahtar yönetimi olarak sunulmaz. JUnit/log
rapor kopyaları secret/URL redaksiyonundan sonra yayımlanır; test failure durumu
saklanır. Ayrıntı: Phase 5C security review S5C-07.
