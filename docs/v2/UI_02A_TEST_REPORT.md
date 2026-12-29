# UI-02A · Test Raporu

22 Aralık 2026, Windows 11, yerel makine.

| Kontrol | Sonuç |
|---|---|
| TypeScript, ESLint (sıfır uyarı) | Geçti |
| Vitest | 59 dosya, 822 geçti |
| Standart ve Windows üretim derlemesi | Geçti |
| Playwright E2E, son derleme | 187/187; atlanan yok |
| Ana API pytest | 268 geçti, **1 başarısız, 1 kapanış hatası** (aşağıda) |
| PostgreSQL ve Redis entegrasyonu | API koşusunun içinde; geçti |
| Windows arka ucu | 882 geçti, 19 atlandı |
| Araştırma ve sözleşmeler | 394 geçti |
| Kontrast | 23 renk çifti geçti |
| Yatay taşma, sayfa hatası | 44 görüntüde 0 |
| Ruff | `scripts/lab_session` temiz. Yeni arka uç testi, o klasördeki diğer testlerle aynı biçim uyarılarını veriyor |
| `final-2` mührü | `dec47a54…df4a9`, sorun yok |

## Engellenen test

`test_encrypted_synthetic_database_and_evidence_restore` testin içinden Docker başlatmak istiyor. Deponun gerçek motor koruması bunu engelliyor; kapanış denetimi aynı girişimi ikinci hata olarak yazıyor. INTEG-02'deki sonuçla aynı. Koruma atlatılmadı; şifreli geri yükleme **doğrulanmadı**.

## İzole servisler

Yalnız bu göreve etiketli üç geçici konteyner ve bir ağ: PostgreSQL 17.12 ve iki Redis 8.2. Portlar yalnız 127.0.0.1'de; veri bellekte, kök dosya sistemi salt okunur. Redis yetkileri INTEG-02 ile aynı. İş bitince yalnız bunlar kaldırıldı. `agnobet-postgres-1` ve `agnobet-redis-1` kullanılmadı ve çalışmaya devam ediyor. Genel temizlik yapılmadı.

E2E verisi çevrimdışı laboratuvar gözlemlerinden üretildi: 15 sinyal. Araştırma modeli yalnız geçici veritabanında 100 satırı `research_only` puanladı; model eğitilmedi veya etkinleştirilmedi.

## Yeni testler

- Arka uç (8): gerekçe sayımı, ısınma, kaybın yalnız ilgili dedektöre yazılması, zamanların son paketi geçmemesi ve kabul edilmiş motorla dört koşulda birebir eşitlik.
- Web (19): ortak akış, gizli sekme, yoklamaya düşme, sunucu kaybı ve dönüşü, eski API, bozuk yanıt, durum önceliği, iki sensör türünün ayrılması.

## Çalıştırılmayanlar

- Gerçek yakalama, Attack Lab ve fiziksel ağ.
- `apps/ml` testleri; kod değişmedi.
- E2E standart web derlemesinde koştu. Windows derlemesi paket denetimleriyle ayrıca sınandı.
