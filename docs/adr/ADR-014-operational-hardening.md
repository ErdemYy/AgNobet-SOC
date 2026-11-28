# ADR-014 — Operasyonel sağlamlaştırma ve doğrulanabilir sınırlar

Tarih: 2026-11-18. Durum: uygulanıyor; Phase 5C kullanıcı kabulü bekler.
ADR-012/013'ün güvenli lab sınırı ve PostgreSQL kabul otoritesi korunur.

Kararlar: sertifika expiry heartbeat'ten bağımsız backend durumudur; runtime
secret dosyası seçimi fail-closed'dur; audit checkpoint tutarlı snapshot özeti
olarak dış doğrulamaya hazırlanır; hash zinciri/WORM varmış gibi sunulmaz.
Sentetik logical backup AES-GCM ile bellekte şifrelenir, yeni DB'ye restore
edilir; WAL/PITR ile eşdeğer değildir. Relay bounded exponential retry ve tek
mantıksal kayıt semantiğini korur. Retention yalnız dry-run'dır. Üretim örneği
ayrı ve port yayımlamayan profildir; public TLS/PKI/monitoring yerine geçmez.

Sonuç: additive API/operasyon kodu, yeni migration gerektirmez. Geliştirme DB ve
eski kanıtlar değiştirilmez. Dış immutable audit, PKI/secret işletimi, image
vulnerability kapısı, off-host backup, RPO/RTO ve host dayanıklılığı ayrıca
karar gerektirir. Laboratuvar kabulü production GO izni değildir.

## 19 Kasım 2026 — Phase 5C-R image kararı

API aynı Python 3.12/uv.lock ile Alpine runtime ve vendor-fixed krb5 kullanır.
PostgreSQL major 17 korunur; 17.12 non-root runtime'da yalnız root başlangıcının
kullandığı Go/gosu helper'ı kaldırılır. UID-70 veri dizini önceden provision edilir.
Mevcut development image/volume bu kararla otomatik değiştirilmez.
Zeek 9.0.1 ve Suricata 8.0.8 parser sürümleri korunur: pinned upstream kaynaklardan
`agnobet-zeek:9.0.1-runtime` ve `agnobet-suricata:8.0.8-runtime` yerel image'leri
üretilir. Zeek minimal runtime/araç ayrımı; Suricata signed vendor paket güncellemesi
uygular. Bu etiketler ilk kullanımdan önce açıkça build edilmelidir; scanner
kanıtları immutable digest'lerle tutulur. Engine sürümü/şema beklentileri gevşetilmez.
Gerçek PCAP testi 7 PASS; Zeek **5 CRITICAL/150 HIGH** ham scanner bulgusu
nedeniyle kabul kapısı FAIL kalır. Yeni runtime'ın seçilmesi güvenlik kabulü değildir.
Backup helper alternate PG endpoint'ini sessizce development container'ına
yönlendiremez; explicit test container seçimi label/port/DB adıyla doğrulanır.
