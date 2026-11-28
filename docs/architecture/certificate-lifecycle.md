# Sertifika yaşam döngüsü — Phase 5C

Genel uzak alım kapalıdır. Doğrulama doğrudan `server_context` ile kabul edilen
SSL socket'ten yapılır. OpenSSL zincir, sertifika zamanı, istemci amacı ve anahtar
sahipliğini doğrular; `peer_identity` ayrıca CA olmayan yaprak, ClientAuth EKU,
tek canonical UUID SAN ve SHA-256 fingerprint üretir. Fingerprint zincir
doğrulamasının yerine geçmez. Forwarded/header iddiası kimlik değildir.

Her HTTP isteğinde peer tekrar okunur; PostgreSQL sensör/credential kilidi,
authenticated_at, expiry ve revocation kontrolü yapılır. Açık bir TLS bağlantısı
rotation/revoke sonrası eski yetkiyi korumaz. Enrollment sensör ve fingerprint
ile bağlanır. Hazırlama/onay eski aktif kimliği değiştirmez; yeni mTLS redeem
başarıyla commit olduğunda eski kimlikler atomik iptal edilir. Eşzamanlı redeem
satır kilitleriyle tekilleşir. İptal geri alınmaz; yeni kayıt gerekir.

`certificate_status` yalnız backend'in doğruladığı certificate_expires_at ve
authenticated_at alanlarını kullanır. `valid`, `expiring_soon`, `expired`,
`revoked`, `not_verified`, `unknown`; eşik
`AGNOBET_CERTIFICATE_EXPIRY_WARNING_SECONDS` (60–7.776.000, varsayılan 86.400).
Kalan saniye negatif olabilir; sınırda expiry <= now reddedilir. Saat timezone
aware olmalıdır. Sertifika durumu, credential TTL, envanter, heartbeat ve veri
kabulü birbirinden ayrıdır. `valid` yakın tarihli trafik veya bağımsız CA revocation
sorgusu yapıldığı anlamına gelmez; uygulamanın iptali PostgreSQL kaydındadır.

Operatör: bitiş uyarısını incele → yeni cihaz anahtarı/CSR ve CA sertifikası →
fingerprint hazırlama → ayrı ADMIN onayı → güvenli tek kullanımlık teslim → gerçek
mTLS redeem → yeni kimlikle heartbeat/batch doğrula → eski kimliğin reddini doğrula.
Başarısız redeem halinde eski kimlik, kendi süresi/iptali izin veriyorsa sürer;
eski sertifika süresini uzatan fallback yoktur. Özel anahtar PG/Redis/UI'ye yazılmaz.

İzole LaboratoryPKI üretim CA'sı değildir; OS trust store'a eklenmez. Üretim
CA/CSR hizmeti, cihaz keystore'u, CRL/OCSP dağıtımı, otomatik yenileme, bağımsız
saat/NTP alarmı ve anahtar kurtarma işletimi **BLOCKED**. Gerçek sertifika
yayımlanmadı. Testlerde gerçek loopback TLS, yanlış CA/UUID/fingerprint, eksik
ClientAuth amacı, geçmiş/gelecek sertifika, rotation/revoke ve replay sınanır.
