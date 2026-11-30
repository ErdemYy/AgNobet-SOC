# AğNöbet v1.0.0-rc.1 — Açık işler

## P0 — Sürüm kapıları

- **Bağımsız temiz Windows kurulumu açık.** Aynı Windows hostunda boş dizin ve yeni volume’lerle prova tamamlandı. Ayrı Windows 11 VM veya ikinci makineye erişim sağlandığında aynı SHA-256 ile kurulum ve ikinci başlangıç doğrulanmalı.
- **Değişmez kaynak checkpoint’i açık.** `rc-review` paketi `c9b30d7` üstünde doğrulanabilir çalışma ağacı overlay’i taşır. Git checkpoint ayrı kullanıcı onayı bekler. [Checkpoint planı](V1_RC1_TEST_MATRIX.md#checkpoint-sırası)
- **Gerçek PostgreSQL bakım kapısı açık.** Canlı 17.6 şeması `0011`. `0012` için yazıları durdurma, doğrulanmış `0011` yedeği, rollback hedefi ve ayrı bakım onayı gerekir. [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

Laboratuvar mTLS sertifikalarına gerekli X.509 kimlik uzantıları eklendi. Orbital etiketlerindeki locale ve font geçişi regresyonu giderildi. Bu düzeltmelerin sonuçları test matrisinde yer alır.

## P1 — Kontrollü yerel kullanım

- **Redis R9C, plansız kesintide grup meta verisini kaybedebiliyor.** Stream payload’ı bu proses duruşlarında korundu. Checkpoint sonrasındaki cursor/PEL değişiklikleri incremental AOF yüklemesinde gerileyebildi. Normal işçi yeniden teslimi sentetik veride tekrar yazmadı. Gerçek güç kaybında `everysec` RPO riski ve kayıp ID’ler için özgün kaynaktan kurtarma açık. [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)
- **Manuel ekran okuyucu ve fiziksel mobil GPU açık.** Axe ve tarayıcı kontrolleri otomasyon kanıtı sağlar. Gerçek yardımcı teknoloji ve telefon ayrı kabul gerektirir.
- **Windows symlink deneyi açık.** Host izin vermediği için gerçek symlink red testi skip oldu. Intel’in iki dış sağlayıcı smoke testi de çevrimdışı aday kapsamında kapalıydı.

## P2 — Ölçüm kapsamı

- GPU süreci RAM’i Windows’tan örneklendi. Donanım GPU VRAM’i ve uzun süreli eğilim için fiziksel cihaz ölçümü açık.
- Temiz kurulum mevcut paket ve imaj önbelleklerinden yararlandı. Soğuk bağımlılık/imaj indirme ayrı Windows kabulünde test edilebilir.
