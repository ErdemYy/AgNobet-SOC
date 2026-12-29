# AI-02A Araştırma Raporu

22 Aralık 2026. Çevrimdışı, eldeki kayıtlarla. Model eğitilmedi, veri indirilmedi, ürün kodu değişmedi. Başlangıç commit'i `da70717`; kurallar v2 değerleri görülmeden `0a2bf90` ile sabitlendi.

## Sonuç

1. **Yatay tarama için basit bir kural, eğitilmiş ağaç modelleriyle aynı düzeyde aday buldu.** 49.774 tarama penceresinde kural 42.941, LightGBM 41.905, Random Forest 41.249. İki normal IoT cihazında kural 0, Random Forest 39, LightGBM 152 aday üretti.
2. **V1'de alarm kaybına yol açabilecek bir tasarım sorunu bulundu.** Periyodiklik tablosu dolunca bütün dedektörlerin pencereleri "kalitesiz" sayılıyor. Muhstik kaydındaki 34 port tarama sinyalinin 32'si bu yüzden alarma dönüşmezdi.
3. **Özellik çıkarımı 1,4–13 kat hızlandı, eski 37 özelliğin sonucu değişmedi.** 100.000 paket/sn hedefi az akışlı sellerde aşıldı, taramada ve çok sayıda yeni akışta aşılamadı.
4. **Hue özeti açıklandı.** Fark, dosya başlığındaki tek bir alandan geliyor; paketler yayıncınınkiyle aynı.

Bunlar geliştirme bulgusudur, doğrulama değildir. Kural, incelenmiş kayıtlar bilinerek tasarlandı. Tarama kanıtının çoğu tek bir enfekte cihazdan geliyor.

## Önceki sürümle karşılaştırma

| | AI-01B | AI-02A |
|---|---|---|
| Özellik şeması | v1, 37 özellik | v1 aynen; v2 adayı 42 özellik |
| Çıkarım hızı, aynı koşullarda | 20.000–29.000 paket/sn | 28.000–363.000 paket/sn |
| Uzun kayıtta eklenen bellek | 22 MiB | 38 MiB |
| Yatay tarama referansı | Yok | Yayılım kuralı |
| Hue bütünlüğü | Açıklanamamış fark | Açıklandı |
| Yanlış "karışık" Mirai penceresi | 4 | Etiket kuralı v2 ile 0 |
| V1 kapasite sorunu | Gözlendi | Nedeni ve etkisi ölçüldü |
| Metrik kapısı | NOT_MET | NOT_MET |

## Model ailelerinin ek değeri

| | Random Forest | LightGBM | İstatistiksel | Isolation Forest |
|---|---|---|---|---|
| V1'e ek kapsam (tarama) | Var | Var | Yok | Yok |
| Yayılım kuralına ek kapsam (tarama) | 1.335 pencere | 1.299 pencere | 3 pencere | 3 pencere |
| Diğer ek kapsam | Mirai komuta trafiğinde 732 pencere | Mirai'de 409 pencere | Torii'de 7.671 pencere | Yok |
| Normal IoT adayı (4.658 pencere) | 39 | 152 | 4 | 0 |
| Kaymaya duyarlılık | Yüksek | Yüksek | Kendi geçmişine göre; kısmen | Belirlenemedi |
| Açıklanabilirlik | Orta | Orta | Yüksek | Düşük |
| Genelleme | Gösterilemedi | Gösterilemedi | Gösterilemedi | Gösterilemedi |

Torii'deki 7.671 pencere tek bir uzun olaydır (2 bölüm). İstatistiksel modelin bunu komuta trafiği olarak mı, yoksa sürekli bir sapma olarak mı işaretlediği **belirlenemedi**. Gerçek yanlış alarm oranı hiçbir aile için **belirlenemedi**: bağımsız etiket yok.

## Öneri

Yatay tarama için önce kural, sonra model. Bir modelin eğitilmesi, ancak kuralı ayrılmış veride geçebilecekse anlamlı. V1'deki kapasite sorunu bundan daha acil.

## Testler

| Kontrol | Sonuç |
|---|---|
| Araştırma testleri | 389 geçti |
| Windows arka ucu | 842 geçti, 19 atlandı |
| Ruff, Mypy (`research/ai`), `git diff --check` | Temiz |
| `final-2` mührü, AI-01B dondurma kaydı, eski kanıt özetleri, LATENCY-RC1 | Değişmedi |

**Çalıştırılmayanlar:** TypeScript, ESLint, Vitest ve web derlemesi (web dosyası değişmedi); veritabanı ve Redis isteyen `apps/ml` testleri; canlı yakalama ile eşlik ve yük; V1 bulgularının canlı ortamda tekrarı. Atlanan 19 test gerçek IDS motoru veya yerelde olmayan veri istiyor.

## Belgeler

[Özellikler](AI_02A_FEATURE_SCHEMA_V2.md) · [Performans](AI_02A_PERFORMANCE_REPORT.md) · [Karşılaştırma](AI_02A_DETECTION_COMPARISON.md) · [Veri](AI_02A_DATA_INTEGRITY_REPORT.md) · [V1 incelemesi](V1_DETECTION_RELIABILITY_REVIEW.md) · [AI-02B taslağı](AI_02B_TRAINING_PLAN.md) · [Gölge çalışma](AI_SHADOW_READINESS.md)

Kanıt: `docs/evidence/ai-02a/`. Kod: `research/ai/{fast,features2,extract2,compare2,v1review,bench2}.py`.

Tekrar üretmek için, sırayla: `python -m research.ai.extract2 build`, her kayıt için `python -m research.ai.v1review <kayıt>` ve `v1review growth`, sonra `python -m research.ai.compare2`, `python -m research.ai.bench2 speed` ve `long`.
