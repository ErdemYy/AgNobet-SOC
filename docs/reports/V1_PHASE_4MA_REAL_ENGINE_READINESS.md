# AğNöbet v1.0 — Phase 4M-A gerçek motor hazırlığı

**REAL ENGINE ACCEPTANCE PENDING** · 3 Aralık 2026

Açık CLI seçimi, güvenli adaptör bulunana kadar `sequential_runner_unavailable` döndürür. Sentetik kabul Windows Python QA koşumunu ve teslim sözleşmesini kapsar. Suricata, Zeek ve Golden PCAP için yeni gerçek runtime sonucu bulunmuyor. [Phase 4M-A raporu](V1_PHASE_4MA_SEQUENTIAL_PIPELINE_REPORT.md)

## Açık kabul kapıları

| Öncelik | Kapı | Gerekli kanıt |
| --- | --- | --- |
| P0 | Yetki ve kapasite | Ayrı gerçek motor onayı, mevcut **6 GiB** tam laboratuvar Windows RAM kapısı ve mevcut controller WSL, CPU, disk kapıları. Bu fazın 2,5 GiB sentetik eşiği yalnız Python QA içindir. |
| P0 | Platform adaptörü | Windows native için Job Object'e önceden atanmış owned process tree. Docker Desktop/WSL/Linux için daemon ve cgroup bellek, CPU, PID, scratch ve çıktı kota denetimi. Limitler çalıştırmadan önce ve sonra geri okunmalı. |
| P0 | Ayrık süreç rezervasyonu | Paralel başlama yarışında tek motor. Timeout, iptal, daemon hatası ve zorla kesilme sonrası owned scope kapanışı. Belirsiz kimlik veya kapanışta karantina. Sabit local image, ağ kapalı, pull kapalı, salt okunur girdi ve kısıtlı yazma alanı. |
| P1 | Gerçek dosya sözleşmesi | Suricata EVE ve Zeek NDJSON dosya seti, geçerli sessiz/boş capture çıktısı, log/timestamp biçimi, sayım ve boyut, en kötü geçerli bellek kullanımı. İki aşamanın hash, exit ve sıra kanıtı. |
| P1 | İzole kalıcılık ve vaka kanıtı | Ayrı QA DB/Redis hedeflerine açık bağlama. Backpressure, tekrar teslim, ACK/PEL/DLQ, run durumları, UTC ve exact event ID üyeliği. Normalizer gözlemi → detection → correlation → vaka/evidence zinciri. |
| P2 | Çökme ve uzun koşum | Güç kaybı sonrası manifest/dosya değerlendirmesi, orphan süreç ve disk kullanımı, kaçak log ve büyük PCAP performansı. |

Phase 4N için ayrı kullanıcı onayı, gerçek motor ve izolasyon kapılarının kapanması, izole datastore/geri alma planı ve test-capture/kanıt kapsamının onayı gerekir. Bu görevde Phase 4N başlatılmadı. [Düşük bellek tasarımı](V1_PHASE_4ML_LOW_MEMORY_LAB_DESIGN.md) · [Yürütme planı](V1_LOW_MEMORY_LAB_EXECUTION_PLAN.md)

## Yayın statüsü

| Alan | Durum |
| --- | --- |
| Phase 4M-A | Sentetik hat uygulandı ve kabul edildi. Gerçek motor kabulü bekliyor. |
| Tam Phase 4M runtime | **BLOCKED** · 6 GiB host RAM kapısı. |
| Phase 4K-T | **BLOCKED** · RAM. |
| Phase 4G ve Phase 5C | **BLOCKED**. |
| Phase 4N | Başlatılmadı. |
| Resmî yerel v1.0 ve production | **NO-GO**. |
