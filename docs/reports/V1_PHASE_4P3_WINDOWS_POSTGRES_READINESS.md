# Phase 4P-3 — Windows ve PostgreSQL hazırlığı

**PREPARATION ACCEPTED — LIVE EXECUTION STILL BLOCKED** · 3 Aralık 2026. 4P-1 aday ayrımı ve 4P-2 fixture/servis ayrımı kullanıldı. Yüksek riskli boşluklar canlı kabul sayılmadı.

| Karar alanı | Durum ve dayanak |
| --- | --- |
| Bağımsız Windows 11 | **BLOCKED.** Kılavuz, matris, launcher ve RC2 hash’i mevcut. Bağımsız hedef/operatör ve hedefte yeterli RAM/disk **UNKNOWN**. Son doğrulama aynı hostta salt okunur paket incelemesi. |
| PostgreSQL 4K-T | **BLOCKED.** Canlı son doğrudan referans PostgreSQL 17.6/0011. 4K auth reddi, 4K-T salt okunur doğrulama ile aşılmıştı. Son 4K-T kapısı kararlı RAM. Yeni bakım izni, taze kararlı ölçüm ve ayrı restore kanıtı bekleniyor. |
| Yedek ve rollback | İki eski 335.845 B AES-256-GCM arşiv hash’i önceki manifestlerle eşleşti. Her manifest üç üye kaydediyor. Canlı yazıcı ve hedefin bugünkü durumu doğrulanmadı. Yeni bakımda güncel backup ve ayrı restore gerekir. |
| Statik güvenlik sınırı | Launcher servis başlatabilir. Bakım yürütücüsü yazma oturumu açabilir. Bunlar yalnız kaynak olarak okundu. Kurulum, servis sorgusu, lock, backup, restore, restart ve migration yapılmadı. |

Aday C için Windows bağımsız hedef pass’i, altın SOC ve canlı maintenance canary çıkmadı. Tarihsel RC2’nin kapsamı ve önceki restore sonuçları yeniden ölçülmüş gibi değerlendirilmedi.

[Bağımsız kontrol listesi](V1_INDEPENDENT_WINDOWS_STATIC_CHECKLIST.md) · [Rollback](V1_POSTGRES_0012_ROLLBACK_READINESS.md) · [Yürütme kapıları](V1_BLOCKED_MAINTENANCE_EXECUTION_GATES.md)

