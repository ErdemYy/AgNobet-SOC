# AğNöbet v1.0 — Faz 2A teslim raporu

**29 Kasım 2026 · yerel teslim hedefi 28 Aralık 2026.** Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç durumu

Faz 1A, 1B ve 1C ACCEPTED/CLOSED. Başlangıçta `main` üzerindeki HEAD `c9b30d7` idi. Faz 1C çalışma ağacında 23 değiştirilmiş ve 3 izlenmeyen dosya vardı. Git index boştu. Geliştirme ortamı PostgreSQL 17.6 / Alembic `0011`, Redis 8.2.11 / R9C ve loopback web adresini kullanıyordu. [Ürün denetimi](V1_PRODUCT_AUDIT.md) · [Faz 1C](V1_PHASE_1C_REPORT.md) · [Yol haritası](V1_30_DAY_ROADMAP.md)

## 2. Yapılan geliştirmeler

- Envanter listesi trafik kanıtını, heartbeat’i, güven durumunu ve sertifika durumunu ayrı alanlarda gösteriyor. Ad, açıklama ve ana makine araması, kaynak, trafik durumu ve heartbeat filtreleri ile 25 satırlık ekran sayfaları eklendi. Filtreler backend’in yetkilendirdiği satırlara uygulanıyor.
- Detay, etkinlik penceresini kendi API yanıtından alıyor. Başarısız ilk yüklemede yeniden deneme ve düzenleme çakışmasında güncel kaydı yükleme var. Sertifika ve işlem kayıtları mevcut operasyon panelinden okunuyor.
- Kayıt ve düzenleme başarılı olduğunda değişiklik ile audit kaydı aynı PostgreSQL işlemi içinde commit ediliyor. Liste ve detay düzenlemeleri okunan `updated_at` ile koşullu kaydediliyor.

## 3. Değiştirilen dosyalar

| Alan | Dosyalar |
| --- | --- |
| Backend | `apps/api/src/agnobet_api/` altında `sensors.py`, `sensor_connection.py`, `sensor_trust.py`, `sensor_operations.py`, `audit.py`, `main.py` |
| Web | `apps/web/src/components/sensors/` altında liste, detay, form, operasyon ve durum bileşenleri. `src/lib/sensors.ts` ve `sensor-operations.ts`. TR/EN `app-*.ts` sözlükleri. Delil geçişi için Orbital sayfa parametresi ve mevcut filtre başlangıç değeri |
| Test | `apps/api/tests/test_rbac.py`, `test_sensor_inventory_health.py`. `apps/web/src/components/sensors/sensors-view.test.tsx`, `apps/web/e2e/sensor-operations.spec.ts` |

## 4. Sensör kayıt ve yönetim akışı

ADMIN kayıt oluşturabilir, ad ve açıklama dahil değiştirilebilir alanları güncelleyebilir, sensörü devre dışı bırakabilir ve analist görünürlüğünü yönetebilir. Motor ve kaynak türü kayıt sırasında seçilir. Çevrimdışı PCAP mevcut motor başına tekil kimliği kullanır. Uzak kayıt, laboratuvarda mTLS, heartbeat ve yetkili fixture kabulü profilini gösterir. Yeteneğin kapsamı kaynağa bağlıdır ve formda görüntülenir. Mevcut sözleşmede bağımsız yetenek anahtarları bulunmadığından ayrı yetki anahtarları eklenmedi.

Aynı sürümden başlayan iki eşzamanlı yazmadan biri HTTP 200, diğeri HTTP 409 `sensor_changed` aldı. Son ad/açıklama ve etkinlik durumu PostgreSQL ve API üzerinden kontrol edildi. Geçersiz alanlar HTTP 422 alıyor. Arayüz çakışma sonrası güncel kaydı yükleme olanağı sunuyor.

## 5. Trust ve sertifika yaşam döngüsü

Hazırlama, yetkili onay, laboratuvar kaydı ve iptal birbirinden ayrı. Sertifika durumu, doğrulama ve bitiş zamanı, credential süresi, ADMIN için kimlik ID’si ve SHA-256 parmak izi mevcut API verisinden gösteriliyor. Sertifika başlangıç zamanı kaydedilmiş bir registry alanı olmadığından doğrulama anı ayrı etiketleniyor. Tarayıcıya özel anahtar veya tek kullanımlık ticket iletilmiyor.

Gerçek loopback TLS testlerinde geçerli kimlik, farklı sensör kimliği, yanlış CA, süre, istemci sertifikası amacı, rotation ve iptal sınandı. Laboratuvar CA’sı yalnız test bağlamında kullanıldı. [Sertifika yaşam döngüsü](../architecture/certificate-lifecycle.md)

## 6. Heartbeat ve sağlık durumu

Trafik durumu son kalıcı gözleme dayanır. Son trafik, gözlemin olay zamanıdır. Son heartbeat, doğrulanmış isteğin sunucuda kabul zamanıdır. Tazelik için mevcut 90 saniye eşiği korunuyor. Sertifika süresi dolmuş, iptal edilmiş veya devre dışı bırakılmış sensörün önceki heartbeat’i geçmiş kanıt olarak görünür. Hiç heartbeat yoksa durum ölçülmemiştir. Çevrimdışı motor arızası aynı motoru kullanan uzak envanter kaydına aktarılmaz. [Heartbeat ve kabul sözleşmesi](../architecture/sensor-ingestion-and-heartbeat.md)

## 7. Veri kökeni ve kanıt bağları

Detayda kayıtlı gözlem varsa Yörünge bağlantısı bu sensörün UUID’sini mevcut gözlem filtresine aktarır. Backend gözlem ve ilişki görünürlük kurallarını uygular. Sıfır gözlemde delil bağlantısı görünmez. Fixture gözlemleri `lab_simulation` kökenindedir. Envanter ve kalp atışı testleri ayrı sentetik DB içinde çalıştı. Retention önizlemesi yalnız adayları gösterdi.

## 8. Yetkilendirme sonuçları

Analist görünürlüğü kapalı kayıtlara liste ve detay üzerinden erişemedi. Detay HTTP 404 döndü. Yönetim yazmaları backend’de HTTP 403 aldı. Onay ve iptal mevcut CSRF ve ADMIN denetimlerini kullandı. Ayrı kurulan gerçek mTLS bağlantısında sensör kimliği başka kayıt için geçerli olmadı. Analist operasyon yanıtında sertifika parmak izi ve yönetim audit’i kapalı. Bilinmeyen hata ayrıntıları arayüze iletilmiyor. [Phase 5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)

## 9. Mobil ve masaüstü QA

Chromium/Edge üzerinde TR/EN ile 375, 768, 1024, 1440, 1600 ve 1920 piksel test edildi. Bunlara 390 pikselde gerçek kayıt/düzenleme/devre dışı bırakma, klavyeyle güven onayı, hatadan sonra yeniden deneme ve boş envanter senaryoları eklendi. 1440 pikselde kayıtlı sensör delilinin filtreli Yörünge’ye geçişi ve gerçek API gözlem kimliği denetlendi. [Test akışı](../../apps/web/e2e/sensor-operations.spec.ts)

## 10. Test sonuçları

- **111 backend testi** geçti. Kayıt, PostgreSQL kalıcılığı, eşzamanlı değişiklik, yetki, CSRF, mTLS, heartbeat, sertifika zamanı, trust ve audit kapsam dahilindeydi. Son iki odak test de geçti. Devre dışı bırakılan sensörün gerçek TLS oturumunda yeni heartbeat isteği 403 aldı. Önceki heartbeat ve audit kaydı saklandı.
- **40 Vitest** ve **20 Playwright** geçti. Playwright sonuçlarının ikisi Faz 1B analist araştırma akışıdır. TypeScript, Next üretim derlemesi, hedefli ESLint ve Ruff geçti.
- İlk backend çalıştırmasında sertifika testinin dosya yolu düzeltildi. Sonraki koşuda eski sürüm uyarısının 409 kodu güvenli hata listesine eklenerek UI mesajı doğrulandı. Yeni Yörünge geçiş testinde URL okunmadan önce istemci gezinmesi beklendi. Son koşularda bu kontroller geçti.

Faz 1A PCAP kabulü `data/v1-acceptance/861ae4151100.json` ile geçti. 1.330 gözlem, 16 tespit, 3 vaka ve replay tekrar kontrolü doğrulandı.

## 11. Performans ölçümleri

İzole PostgreSQL 17.6 ve ayrı Redis profili. Aynı çalışma içinde 26 ve 242 sentetik envanter kaydı kullanıldı. İki çevrimdışı motor kaydı her iki örneğe dahil. ASGI HTTP medyanları bir ısınma ve yedi tekrar içeriyor. Trust işlemleri her ölçekte birer kez yapıldı. Süreler tarayıcı ve dış ağ gecikmesini içermez.

| İşlem | 26 sensör, ms | 242 sensör, ms | SQL ifade sayısı |
| --- | ---: | ---: | ---: |
| ADMIN liste | 23,406 | 32,770 | 8 |
| Analyst liste | 23,401 | 30,626 | 8 |
| ADMIN detay | 18,663 | 17,233 | 6 |
| ADMIN operasyon ve heartbeat özeti | 24,810 | 22,925 | 10 |
| Analyst gizli detay (404) | 13,034 | 12,095 | 2 |
| Trust hazırlama | 28,562 | 21,461 | 7 |
| Trust onayı | 24,463 | 20,924 | 6 |
| Trust iptali | 22,372 | 21,513 | 6 |

Analist yalnız 20 ve 182 görünür kaydı aldı. Liste SQL sayısı sabit kaldı. 242 kayıtla istemcinin en fazla 25 satır çizdiği ve filtre değişince ilk sayfaya döndüğü doğrulandı. Ölçüm ağırlıklı olarak envanter kayıtları üzerinde. Yüksek trafikli arşiv ve üretim kapasitesi final kapsamı. Ham ölçüm ve test logları `%LOCALAPPDATA%/AgNobet/v1-phase2a-20261129/` altında.

## 12. Git durumu

HEAD `c9b30d7`. Faz 1C başlangıçtaki 26 dosyanın SHA-256 değerleriyle korunuyor. Faz 2A geliştirmeleri çalışma ağacında. Index boş, yeni commit ve push yok. İnceleme sonrası Faz 1C ve Faz 2A için ayrı yerel checkpoint oluşturulabilir. Geçici anahtarlar, sentetik hesap dosyaları, performans verisi ve QA logları Git kapsamı dışında. Mevcut PostgreSQL ve R9C Redis container’ları yerlerinde kaldı. API ve web readiness HTTP 200. Mevcut geliştirme veritabanı `0011` üzerinde korundu.

## 13. Açık P0/P1 maddeler

Hedefli yerel kabulde açık P0 bulunmadı. P1 olarak gözlem arşivi büyüdüğünde envanter özetinin gecikmesi ve 28 Aralık final kurulum regresyonu açık. Kaynak profilinden bağımsız yetenek seçimi ve sertifika başlangıç tarihinin kaydı mevcut API sözleşmesinin genişletilmesini gerektirir.

## 14. Kullanıcı manuel QA

1. ADMIN ile sensör listesine girin. İzinli test kaydında motor ve kaynak seçimini değiştirdiğinizde yetenek özetini kontrol edin. Ad ve açıklama ile kaydedip aratın.
2. Aynı test sensörünü iki sekmede açın. Bir sekmede düzenlemeyi kaydedin ve ikinci sekmedeki eski formun güncel kayıt uyarısını verip vermediğini kontrol edin.
3. İzole TLS laboratuvarında geçerli heartbeat, 90 saniye sonrası gecikme ve iptal veya devre dışı bırakma sonrası ret akışını uygulayın. Son heartbeat ve audit geçmişini karşılaştırın.
4. Analist hesabıyla yönetim kontrollerinin yokluğunu, görünür sensörlerin durumunu ve gerçek gözlem varsa Yörünge geçişini kontrol edin.

## 15. Faz 2B hazırlık önerisi

Faz 2A incelemesinde izole sentetik kanıtları doğrulayın. Faz 2B çalışması açılırsa yol haritasındaki araştırma sınırları ve veri kökeni testlerini giriş koşulu olarak kullanın. Phase 5C BLOCKED. Production NO-GO.

V1 PHASE 2A READY FOR REVIEW
