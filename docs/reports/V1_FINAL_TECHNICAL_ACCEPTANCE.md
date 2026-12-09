# AğNöbet v1.0 teknik kabul

## Test kapsamı

Yeni koşu kimliği `81e79187dd934e8d9dcf44d97a46ab70`. Ürün kaynağı çalışma ağacındaki `main / 899eb486c876b1bef73df699e1fc4a7079c294c5` ve mevcut 4R overlay’i. Tarayıcı testleri, build ID’si `6cXOOrnleg3PmNDZGauB4` olan mevcut Windows Next.js QA derlemesine bağlıdır.

| Denetim ve fixture | Beklenen → gözlenen | Sonuç | Kaynak ve kanıt |
| --- | --- | --- | --- |
| Adaptif karar birim testleri | 20 test. Bağımsız RAM/commit/disk eşikleri, baskı ve runtime değişiminde ret. | PASS | Birim süreç tepe RAM’i yakalanmadı. [Test](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/adaptive-tests.log) |
| PostgreSQL 17.6, sentetik `0012` | Custom-format dump, boş ikinci instance, eş şema ve içerik → 40 tablo, 41 valid FK, GIN valid/ready, 1 gözlem, 1 sinyal, 1 hata, 1 audit. | PASS | [Restore sonucu](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/postgres-result.json) · [Kaynak katalog](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/catalog-source.json) · [Hedef katalog](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/catalog-restore.json) |
| Redis 8.4.8 ve restore edilmiş PostgreSQL | Aynı teslim etkisiz, çelişkili teslim denetimli → gözlem/kanıt korundu, tek yeni hata/audit, tek DLQ, sıfır pending. | PASS | [Teslim kimlikleri](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/replay-result.json) |
| Gerçek PostgreSQL ve Redis ile API güvenlik regresyonu | 11 seçili ASGI testi. Oturumsuz erişim reddi, analist/admin ayrımı, sensör görünürlüğü, güvenli cookie, logout ve CSRF. | PASS | Aynı QA aşaması. [RBAC kayıtları](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/rbac-live.log) |
| 4T Redis ACL/Lua/AOF, 22 grup ve PostgreSQL upgrade/rollback | Önceden geçen 19 gerçek servis kontrolü. | PASS · Tarihsel | [Phase 4T kanıtı](V1_PHASE_4T_REAL_REDIS_POSTGRES_ACCEPTANCE.md) |
| Saklanan normalize fixture ve correlator, 112 hedefli test | Normalizasyon, ardışık CLI güvenli kilidi ve korelasyon regresyonu. | PASS | Yerel Python, per-test RAM yakalanmadı. [Test](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/offline-fixtures.log) |
| Çevrimdışı API, auth/telemetry | 26 seçili test geçti. | PASS | Yerel Python, per-test RAM yakalanmadı. [Test](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/api-offline.log) |
| TR/EN, bileşen erişilebilirliği, oturum, incident/evidence ve Yörünge | 6 dosyada 91 test geçti. | PASS | Vitest/jsdom, per-test RAM yakalanmadı. [Test](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/web-targeted.log) |
| Chrome, açık landing, Windows | 5 test geçti. Mobil diyalog, klavye sekmeleri, FAQ, azaltılmış hareket, TR/EN. | PASS | Arka uç kapalıydı. Chrome per-test RAM yakalanmadı. [Playwright kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/browser.json) |
| Windows launcher ve kısayol | İki PowerShell betiği sözdizimi hatası vermedi. | PASS · Statik | Kurulu uygulama başlatma testi ayrı. [Betik hash’leri](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/launcher-static.json) |
| Gerçek motor, Golden ve PCAP’tan Dashboard/Yörünge’ye E2E | Taze motor çıktısı ve exact lineage yok. | BLOCKED | Motor hard kota ve guest attester. |
| Bağımsız Windows, aday installer, manuel AT ve gerçek güç kaybı | Yetkili ikinci ortam ve aday gerekiyor. | BLOCKED | Tarayıcı emülasyonu yalnız hedefli arayüz kabulü sağlar. |

Restore’da görülen 43 CHECK gösterim farkı, daha önce incelenen tablo/kısıt/ifade çiftleriyle birebir eşleşti. Katalog ve 40 tablonun satır kümeleri karşılaştırıldı. Şema dump’ı, pg_dump’ın ürettiği oturum anahtarı, doğrulanmış CHECK gösterimleri ve nesne çıktı sırası standartlaştırılarak ayrıca karşılaştırıldı. İlk denemelerde QA taşıyıcısı zaman aşımı ve eşzamanlı Chrome koşusuyla aynı zaman penceresinde paging reddi kayda girdi. Sonraki başarılı QA koşusu ayrı yürütüldü. [PG/Redis ve RBAC birleşik sonuç](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/result.json)

126.522 baytlık sentetik custom dump bellekten geri yüklendi. SHA-256 `46f64f38b53d0346840805bcf5691b94e62671f3d1b1a08deadc4f97085df614`. Ortak kanonik şema SHA-256 `367eb3e852fade7562e8389f2df5ad514d4d9febc603b752d17be13b681b6ea7`. [Dump ve şema kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/result.json)

Golden SHA-256 korundu. 19.259 paket, 711 Suricata, 619 Zeek, 1.330 toplam gözlem, 16 tespit ve 3 vaka tarihsel referanstır. Bu koşuda motor, Golden analizi, gerçek trafik ve 4N çalıştırılmadı. Canlı 0012, PostgreSQL fiziksel volume/PITR, host güç kaybı ve ürünün yönetimli DLQ replay yolu açık. [Kota ve kaynak](V1_ADAPTIVE_RESOURCE_ACCEPTANCE.md)
