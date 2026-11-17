# ADR-013 — Kontrollü mTLS sensör bağlantısı ve kalıcı kabul

Tarih: 2026-11-17. Başlangıç: `47cc540` (Phase 5A kullanıcı tarafından
ACCEPTED/CLOSED). Durum: Phase 5B uygulama kararı; kullanıcı kabulü beklenir.
ADR-003/004/012 ile birlikte okunur.

## Sınır ve karar

Genel uzak alım `Literal[False]` kalır. Ana FastAPI/Next uygulamasına makine
enrollment, heartbeat veya batch route'u eklenmez. Ayrı `agnobet-sensor-lab`
aracı yalnız açık onay, loopback ve izole `agnobet_*_test` DB ile kullanılabilir.
Paket yakalama, uzak sensör deployment'ı ve gerçek trafik kabulü yoktur.

Makine kimliği doğrudan TLS oturumundan alınır: OpenSSL `CERT_REQUIRED`,
güvenilen CA zinciri, geçerlilik ve istemci amacı doğrulaması; ardından
`urn:agnobet:sensor:<UUID>` SAN profili ve DER SHA-256 fingerprint bağlaması.
HTTP forwarded/certificate başlıkları kimlik değildir. Hazırlanmış metadata
yetki vermez; yalnız gerçek TLS redemption `authenticated_at` üretir.
İptal, etkinlik ve süre her istekte DB'den denetlenir; açık eski bağlantı da
rotation sonrası yetki kazanamaz. Uygulama iptali TLS handshake sonrası,
veri kabulünden önce uygulanır; CRL/OCSP hizmeti uygulanmış sayılmaz.

JWT bearer yerine ADR-012'nin mTLS kararı uygulanır. Uvicorn/browser API'sine
header tabanlı kimlik eklemek yerine SSL transport'una erişen ayrı aiohttp
sınırı seçilmiştir. `aiohttp==3.14.5` ve `cryptography==50.0.2` bunun için
eklenmiştir; özel kriptografik protokol yoktur.

## Kayıt ve anahtarlar

ADMIN kaydı/metadata hazırlığı ve onayı mevcut session/RBAC/CSRF altında kalır.
Yerel işletmen CLI'si aktif ADMIN kimliği ile 256-bit, 10 dakika süreli,
tek-kullanımlı token'ı ACL korumalı geçici dosyaya teslim eder. Kalıcı DB'de
yalnız SHA-256 bulunur; frontend/API yanıtına token verilmez. Başarılı istemci
redemption sonrasında teslim dosyası tüketilir. Kullanılmamış dosya süre dolunca
yetki vermez; fiziksel güvenli silme veya secret-manager garantisi verilmez.

Laboratuvar CA anahtarı parola ile şifrelenir; parola argv/log/repoda tutulmaz.
CA iki gün, yaprak sertifikalar en fazla 12 saat ve CA süresini aşmayacak
şekilde verilir. Yaprak anahtarları yalnız korunan yerel dizindedir. Üretim
keystore'u, harici cihazda CSR/anahtar üretimi ve CA işletimi ayrı önkoşuldur.

## Kalıcı kabul

`sensor-batch/1` değişmez: en fazla 100 olay, 128 KiB, derinlik 16.
Sensör/motor/run/PCAP hash'i sunucu grant'i ile eşleşir; yalnız
`lab_fixture / lab_simulation` kabul edilir. Eski PCAP UUID'leri değiştirilmez.
Alım zamanı ve üretici metadata'sı sunucudan gelir; olay zamanı ayrı, tarihsel
veya güvenilirliği sınırlı bir iddiadır. Beş dakikadan ileri olay zamanı reddedilir.

PostgreSQL inbox kalıcı kabul kaynağıdır. Sensör kilidi, global kapasite kilidi,
makbuz, olay anahtarları, kota/sayaç ve audit tek transaction'dadır. ACK ancak
commit sonrası verilir. `synchronous_commit=on` uygulanır; `fsync` veya
`full_page_writes` güvenli değilse alım reddedilir. Varsayılan laboratuvar
sınırları: 30 istek/sensör/dakika, 20 bekleyen makbuz/sensör, 100 global
bekleyen makbuz ve 256 MiB DB. Run grant'i ayrıca en fazla 10.000 olaydır.

Relay yalnız ayrılmış lab stream'ine yazar. Atomik Redis Lua işlemi kapasiteyi
kontrol eder; otomatik MAXLEN trimming yoktur. Mevcut persister, retry,
ack-after-commit ve DLQ yeniden kullanılır. Redis kesilse de PG makbuzu kalır.
Yayın/metadata arasındaki crash tekrar teslim edilebilir; kalıcı olay kimliği
duplicate'i engeller. Tam batch replay aynı makbuzu döndürür; çakışan/örtüşen
farklı içerik 409 alır. Kalıcı gözlem içeriği makbuzla çelişirse üzerine
yazılmadan karantinaya alınır. Bilinmeyen yayın zamanı uydurulmaz.

## İşletim ve sonuçlar

Heartbeat yalnız sertifikası doğrulanmış kimlikten, sunucu kabul zamanı,
credential başına artan sequence, ±60 saniye istemci saati ve saniyede en
fazla bir kabul ile saklanır. 90 saniyelik tazelik gerçek TCP bağlantısının
kesintisiz açık olduğuna garanti değildir. UI `recently verified/stale`
kullanır; eski PCAP/API bağlantısı heartbeat sayılmaz.

Runtime SQL hesabı superuser/owner olamaz. Bağlantı kontrolü bunu test dışı
runtime'da reddeder; migration ayrı, açık owner-role yoludur. API Redis kimliği
stream yazamaz; worker kimliği anahtar/komut ACL'siyle ayrıdır. Yerel Docker
işletmeni ve aynı OS hesabındaki operator sırları üretim izolasyonu sayılmaz.

0008 incelendi; 0009–0011 additive'dir. Dolu TLS/inbox kanıtını kaybettirecek
downgrade engellenir. Yedek/restore ve eski tablo hash karşılaştırması yapılır.
Destructive cleanup açılmaz. Sonuçlar [teknik rapor](../reports/phase-5b-technical-report.md)
ve [güvenlik incelemesinde](../reports/phase-5b-security-review.md) sınıflandırılır.

Kaynaklar: [aiohttp server](https://docs.aiohttp.org/en/stable/web_reference.html),
[Cryptography X.509](https://cryptography.io/en/stable/x509/tutorial/),
[Python SSL](https://docs.python.org/3/library/ssl.html).
