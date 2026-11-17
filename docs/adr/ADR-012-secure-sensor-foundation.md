# ADR-012 — Güvenli sensör ve operasyon temeli

Tarih: 2026-11-17. Başlangıç: `7dd9585`. Durum: Phase 5A uygulama kararı;
kullanıcı kabulü beklenir. ADR-003/004/011 ile birlikte okunur.

## Güven sınırı ve karar

Sensör kaydı bağlantı veya veri doğruluğu kanıtı değildir. Mevcut `status`
alanının `registered/active/inactive/disabled/error` anlamları değiştirilmez.
Özellikle offline `active`, yakın zamanda yazılmış tarihsel PCAP kayıtlarıdır.
Yeni güven görünümü bundan ayrıdır: local_offline, unprepared, pending,
approved, credential_prepared, expired, revoked, disabled. Hiçbiri online
anlamına gelmez. Heartbeat/bağlantı ölçülmediğinde null/unknown döner.

Gelecek uzak kimlik için **mTLS** seçilir: standart TLS handshake özel anahtar
sahipliğini doğrular; sensör UUID'si ve sertifikanın SHA-256 parmak izi sunucu
kaydına bağlanır. Kısa süreli JWT tek başına çalınabilen bearer kimliğidir;
OIDC/STS ve iptal altyapısı gerektirir. mTLS de CA, sertifika yenileme, saat,
iptal ve güvenilir TLS sonlandırıcı kimliği gerektirir. Bunlar yoktur.
`X-Client-Cert`, forwarded header veya istemci JSON'u güvenilir kimlik sayılmaz.
Yeni dinleyici ve ingestion HTTP route'u **yoktur**; açılabilen bir remote
bayrak sunulmaz. Canlı capture ve üretim ML kapalı kalır.

## Yerel kontrol düzlemi ve enrollment çekirdeği

ADMIN + mevcut session/Origin/CSRF + loopback politikası: uzaktaki kayıt için
sertifika parmak izi hazırlama, ayrı açık onay ve iptal. Onay metadata'sı
özel anahtar sahipliği veya sertifika zinciri doğrulaması değildir.
Onay kaydı 10 dakika; aday kimlik süresi en fazla 24 saat.

İç servis çekirdeği onaylanmış kayda bir kez 256 bit `secrets` token üretir;
yalnız SHA-256 özeti saklanır, SecretStr süreç içinde döner. Token üretme ve
redeem **HTTP/UI üzerinden erişilemez**. Güvenli teslim ve mTLS adaptörü
tamamlanana kadar gerçek onboarding uygulanmaz. Çekirdek izolasyon testinde
çalıştırılır; token teslim edilmiş gibi UI gösterilmez. Redeem; kilitli kayıt,
tek kullanım, süre, sensör/sertifika eşleşmesi, etkin kayıt ve admin onayını
kontrol eder. Yeni kimlik eski sensör kimliklerini aynı transaction'da iptal
eder. Kimlik metadata'sı üretim erişimi sağlamaz. İptal ve başarı audit'i
aynı DB transaction'ındadır. Denenen HTTP reddetmeleri ayrıca audit edilir.
Kullanıcı oturumu hiçbir zaman sensör kimliği olarak kullanılamaz.

## Sözleşme ve mevcut pipeline

`sensor-batch/1` zarfı mevcut NetworkEvent 1.1'i korur. Sunucu bağlamından
sensör, motor, run, PCAP SHA-256 ve izin verilen offline origin alınır;
istemci bu alanları yükseltemez. Event-time `observed_at`, receive-time
`ingested_at`, processing-time DB `persisted_at` olarak ayrı kalır.
Zarf doğrulayıcısı salt iç fonksiyondur; yayın/ACK veya kabul makbuzu üretmez.
Uzak, live veya bilinmeyen kaynaklar mevcut offline DB'ye yazılamaz.
128 KiB JSON, 100 event, sınırlı derinlik, çakışan JSON key reddi;
şema, kaynağa bağlı UUIDv5, batch digest ve run/engine/sensor eşleşmesi doğrulanır.

Normalizers → Redis Streams → commit sonrası ACK → PostgreSQL, retry/DLQ ve
deterministik PCAP kimlikleri korunur. Bu bileşenler gelecekte adaptöre temel
olur; mevcut yayın yolu çok üreticili atomik kota ve güvenilir remote admission
sağlamaz. PG+Redis arasında atomik kabul yoktur: remote açılmadan durable
receipt/outbox, per-sensor rate limit ve fault-injection gereklidir.

## Saklama ve operasyon

Silme worker'ı yoktur. Doğrulanmış politika ve sınırlı, deterministik **dry-run**
raporu; kanıt bağımlılıkları çözülmemiş kayıtları eligible ilan etmez. Audit,
olay geçmişi ve kimlik iptal kayıtları otomatik silinmez. PostgreSQL boyutu,
gerçek kuyruk lag/pending/DLQ ve sensörün origin dağılımı okunur. Kullanım,
kota ve disk doluluğu birbirine karıştırılmaz; dosya sistemi taraması bu
aşamada yoktur. DB owner/superuser runtime hesabı, TLS/CA, WORM dış audit,
backup/restore ve kapasite doğrulaması üretim engelleridir.

## Migration ve doğrulama

0007 denetlendi. 0008 yalnız enrollment ve hazırlanmış credential metadata'sı
ekler; mevcut olayları ve audit trigger'larını değiştirmez. Geliştirme DB'si
migrate edilmez. Scratch'ta fresh, 0007→0008→0007→0008 ve veri/audit parite
testleri gerekir. Downgrade yalnız yeni tablolar boşsa çalışır; dolu metadata
bulunursa otomatik düşürmeyi reddeder. Gerçek deployment rollback'i operatör
incelemesi gerektirir. Testler ayrı DB ve Redis kaynaklarında yürütülür.

Kaynaklar: [Python secrets](https://docs.python.org/3/library/secrets.html),
[TLS istemci kimliği / RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html).
Bu karar OAuth uygulanmış veya CA kurulmuş olduğu iddiasını içermez.
