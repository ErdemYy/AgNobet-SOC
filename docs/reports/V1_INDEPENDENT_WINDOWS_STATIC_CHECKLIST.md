# Bağımsız Windows 11 — Statik kabul listesi

3 Aralık 2026 · **4G BLOCKED.** Bu checklist hedef operatör içindir. Orijinal RC2 ile final C sonuçları ayrı dizin/kimlik altında tutulur. Çalışma hostunda yeni klasör ya da kullanıcı profili bağımsız hedef kanıtı olarak kullanılmaz.

| Sıra | Statik olarak izlenebilir şart | Beklenen hedef kanıtı |
| --- | --- | --- |
| W01 · Yetki ve hedef | İkinci Windows 11 PC veya ayrı Windows 11 VM, yetkili operatör, ayrı OS ve Docker data root. WSL2 kullanılıyorsa v2 desteği ve seçili backend; Linux amd64 daemon ve disk/RAM. | `target-environment.json` · hedef takma adı, OS, platform, araçlar, kaynak rezervi, izin. |
| W02 · Paket | Orijinal RC2 ZIP ve tam SHA, iç 951 payload/manifest, başvuru checkpoint ve lock SHA; final aday ayrı. | `zip-verify.json` ve aday/lock/model manifesti. |
| W03 · Araç ve kaynak | Python 3.12+, uv 0.12+, Node 24+, pnpm 12.6.0, Edge, Docker Desktop Linux amd64. Yetkili dependency/image kaynağı ve dört digest. | `preflight.json` · port çakışması, motor, imaj, komut çıkış kodları. |
| W04 · Veri ve secret ayrımı | Ayrı PG/Redis volume, test credential, loopback portlar, temiz QA artefakt kökü. `3000/8000` varsayılan launcher; dinamik rehearsal farklı port kullanabilir. | `install-rehearsal.json` · kaynak sahipliği, binding, volume ve redakte rol kanıtı. |
| W05 · İlk başlangıç | 0012/Gin, R9C ACL, API/BFF hazır, sentetik admin/analyst, 401/403 ve scope 404. | İlk başlangıç logu + readiness + RBAC. |
| W06 · On iki alan | Overview, Telemetry, Detections; Incidents, Incident Detail, Orbital, Incident Management; Intelligence; Sensors ve Sensor Detail; ML Research; User Management. Audit ayrıca çapraz idari doğrulama olarak kontrol edilir. | Sayfa ve ekran kimliği, rol, beklenen durum, izinli fixture, varsa boş durum açıklaması. |
| W07 · Golden SOC | 19.259 paket, 711/619, 1.330/16/3. Vaka/evidence/Yörünge exact ID ve normalizasyon provenance. | Redakte API/DB/browser kanıtı; UI öncesi canary ayrımı. |
| W08 · İkinci başlangıç ve hatalar | Redis ve PG kontrollü restart, oturum/vaka/audit sürekliliği, replay/PEL/DLQ; Docker yok, port dolu, servis hazır değil, yanlış imaj/ZIP, eksik model/bağımlılık veya şema için güvenli ret. | Başlangıç ve bitiş JSON, ayrı restore, tanı/abort izleri ve redakte log. |
| W09 · Fiziksel/AT | Manuel ekran okuyucu, fiziksel mobil GPU, güç kaybı ayrı izin ve araç ister. Operatör açılış/kapanış ve sapmaları kaydeder. | Ekran okuyucu/cihaz/OS, sonuç ve ayrı risk kararı. |

[4G raporu](V1_PHASE_4G_REPORT.md) · [Kurulum kılavuzu](../runbooks/V1_INDEPENDENT_INSTALL_QA.md) · [Hedef kabul formu](V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md) · [Launcher](../../scripts/desktop-launcher/Launch-AgNobet.ps1) · [Recovery](../runbooks/V1_LOCAL_RECOVERY.md)

