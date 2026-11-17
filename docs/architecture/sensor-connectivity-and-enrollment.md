# Sensör bağlantısı ve enrollment — Phase 5B

Bu belge bir üretim deployment onayı değildir. Laboratuvar yolu opt-in'dir;
genel uzak alım kapalıdır. Mevcut offline PCAP ve kullanıcı API'si korunur.

## Kimlik ve durum

Registry UUID'si kimliktir; ad, bağlantı veya geçmiş olay saati kimlik kanıtı
değildir. Mevcut registry status anlamları değiştirilmez. Ayrı trust görünümü:
`local_offline`, `unprepared`, `pending`, `approved`, `credential_prepared`,
`enrolled`, `expired`, `revoked`, `disabled`. `enrolled` yalnız doğrulanmış TLS
redemption kanıtıyla türetilir. Eski prepared kayıtları otomatik yükseltilmez.

Stored: enrollment onay/issue/consume/revoke zamanları ve token hash'i;
credential fingerprint, doğrulanma, credential ve gerçek sertifika son kullanım
zamanları; heartbeat credential/sequence/sent/received; alım makbuzları.
Derived: trust ve bağlantı durumu. Inventory `active` tarihsel persist edilmiş
veriyi ifade edebilir; gerçek zamanlı sensör bağlantısı anlamına gelmez.

## Akış

1. ADMIN sensörü mevcut UI/API'de `remote` envanter olarak kaydeder.
2. İşletmen izole laboratuvarda CA/istemci sertifikası üretir. SAN UUID'si
   sensör UUID'sidir; frontend'e yalnız public fingerprint girilir.
3. ADMIN fingerprint hazırlığını ayrıca onaylar.
4. Yerel operator CLI, aktif ADMIN kimliğiyle tek seferlik token'ı özel dosyaya
   teslim eder. Token URL, argv, stdout, API yanıtı veya browser storage'a girmez.
5. Makine gerçek mTLS üzerinden enrollment ID + token gönderir. Peer UUID ve
   fingerprint transport'tan gelir. Token/sertifika/sensör uyuşmazlığı reddedilir.
6. DB kilidi tek kullanımı ve yarış güvenliğini sağlar. Credential + consume +
   audit aynı transaction'dadır. Credential süresi sertifika süresini aşmaz.
7. Rotation yeni sertifika/fingerprint ile aynı hazırlık/onay sürecidir.
   Eski credential yeni redemption tamamlanana dek geçerlidir; yeni bağ
   oluşurken eski bağ aynı transaction'da iptal edilir.
8. ADMIN revoke bütün bekleyen enrollment ve credential bağlarını iptal eder.
   Tarihsel kanıt/makbuz silinmez. Aynı eski fingerprint yeniden kullanılamaz.

## Gerçek TLS sınırı

`sensor_tls.py` policy `sensor-tls/1`: minimum TLS 1.2, CERT_REQUIRED, CA
doğrulaması, clientAuth EKU, CA olmayan yaprak ve tek canonical sensor URI.
TLS session ticket'ları kapalıdır. `peer_identity` doğrudan SSL socket DER
sertifikasını okur. `X-Client-Cert`, `X-Sensor-ID`, proxy header'ları yetki vermez.
TLS'siz/yanlış yapılandırılmış taşıma 403 alır. Browser/user session sensör
kimliği yerine geçmez. Sertifika iptali her HTTP isteğinde DB'de uygulanır.

## Yerel işletmen aracı

`uv run agnobet-sensor-lab --help` hiçbir dinleyici açmaz. Komutlar:
`pki-init`, `pki-client`, `ticket`, `authorize-fixture`, `serve`, `enroll`,
`heartbeat`, `batch`, `relay-once`, `retry-dead-letter`.

Özel yollar yalnız `data/phase5b` altında kabul edilir. Windows'ta SID/SYSTEM
ACL kontrolü, POSIX'te özel dizin modu ve exclusive file creation kullanılır.
CA parolası `getpass` ile okunur. Token dosyası başarılı redemption sonrasında
yalnız içeriği değişmediyse tüketilir. Bunlar disk/host ele geçirilmesine karşı
secret manager veya fiziksel secure-erase yerine geçmez.

`serve` için özel JSON config, `--acknowledge-isolated-lab`, uygun DB adı,
loopback host ve ayrıcalıksız DB rolü zorunludur. `serve` her zaman
`127.0.0.1` bağlar; public bind seçeneği yoktur. Varsayılan port 8443'tür;
başka servisin portu alınmaz. Ana uygulama bu aracı otomatik başlatmaz.

Bu çalışmanın özel config'leri `data/phase5b/laboratory-operator.json` ve
`laboratory-runtime.json` içindedir; sır içerir, commit edilmez. Operator
config'i yalnız hazırlık/yetkilendirme içindir. Runtime config'i `serve/relay`
için kullanılır; superuser/owner ile çalıştırma reddedilir.

## Dış altyapı gereksinimleri

Gerçek uzak cihazda anahtar üretimi/CSR, güvenilir enrollment teslimi, CA
rotasyonu/CRL/OCSP işletimi, ayrı OS servis kimlikleri, TLS edge kontrolleri,
secret manager, NTP izleme ve uzaktan audit arşivi uygulanmış sayılmaz.
Bu önkoşullar incelenmeden public/üretim remote alımı açılmaz.
