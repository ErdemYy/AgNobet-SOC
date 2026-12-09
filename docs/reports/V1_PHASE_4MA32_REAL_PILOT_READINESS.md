# AğNöbet v1.0 — A3.2 gerçek motor pilotu hazırlığı

**REAL MOTOR PILOT PENDING** · 3 Aralık 2026

A3.2-P köprü ve hard kota sözleşmeleri sentetik kabul kapsamında doğrulandı. Windows lease dışlayıcılığı özel QA alanında iki gerçek Python prosesiyle sınandı. **Gerçek pilot kapalı**. Ürün `--engine-mode sequential` seçimi çıkış **3** ve `sequential_runner_unavailable` verir. [A3.2-P raporu](V1_PHASE_4MA32P_RUNTIME_PREPARATION.md)

| Öncelik | Kapı | Pilot öncesi gereken kanıt |
| --- | --- | --- |
| P0 | Açık yetki | Ayrı A3.2 gerçek pilot onayı, offline girdi ve hedef sınırı, izinli yerel daemon ve durma koşulları. |
| P0 | Canlı bridge | Native Windows observer ve imzalı guest observer eşlemesi. Sabit daemon/context/endpoint, WSL boot instance, Linux cgroup/mount/filesystem kimliği ve fresh sample. |
| P0 | Hard kota | İzole, byte/inode hard enforcement sağlayan Linux output filesystem veya proje kotası. Tam writable mount envanteri. Tmpfs/cgroup sınırları ve gerçek release kanıtı. |
| P0 | Admission | Host ve VM bağımsız ölçümü. A3.1 pilot önerileri ve düşüş eşiği ayrı kabul edilmeli. Gerçek image digest, policy, orphan yokluğu, lease ve cleanup kanıtları gerekir. |
| P0 | Gerçek transport | Mutasyon fiilleri için ayrı açık onay, sahipliği doğrulanan tam ID, özel daemon erişimi, PID bağlama ve gerçek cgroup readback. |
| P1 | Kurtarma | Gerçek platformda stale lease’in manuel incelenmesi, kabuk ve motor iptali, güç kaybı, beklenmeyen container çıkışı, hard quota kullanım ve veri koruma. |
| P2 | Uzun kullanım | Host/VM/engine bellek ve CPU ölçümü, disk bütçesi, zaman damgası ve audit tutarlılığı, ham çıktı saklama politikası. |

Sonraki yetkilendirme için önerilen sıra, gerçek container çalıştırmadan önce ayrı bir yerel salt okunur identity ve quota enforcement kanıtı hazırlamak, ardından sınırlı gerçek motor kabulü için açık onay almaktır. Mevcut tam 4M runtime **BLOCKED — 6 GiB**. Phase 4K-T, 4G ve 5C **BLOCKED**. Phase 4N ve 4O açılmadı. Resmî yerel v1.0 ve production **NO-GO**. [4M-R kaynak kanıtı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [A3.2-P güvenlik incelemesi](V1_RUNTIME_PREPARATION_SECURITY_REVIEW.md)
