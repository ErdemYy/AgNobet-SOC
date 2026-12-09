# AğNöbet v1.0 — Phase 4M-A3 gerçek motor yürütme hazırlığı

**REAL RUNTIME ACCEPTANCE PENDING** · 3 Aralık 2026

Phase 4M-A2, adaptörün sahte Docker, sahte inspect ve sahte cgroup yanıtlarıyla kabulünü tamamladı. Gerçek yürütme için ayrı kullanıcı onayı ve aşağıdaki kapılar gerekli. CLI `--engine-mode sequential` gerçek adaptöre bağlı değildir. [Phase 4M-A2](V1_PHASE_4MA2_SECURE_ENGINE_ADAPTER.md)

| Öncelik | Geçiş kapısı | Gerekli kanıt |
| --- | --- | --- |
| P0 | Yetki ve gerçek kaynak yeterliliği | Kullanıcıdan ayrı sınırlı runtime onayı. Tam laboratuvar için mevcut **6 GiB** Windows RAM kapısı ve controller’ın CPU, WSL RAM ve disk kontrolleri. |
| P0 | Sabit yerel daemon ve process transport | İzinli Docker executable ve daemon kimliği, temiz ortam, explicit endpoint, shell kapalı. Süre/bayt kotası, iptal, child process reaping ve daemon iletişim hatalarının kanıtı. |
| P0 | Kota ve mount provizyonu | Sahipliği sınırlandırılmış run/lease dizinleri. Docker Desktop/WSL kanonik yollarının doğru dosyalara çözülmesi. Yazarken byte ve inode kotası, input/config salt okunur, scratch ve /dev/shm sınırları. |
| P0 | Kernel ve kaynak yaşam döngüsü | Yerel daemon inspect alanlarının eşliği. Çalışan container cgroup v2 CPU, RAM, swap ve PID geri okuması. Beklenmeyen restart, cgroup ve mount kalıntısı, create yanıtı kaybı, kullanıcı iptali ve parent çökmesi sonrası güvenli operatör işlemi. |
| P0 | İmaj ve çalışma kimliği | Suricata ve Zeek için yerel repository digest, image config ID, motor binary sürüm kanıtı, imaj `VOLUME` ve healthcheck özellikleri. Yalıtılmış hostta ağsız ve image pull kapalı koşum. |
| P1 | Gerçek çıktı ve teslim | İki motorun offline verisi, dosya allowlist’i, UTC, çıktı boyutu ve hash’i. Seyrek kayıtlı veya hızlı biten örnekler. Orta ve uzun analiz yükünde bellek/CPU/disk ölçümü. |
| P1 | İzole kalıcılık ve kanıt zinciri | Ayrı QA DB/Redis ve açık hedef onayıyla run geçişi, gözlem provenance ve idempotency, backpressure ve vaka üyeliği. |
| P2 | Operasyonel dayanıklılık | Güç kesintisinde lease ve manifest dayanıklılığı, uzun saklama, log bütçesi ve operatör incelemesi. |

Phase 4M tam runtime, Phase 4K-T, Phase 4G ve Phase 5C **BLOCKED**. Phase 4N başlatılmadı. Phase 4O sunumuna geçilmedi. Resmî yerel v1.0 ve production **NO-GO**. [4M-R kaynak kapısı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [Phase 4M-A2 güvenlik incelemesi](V1_DOCKER_ENGINE_ADAPTER_SECURITY_REVIEW.md)
