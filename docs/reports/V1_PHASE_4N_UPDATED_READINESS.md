# AğNöbet v1.0 — Phase 4N güncellenmiş hazırlık

**Phase 4N BLOCKED** · 3 Aralık 2026. Golden girdi hazır. Phase 4M-R çalışma zamanı kabulü, Windows host RAM eşiği nedeniyle henüz tamamlanmadı. [4M-R kararı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [Çalışma zamanı matrisi](V1_SECURITY_LAB_RUNTIME_ACCEPTANCE_MATRIX.md)

| Hazırlık | Durum |
| --- | --- |
| Mod A · Golden PCAP | 19.259 paket, 13.951.135 bayt ve `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` SHA-256 yeniden doğrulandı. RC2 sayıları tarihsel kanıttır. |
| Mod B · Yeni lab | Compose profili hazır. Ağ/roller/runtime sınırları, sağlık ve güvenli stop/restart sonuçları bekliyor. Yeni PCAP ve sayaç üretilmedi. |
| LAB-01–04 | Mevcut offline test kartları uygulanabilirlik değerlendirmesine hazır. Ayrı onaylı sentetik girdiler, sağlıklı lab ve kapsamı doğrulanmış kanıt gerekir. |
| Negatif kontroller | Normal HTTP/DNS/TCP, tekrar işleme ve yetkisiz kanıt erişimi için önceki test kartları geçerli. Lab ve varsa gerekli ürün profili/rol/fixture henüz kabul edilmedi. |

Bir sonraki çalışma zamanı kabulü için yedi yeni Windows RAM örneğinin tamamı en az 6 GiB olmalı, controller preflight ve sahiplik kontrolleri geçmeli. Ardından lab PostgreSQL/Redis ayrımı, runtime izolasyonu ve limitler, zararsız sağlık testi, stop/restart ve veri kalıcılığı tamamlanmalı. Bu kanıtlar incelendikten sonra Phase 4N için ayrıca kullanıcı onayı gerekir. Mod A ile B bağımsız veri alanları ve kanıt kökleri kullanır. Golden dosyası B’nin 8 MiB tasarım sınırına tabi yeni PCAP yerine kullanılmaz. [Phase 4L test kartları](V1_SECURITY_LAB_TEST_CASES.md) · [Önceki Phase 4N hazırlığı](V1_PHASE_4N_EXECUTION_READINESS.md) · [Golden restorasyonu](V1_PHASE_4MQ_GOLDEN_PCAP_RESTORATION.md)

Phase 4N ve Phase 4O bu koşumda başlatılmadı. Canlı PostgreSQL `0011`, Phase 4K-T/4G/5C **BLOCKED**, resmî yerel v1.0 ve production **NO-GO** kararları korunuyor.
