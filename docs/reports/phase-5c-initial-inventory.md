# Phase 5C — Başlangıç envanteri

18 Kasım 2026. Branch `main`; HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`.
`git status --short` boş: kullanıcı değişikliği yok. Push/deploy yetkisi yok.

## Korunan sınırlar

Suricata/Zeek offline motorları, normalizer → Redis → persister, detection,
correlation, incident, intelligence, araştırma ML ve Orbital korunur. Genel
remote ingestion ve destructive cleanup `Literal[False]`; canlı capture,
üretim inference ve aktif müdahale açılmaz. Mevcut kanıtlar yeniden üretilmez.

İncelenen temel: ADR-012/013, Phase 5A/5B güvenlik raporları, Phase 5B teknik ve
performans raporu, sensor-trust, retention-and-deployment, mevcut auth/session,
sensor_connection, sensor_tls, sensor_inbox, sensor_delivery, governance,
migration 0001–0011, Compose, CI ve test fixture'ları.

Graphify `graphify-out/graph.json`: 5.367 node, 17.790 link. Import/çağrı grafiği
yardımcıdır; SQL lock/trigger, TLS peer, Redis ACL ve runtime sınırlarını tek
başına ispatlamaz. Üretilmiş graph değiştirilmez. Backend FastAPI/SQLAlchemy,
frontend Next.js/TS; PostgreSQL kabul otoritesi, Redis yeniden teslim aracıdır.
Graph metadata'sı `built_at_commit=47cc5403a7b904ddf03c993cdf9cee215dd08179`
bildirir; Phase 5B simgeleri bulunsa da sürüm metadatası güncel HEAD kanıtı
değildir. Bu nedenle yürürlükteki kod ve testler ayrıca okundu.

## Gerçek kontroller ve eksikler

Doğrudan TLS socket CA doğrulaması + EKU + UUID SAN + fingerprint; request
başına credential/revocation; row-lock enrollment/rotation; 100 olay/128 KiB;
atomik kota ve receipt/event-key; PostgreSQL transaction + audit; Redis relay
ve bounded retry/DLQ vardır. Session/RBAC/CSRF/CSP, ayrı SQL rolleri ve Redis
ACL hazırlığı vardır. Bunlar production deployment onayı değildir.

Audit **satır içi hash zinciri değildir**: append-only DB trigger'ı ve yetki
ayrımı vardır. Phase 5C checkpoint, snapshot özeti olarak tasarlanacaktır;
harici immutable saklama yoktur. Önceki yedekler yerel ACL korumalıdır;
şifreli/off-host backup ve WAL/PITR doğrulanmamıştır. Varsayılan Compose yalnız
development bağımlılıklarını açar; üretim application image'i yoktur.

## Planlanan küçük değişiklikler

A: bağımsız/configurable sertifika expiry durumu ve eksik TLS testleri.
B: runtime file-secret kaynağı, sabit/redakte hatalar, envanter ve tarama.
C: yetkili, tutarlı audit checkpoint/export; dış anchor sınırını açık tutma.
D: authenticated encryption içeren sentetik logical backup/restore tatbikatı.
E: mevcut relay sınırlarını koruyarak backoff ve recovery görünürlüğü.
F: receipt bağımlılığının raporda görünmesi ve veri türü politikaları.
G/H: kanıta dayalı sağlık/sertifika alanları, TR/EN ve mobil bölümleme.
I: developer Compose'dan ayrı güvenli örnek ve CI tarama kapıları.
J: yeni izole kaynaklarda sınırlı ölçüm; ölçülmeyenler NOT TESTED.

## Riskli bağımlılıklar ve geri dönüş

İlk tercih migration gerektirmeyen additive API alanlarıdır. Development DB
migrate/restore/downgrade edilmez. Ortak PostgreSQL servisi durdurulmaz; yeni
sentetik `agnobet_phase5c_*_test` DB ve ayrı Redis container kullanılır.
İzole test DB'leri, dump/anahtarlar ve artifact'ler açık sahiplik manifest'iyle
işaretlenir; eski Phase 5B kaynaklarına yazılmaz. Yeni kaynaklar doğrulama için
korunur, otomatik cleanup yoktur. Gerçek PCAP ve tablo hash'leri salt okunur
önce/sonra karşılaştırılır. Geri dönüş kod seviyesindedir; bu fazın ayrı diff'i
incelenerek geri alınabilir, veri geri alma işlemi otomatik çalıştırılmaz.

18 bulgu için güncel kod, etki ve giderilme koşulları
[güvenlik raporunda](phase-5c-security-review.md) ayrı ayrı tutulur. Eski PASS
sonuçları yeni test başarısı olarak sayılmaz.
