# AğNöbet v1.0 — Faz 4F yerel Git checkpoint

30 Kasım 2026

**V1 PHASE 4F LOCAL GIT CHECKPOINT ACCEPTED — NO PUSH**

## Onay ve başlangıç

Kullanıcı, Faz 4E’de kabul edilen 115 yol için doğrulama, kontrollü staging ve yerel commit oluşturmayı açıkça onayladı. Kaynak otoritesi Faz 4E’nin donmuş listesi ve dokuz gruplu planıydı. Repo kökü `C:/Users/Erdem/Documents/AgNobet`, branch `main`, başlangıç HEAD `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7`. Index boştu. Merge, rebase, cherry-pick veya başka bir Git işlemi aktif değildi. Etkin commit hook’u bulunmadı. [Onay planı](V1_FINAL_CHECKPOINT_APPROVAL_PLAN.md)

Başlangıçta 90 izlenen değişiklik ve 28 izlenmeyen dosya vardı. İzlenmeyenlerin 25’i checkpoint listesinde, üçü Faz 4E onay belgeleri kapsamındaydı. 115 yolun her biri Git durumu, grup, dosya tipi, boyut, gerçek yol ve SHA-256 ile doğrulandı. Tüm hash’ler Faz 4D ve Faz 4E ile eşleşti. Yönlendirilmiş veya repo sınırı dışında yol bulunmadı. Onay kapsamındaki en büyük dosya 626.134 bayttı ve tamamı metindi. `.gitignore` aynı kaldı.

## Staging ve sır denetimi

| Sıra | İnceleme grubu | Eklenen yol | Kümülatif staged yol | Sonuç |
| --- | --- | ---: | ---: | --- |
| 1 | Faz 1C performans, UTC ve başlatıcı | 26 | 26 | PASS |
| 2 | Faz 2A sensör operasyonları | 19 | 45 | PASS |
| 3 | Faz 2B araştırma ML | 16 | 61 | PASS |
| 4 | Faz 3A Orbital ve kanıt geçişleri | 15 | 76 | PASS |
| 5 | Faz 3B ürün UX | 11 | 87 | PASS |
| 6 | Faz 4A kurulum ve kurtarma | 7 | 94 | PASS |
| 7 | Faz 4B RC1 temeli ve sürüm metadata’sı | 13 | 107 | PASS |
| 8 | Faz 4C Redis AOF/R9C | 4 | 111 | PASS |
| 9 | Faz 4D vaka testi ve RC2 raporları | 4 | 115 | PASS |

Her grup kesin yollarıyla stage edildi. `git diff --cached --name-status`, `git diff --cached --check` ve index blob SHA-256 karşılaştırmaları her grupta geçti. Çalışma ağacı ve index blob’ları bağımsız tarandı. Depo tarayıcısı stage öncesi ve sonrası 949 dosyada 11 bilinen yerel değeri kontrol etti. Ek tarama doğrulayıcıları, token biçimlerini, özel anahtarları, bağlantı dizelerini, kişisel veri göstergelerini ve ikili arşiv işaretlerini kapsadı. Test amaçlı bağlantı dizeleri mevcut yapılandırma/redaksiyon testleriyle, çalışma zamanı URL’leri ise geçici kimlik bilgileri kullanan prova sözleşmesiyle karşılaştırıldı. Bulgu sıfır. Bilinmeyen keyfî sırlar ve Git geçmişi taramanın kapsamı dışındadır.

Git’in mevcut satır sonu kuralları 28 dosyanın index blob’unda CRLF’yi LF’ye dönüştürdü. Her dönüşümün yalnız satır sonlarında olduğu doğrulandı. Çalışma ağacındaki 115 dosya kabul edilmiş ham bayt hash’leriyle eşleşti. Commit blob’ları aşamada doğrulanan SHA-256 değerleriyle eşleşti.

## Yerel commit ve son Git durumu

| Alan | Değer |
| --- | --- |
| Commit | `899eb486c876b1bef73df699e1fc4a7079c294c5` |
| Üst commit | `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7` |
| Git ağaç kimliği | `c527fd02aa4521a83efb6c4852005600a00b8d1f` |
| Mesaj | `build(v1): checkpoint validated RC2 source and rehearsal evidence` |
| Kapsam | 90 değişiklik, 25 ekleme, toplam 115 yol |
| Staged diff ve sır taraması | PASS |

Faz 4E planındaki tek bütünleşik commit kullanıldı. Ortak dosyalar son kabul edilmiş içerikleriyle birlikte kaydedildi. Bu yöntem tam regresyonun kapsadığı RC2 kaynak ağacını tek commit’te topladı. Etkin Git kimliği bulunmadığından, üst commit dahil son 12 commit’te eşleşen mevcut yazar ve committer kimliği yalnız commit işleminin sürecine uygulandı. Git config değişmedi.

Son index boş. İzlenen dosyalarda unstaged değişiklik yok. `main` dışındaki Git ref’leri aynı kaldı. Şu belgeler çalışma ağacında izlenmeyen dosya olarak kaldı.

- `docs/reports/V1_PHASE_4E_REPORT.md`
- `docs/reports/V1_FINAL_CHECKPOINT_APPROVAL_PLAN.md`
- `docs/reports/V1_LOCAL_MAINTENANCE_APPROVAL_PLAN.md`
- `docs/reports/V1_PHASE_4F_CHECKPOINT_REPORT.md`

İlk üç belgenin SHA-256 değerleri donmuş Faz 4E kaydıyla eşleşti. Push veya tag oluşturulmadı.

## RC2, model ve canlı servisler

`Agnobet-1.0.0-rc.2-rc-review.zip` SHA-256 değeri `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Eşlik eden checksum dosyası, 951 manifest üyesi, sekiz model artefaktı ve yerel PCAP fixture hash’leri doğrulandı. Önceki QA ve yedek dosyaları korunarak Faz 4D/4E checkpoint kanıtları ve regresyon özeti yeniden hash’lendi. Faz 4E’nin tam regresyonu bu ZIP’e bağlı kalır. Faz 4F doğrulaması Git diff, hash ve ağaç bütünlüğüne odaklandı.

Redis ve PostgreSQL’in container kimlikleri, imajları, mount’ları ve başlangıç zamanları bu fazın başı ve sonunda eşleşti. Faz 4F başlangıcında iki servis Faz 4E kaydındakinden daha yeni bir start zamanı bildiriyordu. Bu görev sırasında servis değişikliği gerçekleşmedi. Canlı bakım kapıları ayrı onay bekliyor.

## Açık yayın kapıları

Git checkpoint kapısı kapandı. Gerçek Redis 8.4.8 ve PostgreSQL `0012` bakım pencereleri ayrı onay bekliyor. Bağımsız Windows kurulumu, fiziksel mobil GPU, manuel ekran okuyucu ve gerçek güç kesintisi kabulü açık. Önerilen adım, aynı RC2 hash’iyle bağımsız Windows kurulumunu yürütmek ve servis bakımını ilgili ayrı onayla, güncel yedek ve ayrı restore kanıtı üzerinden ele almak. Resmî yerel v1.0 **NO-GO**. **Phase 5C BLOCKED. Production NO-GO.** [Yerel bakım planı](V1_LOCAL_MAINTENANCE_APPROVAL_PLAN.md) · [RC2 yayın kapıları](V1_RC2_OPEN_ISSUES.md)
