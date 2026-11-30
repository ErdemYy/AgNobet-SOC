# AğNöbet v1.0 — Faz 2B teslim raporu

**29 Kasım 2026 · yerel teslim hedefi 28 Aralık 2026.** Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç durumu

Faz 1A, 1B, 1C ve 2A ACCEPTED/CLOSED. `main` üzerindeki HEAD `c9b30d7`, Git index boştu. Faz 1C ve 2A kapsamındaki 48 çalışma ağacı dosyasının SHA-256 değeri başlangıçta alındı. Yerel bağımlılıklar PostgreSQL 17.6 / Alembic `0011` ve Redis 8.2.11 / R9C idi. [Ürün denetimi](V1_PRODUCT_AUDIT.md) · [Faz 1C](V1_PHASE_1C_REPORT.md) · [Faz 2A](V1_PHASE_2A_REPORT.md) · [Yol haritası](V1_30_DAY_ROADMAP.md)

## 2. Yapılan geliştirmeler

ML ana sayfasına gerçek model ve açıklama sayıları, model sürümleri ve son anomali analizi zamanı eklendi. Registry ad ve sürüm üzerinden filtrelenebiliyor. Model ayrıntısı kayıtlı eğitim kaynağını, özellik şemasını, artefakt doğrulamasını, değerlendirme tarihini ve engelleri gösteriyor. Çıkarım ekranı kalibre olasılığı, ham marjı, girdi değerlerini ve işaretli SHAP katkılarını ayrı sunuyor. Anomali ekranı puanlanmamış pencereye sınıflandırma vermiyor.

## 3. Değiştirilen dosyalar

| Alan | Dosyalar |
| --- | --- |
| Backend | `apps/api/src/agnobet_api/ml.py` |
| ML web | `apps/web/src/app/ml/page.tsx`, `src/lib/ml.ts`, `src/components/ml/` altında overview, registry, model ayrıntısı, çıkarım, drift ve anomali bileşenleri |
| SOC geçişi | `apps/web/src/components/telemetry/event-detail.tsx` |
| Metinler | `apps/web/src/i18n/dictionaries/ml-tr.ts` ve `ml-en.ts` |
| Test | `apps/ml/tests/test_api.py`, `apps/web/src/components/ml/ml-view.test.tsx`, `apps/web/e2e/ml.spec.ts` |

## 4. ML registry ve model ayrıntıları

İzole registry’de iki model doğrulandı. İkisi de `experimental` ve `research_only` kaldı. Bro artefaktı LightGBM 344 ağaç, CSV artefaktı 444 ağaç içeriyor. İkisinde isotonic kalibrasyon doğrulandı. Registry tarihsel PR-AUC ile ROC-AUC’yi ayrı etiketliyor. Ayrıntı kayıtlı feature schema, veri kümesi manifest hash’i ve model hash’ini gösteriyor. Model açıldığında kayıtlı dosyaların SHA-256 karşılaştırması backend’de yeniden yapılıyor. Kayıtlı holdout metrikleri, split tarihleri, kalibrasyon ve varsa mevcut confusion sayımları gösteriliyor. [Model kartı](../ml/model-card.md) · [Değerlendirme protokolü](../ml/evaluation-protocol.md)

| Model | Doğrulanmış bileşik SHA-256 | Açık kabul engeli |
| --- | --- | --- |
| `flow-bro-2026.11.1` | `6e8d744a3a96f219b75d241c39753d0d19ee040443ed35f75d2a5b85f5e8bc16` | Tarihsel PR-AUC 0,774. Kapı 0,80. Etiketli runtime değerlendirmesi açık. |
| `flow-csv-2026.11.1` | `dffaba425a7b4a295d654068b85a1cae9d2b68bf5c8578b9b485f0a815ee6176` | CSV ile runtime arasındaki feature parity kapısı açık. |

## 5. Inference ve SHAP doğrulaması

İlk kontrollü koşu 40 akışı puanladı. İkinci koşu aynı laboratuvar arşivindeki 350 ek akışı puanladı. PostgreSQL’de **390 çıkarım ve 390 TreeSHAP açıklaması**, sıfır abstention ve sıfır çalıştırma hatası görüldü. Saklanan beş katkı, girdi değeri ve işaret grafiği üzerinden okunabiliyor. Ham marj pozitif ve negatif katkıların ölçeğidir. Kalibre olasılık ayrı dönüşümün çıktısıdır.

14 kayıtlı özellik LightGBM feature adları ve sırasıyla eşleşti. 390 satırın ham marjı tam SHAP vektörüyle yeniden hesaplandı. En büyük mutlak fark yaklaşık **5,26 × 10⁻¹⁴**. Saklanan üst katkılar ile yeniden hesaplanan değerler arasındaki en büyük fark **4,92 × 10⁻⁷** ve altı ondalığa yuvarlama ile tutarlı. Model sürümü bağlantısı model kimliği, artefakt hash’i ve feature schema eşleştiğinde sunuluyor. [Özellik sözleşmesi](../ml/feature-contract.md)

## 6. Anomali analizi

Robust-z `2026.11.2` çalışması 11 host penceresi oluşturdu. 11 pencerenin baseline’ı yetersizdi. 0 pencere puanlandı. Ekran pencereyi, geçmiş pencere sayısını ve kayıtlı sapmaları gösterir. Puan yoksa sınıflandırma verilmez. “Anomali yok” filtresi yalnız puanlanmış pencerelere uygulanır. Son hesaplama zamanı görünürlük kapsamından türetiliyor.

## 7. Drift ve model sağlığı

40 ve 390 satırlık iki örnekte 18’er drift ölçüm kaydı üretildi. Küçük örnek `insufficient_data` döndü. 390 satırda genel PSI durumu `alert` ve ölçüm satırlarında `alert` ile `stable` birlikte görüldü. Bu sonuç sentetik akış dağılımının eğitim referansından ayrışmasını gösteriyor. Artefakt doğrulaması, feature parity, eksik veri ve PSI ayrı sunuluyor. Drift eşiği değiştirilmedi.

## 8. SOC araştırma entegrasyonu

Telemetry kaynağındaki gerçek Zeek flow gözlemi, aynı UUID’ye kayıtlı ve oturum kapsamındaki çıkarımları gösterir. Çıkarım ayrıntısı görünür kaynak gözleme ve hash’i eşleşen model sürümüne döner. Model bağlantısı, yalnız kullanıcının görebildiği bir çıkarım varsa model filtresiyle listeyi açar. İzole laboratuvar çalışmasında 16 tespit ve 3 vaka sayısı ile vaka tablosunun içerik özeti ML öncesi ve sonrasında eşleşti. Risk, önem, sensör ve ağ kontrol yollarına model çıktısı bağlanmadı.

## 9. Veri kökeni ve araştırma sınırları

Çalıştırılan gözlemler PCAP fixture’ından gelen `lab_simulation` kayıtlarıydı. Çıkarım kaydında `research_only`, gözlem ve run kimlikleri, zaman, özellik şeması, model kimliği ve artefakt hash’i korundu. Kaynak gözlem bağlantısı iki görünürlük denetiminden geçiyor. Araştırma sonucu kullanıcıya SOC kanıtından ayrı gösteriliyor. Eşik ve kalibrasyonun geçerliliği üretime aktarılmadı.

## 10. Model performansı ve açık bilimsel riskler

Tarihsel UNSW-NB15 holdout değerleri Bro için PR-AUC 0,774 ve ROC-AUC 0,998, CSV için PR-AUC 0,933 ve ROC-AUC 0,998. Bu faz model performansını etiketli yeni bir kohortta yeniden ölçmedi. Laboratuvar koşusu çalışma zamanı, veri bağı ve açıklama doğrulaması sağladı. Bro’nun PR-AUC eşiği, CSV parity ve etiketli runtime değerlendirmesi açık. Mevcut model dosyaları ve eğitim raporları korundu. Birim testlerinin geçici sentetik modelleri mevcut fixture sözleşmesiyle oluşturuldu. [Tarihsel Faz 3B raporu](phase-3b-machine-learning.md)

## 11. Mobil ve masaüstü arayüz doğrulaması

Edge/Chromium’da 375, 768 ve 1440 pikselde ML sekmeleri ile model ayrıntısında yatay taşma görülmedi. Gerçek kayıtlarla 390 ve 1440 pikselde Telemetry → çıkarım → model → filtreli liste zinciri geçti. Saklanan SHAP işaretleri ve değerleri API ile eşleşti. TR/EN, erişim reddi ve geçersiz kimlik ekranları kontrol edildi.

## 12. Backend ve frontend testleri

- **37 Python** testi geçti. Registry, hash, feature parity, model/çıkarsama kapsamı, SHAP, baseline, drift, CSRF, RBAC ve API sözleşmeleri dahil.
- **97 Vitest** testi, TypeScript, Next production build, hedefli ESLint ve Ruff geçti. Loader, boş durum, yeniden deneme, anomali durumu ve mevcut Telemetry bileşenleri kapsamda.
- **15 Playwright** testi geçti. 12 ML senaryosu, iki Faz 1B analist akışı ve bir Faz 2A mobil sensör kayıt/düzenleme smoke testi dahil. Son koşularda başarısız veya atlanmış hedefli test yok.
- Faz 1A PCAP kabul komutu `data/v1-acceptance/be7991c49088.json` ile geçti. 1.330 gözlem, 16 tespit ve 3 vaka.

## 13. Hesaplama ve sorgu performansı

40 ve 390 çıkarımla, bir ısınma ve beş tekrarda medyan ölçüldü. SQL sütunu sürücü üzerinden gidiş dönüş sürelerini, HTTP sütunu aynı süreçteki ASGI uç noktası sürelerini içerir. Tarayıcı, dış ağ ve üretim yükü kapsam dışı.

| İşlem | 40 kayıt HTTP / SQL (ms) | 390 kayıt HTTP / SQL (ms) |
| --- | ---: | ---: |
| Registry liste | 23,169 / 6,131 | 18,501 / 4,855 |
| Model ayrıntısı ve hash doğrulaması | 35,617 / 8,585 | 29,085 / 6,664 |
| Modelle filtrelenmiş liste | 26,452 / 8,124 | 24,149 / 7,349 |
| Tek çıkarım ve saklanmış SHAP | 23,216 / 5,723 | 19,828 / 5,251 |
| Gözlemden çıkarım bağı | 25,876 / 7,510 | 20,639 / 6,283 |
| Anomali pencereleri | 23,164 / 6,753 | 22,281 / 6,003 |
| Drift metrikleri | 21,454 / 4,884 | 19,244 / 4,289 |

LightGBM ham marj hesaplaması 40/390 satırda 3,610 / 4,542 ms, aynı matris üzerinde TreeSHAP 45,204 / 358,227 ms ölçüldü. CLI’nın kalıcı yazma dahil batch süresi ilk 40 satırda 0,172 sn, sonraki 350 satırda 0,594 sn. Ham kanıt `%LOCALAPPDATA%/AgNobet/v1-phase2b-20261129/research-final.json` altında.

## 14. Veri ve servis koruma kanıtları

Her iki mevcut model dizinindeki sekiz dosya test öncesi ve sonrası SHA-256 ile eşleşti. Kullanılan çıkarım, anomali, drift ve test hesapları ayrı PostgreSQL ve Redis profillerinde çalıştı. Canlı geliştirme şemasına migration, model aktivasyonu veya üretim dağıtımı uygulanmadı. Eğitim dosyaları, mevcut PostgreSQL ve R9C Redis container’ları ve kalıcı volume’ler korundu. API ve web readiness HTTP 200.

## 15. P0/P1 açık maddeler

Hedefli yerel araştırma kabulünde açık P0 bulunmadı. P1 bilimsel işler arasında etiketli runtime değerlendirmesi, veri kayması altında kalibrasyon ve yeterli baseline pencereleri bulunuyor. Model kabul kapıları aynı kaldı. Arşiv boyutu, veri dağılımı ve uzun süreli yük final ortamında ayrıca ölçülmeli.

## 16. Manuel QA

1. Registry’de Bro ve CSV satırlarını açın. Model sürümü, araştırma etiketi, doğrulanan hash ve kabul engellerini karşılaştırın.
2. İzole laboratuvar snapshot’ında bir Zeek flow gözleminden çıkarıma gidin. Model sürümü, gözlem bağı, olasılık ve işaretli ham marj katkılarını API ile karşılaştırın.
3. Anomaliler ve Drift sekmelerinde yetersiz baseline veya örneklem durumlarını açın. Sınıflandırma, örnek sayısı ve hesaplama zamanını kontrol edin.

## 17. Git durumu

HEAD `c9b30d7`. Başlangıçtaki 48 Faz 1C/2A dosyası bayt düzeyinde korundu. Faz 2B çalışma ağacında ve index boş. Commit veya push yapılmadı. Ham kanıtlar ve geçici fixture’lar Git kapsamı dışında.

## 18. Faz 3 hazırlık önerisi

Önce Faz 2B araştırma ekranlarını ve ölçüm kanıtlarını inceleyin. Sonraki faz için yol haritasındaki final regresyon ve veri kökeni koşullarını giriş ölçütü olarak kullanın. Phase 5C BLOCKED. Production NO-GO.

V1 PHASE 2B READY FOR REVIEW
