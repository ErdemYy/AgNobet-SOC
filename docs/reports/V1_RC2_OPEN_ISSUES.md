# AğNöbet v1.0.0-rc.2 — Açık yayın kapıları

Yerel v1.0 hedefi **28 Aralık 2026**. Kapılar birbirinden bağımsız değerlendirilir. **Phase 5C BLOCKED. Production NO-GO.**

| Kapı | Durum | Kapanış kanıtı ve yetki |
| --- | --- | --- |
| A · Git checkpoint | **ONAY BEKLİYOR** | Kullanıcı ayrı onay verir. HEAD, index, dosya hash’leri, yol izin listesi ve sır taraması onaylanan kapsamla eşleşir. [Komutlar ve gruplar](V1_RC2_TEST_MATRIX.md#git-checkpoint) |
| B · Gerçek yerel Redis 8.4.8 geçişi | **AYRI ONAY BEKLİYOR** | Geçiş öncesi değişmez yedek, ayrı restore, R9C rol/health kontrolleri ve stream/PEL mutabakatı gerekir. Yeni yazı varsa PostgreSQL ve üretici kaynaklarıyla uzlaştırma zorunludur. [Redis kurtarma](../runbooks/V1_LOCAL_RECOVERY.md#redis-848-aday-doğrulaması) |
| C · Gerçek yerel PostgreSQL 0012 migration | **AYRI ONAY BEKLİYOR** | Geçişi ayrı bakım penceresinde onaylamak, `0011` yedeğini ve ayrı restore hedefini doğrulamak, ardından FK, GIN, tablo ve API kanıtını almak gerekir. [PostgreSQL kurtarma](../runbooks/V1_LOCAL_RECOVERY.md#postgresql-0012) |
| D · Bağımsız Windows kurulumu | **KANITLANMADI** | Aynı ZIP ve SHA-256 ile ayrı Windows 11 makinesi veya VM’de temiz kurulum, image/dependency hazırlığı, R9C ve ikinci başlangıç gerekir. |
| E · Fiziksel mobil GPU | **KANITLANMADI** | Fiziksel cihazda Orbital 3B, statik fallback ve kaynak kullanımı ölçümleri gerekir. |
| F · Manuel ekran okuyucu | **KANITLANMADI** | Gerçek yardımcı teknolojiyle navigasyon, diyaloglar ve analistin kanıt akışı sınanmalı. |
| G · Gerçek güç kesintisi | **KANITLANMADI** | Güç kaybı sonrası yazı kaybı sınırı ve veri uzlaştırması ayrı deney gerektirir. `appendfsync everysec` altında son yazılar kaybolabilir. |

## Veri kurtarma sınırları

- İzole 8.2.11 geri dönüş hedefi geçiş öncesi RDB snapshot’ıyla doğrulandı. 8.4.8’in oluşturduğu multipart AOF ile sürüm düşürme desteklenmiş sayılmaz. Eski hedef yeni yazıları içermez. Herhangi bir payload eksikse otomatik replay durur.
- Faz 4C’nin geçici AOF dosyaları saklanmadı. RC2 aynı sentetik referansı 8.2.11 ile yeniden üretti ve oluşan arşivin donmuş baytlarını yükseltme hedefinde açtı. Fazlar arası arşiv bayt eşitliği kanıtı mevcut değil.
- Sır taraması bilinen yerel değerleri, bunların SHA-256 doğrulayıcılarını ve seçili anahtar/token biçimlerini kapsadı. Bilinmeyen keyfî parolalar ve Git geçmişi tarama kapsamı dışındadır.

[Faz 4D raporu](V1_PHASE_4D_REPORT.md) · [RC2 test matrisi](V1_RC2_TEST_MATRIX.md)
