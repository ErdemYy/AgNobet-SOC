# AğNöbet v1.0 — Phase 4M-A3.2 gerçek pilot kararı

**V1 PHASE 4M-A3.2-R COMPLETED WITH UNVERIFIED PLATFORM GATES** · 3 Aralık 2026

- `RUNTIME_PILOT_ALLOWED = FALSE` · Gerçek motor pilotu **PENDING**.
- `REAL_QUOTA_ACCEPTED = FALSE` · Hard byte/inode enforcement **UNVERIFIED**.
- Tam 4M **BLOCKED** · 6 GiB kullanılabilir Windows host RAM kapısı.
- 4K-T, 4G ve 5C **BLOCKED**. 4N ve 4O başlatılmadı. Resmî yerel v1.0 ve production **NO-GO**.

## Pilot öncesi kapılar

| Öncelik | Kapı | Kanıt ve karar |
| --- | --- | --- |
| P0 | Açık ayrı yetki | Kullanıcı onayı bu fazda salt okunur gözlemle sınırlı. Ayrı çalışma kapsamı, yerel endpoint, girdi, limite varınca durma ve temizlik koşulları gerekli. |
| P0 | Attestation ve kaynak | Yerel named pipe gerçek, guest bağ ve taze kaynak snapshot eksik. Host başlangıç RAM kapısı da geçilemiyor. Admission **FAIL**. |
| P0 | İzole hard kota | Motor namespace’inde gerçek writable kök listesi, hard byte/inode ve bunların ayrı ayrı enforce edildiği kanıt, ardından mount/cgroup/container release gerekli. |
| P0 | Runtime transport, imaj, sahiplik ve lease | Canlı lifecycle, güvenilir guest taşıması, gerçek image pin’leri, iki motor aşaması için sahiplik ve taze cgroup readback doğrulanmadı. Yönetilen etikette container yok. Gerçek daemon’a pin’li lease/orphan kabulü açık. |
| P1 | Tarihsel envanter ve kurtarma | AFET360 start olayı güçlü açıklama. Ham eski satırlar olmadığı için tam attribution açık. Pilot için yeni imzalı kimlik tabanı, kontrol edilebilir release ve crash karantina iş akışı gerekli. |
| P2 | Süreğen işletim | Host/VM/engine bellek ve CPU, disk bütçesi, audit zamanları ve ham çıktı saklama davranışı ayrı kabul ister. |

Önerilen önceki tek-motor bütçesi başlangıç host kullanılabilir **≥4 GiB**, çalışma sırasında **≥3 GiB**, commit payı **≥1 GiB**, CPU **≤%75** ve **≥4** mantıksal CPU, VM toplam **≥3 GiB**, VM rezervasyon sonrası kullanılabilir **≥2 GiB** ve her kapsamda disk **≥2 GiB**. Önerilen motor sınırı **512 MiB, 1 vCPU, 64 PID, 120 s**, swap kapalı. Bu değerler çalışma zamanına uygulanmadı. Mevcut host kullanılabilir RAM 1,94–2,34 GiB aralığında gözlendi, VM kullanılabilir değeri ve scratch disk kanıtı eksik. Tam laboratuvarın 6 GiB kuralı ayrı.

En küçük takip adımı, yeterli kaynak anında mevcut WSL/Docker çevresine güvenilir biçimde bağlanabilen ve yalnız metadata döndüren collector için ayrı yetki kapsamını belirlemektir. İlk teslim daemon/guest boot ve namespace pin’leri, taze imzalı ölçüm ve mevcut izole Linux çıktı alanı için salt okunur kota kabiliyeti olmalıdır. Gerçek byte/inode enforcement ve motor pilotu için ayrı kabul ve yetki gerekir.

[Denetim](V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md) · [Matris](V1_REAL_PLATFORM_OBSERVATION_MATRIX.md) · [Kota değerlendirmesi](V1_QUOTA_CAPABILITY_AND_GAPS.md) · [Envanter](V1_DOCKER_INVENTORY_RECONCILIATION.md)

