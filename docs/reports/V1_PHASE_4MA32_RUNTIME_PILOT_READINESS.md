# AğNöbet v1.0 — Phase 4M-A3.2 gerçek runtime pilotu hazırlığı

**REAL RUNTIME PILOT PENDING** · 3 Aralık 2026

A3.1 sağlayıcısı ve sentetik kabulü hazır. A3.2 başlamadı. Gerçek taşıma izin listesi salt okunur, ürün `--engine-mode sequential` yolu çıkış **3** ve `sequential_runner_unavailable` döndürür. [A3.1 raporu](V1_PHASE_4MA31_PLATFORM_PROVIDER.md)

## Pilot açma koşulları

| Öncelik | Kapı | Gerekli gerçek kanıt |
| --- | --- | --- |
| P0 | Kullanıcı ve faz | Ayrı açık A3.2 yetkisi, sentetik ve offline PCAP kapsamı, sabit imajlar ve servis yalıtımı. Admission sonucu, tek başına runtime izin vermez. |
| P0 | Kaynak | Windows host ve Docker VM taze ve bağımsız. Önerilen tek-motor admission başlangıcında host **4 GiB**, çalışma sırasında **3 GiB**, en az **1 GiB** commit payı, CPU yükü **≤%75** ve **≥4** mantıksal CPU. VM görünür limit **≥3 GiB**, rezervasyon sonrası kullanılabilir RAM **≥2 GiB**. Her iki kanıt diskinde **≥2 GiB**. Eşikler sentetik öneridir. |
| P0 | Daemon/taşıma | Sabit yerel daemon ve Docker binary imzası veya SHA pini, temiz config, güvenilir WSL/VM namespace köprüsü, aynı endpoint kimliği, subcommand bazlı yetki, gerçek POSIX CLI süreç ağacı timeout/iptal deneyi. |
| P0 | Sandbox ve kaynak | Gerçek project/quota veya eşdeğer güvenilir byte ve inode enforcement. Kernel cgroup v2 değerleri, Docker inspect uyumu, PID bağlanması, scratch/SHM/mount release ve swap reddi. |
| P0 | Rezervasyon ve recovery | İki ayrı Python prosesinde aynı daemon lock’u. Parent crash sonrası stale lease, create yanıtı kaybı, sahiplik belirsizliği ve kalıcı audit ile manuel karar. |
| P1 | Motor ve çıktı | Yerel digest + image config ID, gerçek sürüm, iki motorun offline çıktı ve saat biçimi, allowlist, süre sınırı ve tam handoff kanıtı. Çok hızlı bitiş, boş çıktı, geçici kaynak düşüşü ve beklenmedik exit ayrı vaka. |
| P1 | Sonraki izole servis kabulü | Ayrı açık DB/Redis ve end-to-end korelasyon, idempotency ve rollback yetkisi. Bu pilot yalnız doğrulanmış yerel motor çıktı zincirini hedefler. |
| P2 | Uzun koşum | Host/VM zaman serisi, CPU, bellek, disk, orphan denetimi ve kalıcı audit saklama. |

Tam Phase 4M laboratuvarının **6 GiB** host kapısı geçerli. Tek motor için 512 MiB container limiti, daemon, WSL ve Windows rezervlerini kapsamaz. Phase 4K-T, 4G ve 5C **BLOCKED**. Phase 4N başlatılmadı, Phase 4O sunum hazırlığı açılmadı. Resmî yerel v1.0 ve production **NO-GO**. [4M-R kaynak kapısı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [Güvenlik incelemesi](V1_PLATFORM_PROVIDER_SECURITY_REVIEW.md)
