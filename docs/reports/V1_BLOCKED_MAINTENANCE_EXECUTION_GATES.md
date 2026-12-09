# Bekleyen bakım ve bağımsız hedef kapıları

3 Aralık 2026 · Gerçek çalıştırma ayrı yetki gerektirir.

| Alan | Mevcut | Açılınca ilk yetkili adım ve durma kuralı |
| --- | --- | --- |
| Bağımsız Windows hedefi ve operatör | **BLOCKED**, ayrı PC/VM ve onay yok. | Operatör ve yetki, izolasyon, Docker endpoint/data root ve ZIP SHA doğrulanır. Dev volume veya ortak credential varsa dur. |
| Hedef Windows kaynakları | **UNKNOWN**. Geliştirme hostundan çıkarılamaz. | Hedef RAM/disk, port, dependency/image erişimi ve sürümler kaydedilir. Yeterli kanıt yoksa kurulum başlamaz. |
| Canlı PG bakım penceresi | **BLOCKED**. Bu görev bakım yetkisi vermiyor. | Ayrı onay ve yetkili pencere, hedef kimliği ve kararlı preflight önce. Tarihsel 4K-T onayı bugünkü koşu yetkisi olarak kullanılmaz. |
| Güncel backup | **REQUIRED**, eski archive hash’i sağlıklı. | Onaylı tahliye sonrası yeni snapshot/backup. Anahtar veya arşiv zinciri eksikse dur. |
| Ayrı restore ortamı | **UNKNOWN** bugün; tarihsel restore PASS. | Kaynakta yazıya başlamadan boş ayrı hedef, restore, hash ve restart doğrulanır. |
| Rollback yönlendirmesi | **BLOCKED**, bu tur prova yok. | Tetik, eski hedef, son yazılar ve stream ile eşlik. Geri yönlendirme ayrı karar. |
| Canlı canary | **NOT TESTED**, tarihsel dataset boş. | İzole veri canary’sini canlı readiness’tan ayır. Boş dataset sonucu lineage kabulü olarak yükseltilmez. |

[Windows statik checklist](V1_INDEPENDENT_WINDOWS_STATIC_CHECKLIST.md) · [PG rollback readiness](V1_POSTGRES_0012_ROLLBACK_READINESS.md) · [Görev kapsamı ve kanıt](V1_PHASE_4P3_WINDOWS_POSTGRES_READINESS.md)

