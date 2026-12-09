# Phase 4Q — Final aday kapsam onayı

3 Aralık 2026, TRT · **ONAY BEKLİYOR · G1 UNVERIFIED · RELEASE NO-GO**

## Önerilen karar

**A-min**. `main / 899eb486c876b1bef73df699e1fc4a7079c294c5` tabanında değişmiş `cli.py` ve `sequential.py` birlikte incelemeye alınsın. Hazırlık kodu taşınsa bile ardışık özellik kilitli kalsın. Koşulsuz INCLUDE_PROPOSED overlay dosyası yok. Candidate ID önerisi `agnobet-v1.0-4q-scope-draft`; gerçek aday üretilmedi.

| Sınıf | Sayı | Önerilen sınır |
| --- | ---: | --- |
| INCLUDE_GATED_PROPOSED | 2 | `cli.py` ve `sequential.py`, SHA ve fail-closed kabulüyle birlikte. |
| HOLD_FOR_DECISION | 6 | `docker_sequential.py`, `docker_platform.py`, `docker_transport.py`, `runtime_bridge.py`, `runtime_quota.py`, `runtime_lease.py`. Gerçek kabul ve onay beklenirken ürün paketi aday listesi dışında. |
| TEST_ONLY | 5 | Dört yeni ingest test dosyası ve `runtime_lease_worker.py`. QA alanında ve ilgili fixture/import bağıyla. |
| DOCUMENTATION_ONLY | 82 | Kanıt ve yürütme belgeleri. Dağıtım dokümanı seçkisi ayrı karar. |
| LAB_ONLY | 9 | İzole lab çalışma kaynakları ve policy testi. Ürün paketinden ayrı. |
| EXCLUDE_PROPOSED | 4 | Üç lab ortam/inceleme JSON kaydı ve akademik demo planı. |
| INCLUDE_PROPOSED | 0 | Koşulsuz overlay dosyası önerilmedi. |

A-min dışındaki **B** seçeneği, mevcut çalışma ağacını değiştirmeden checkpoint’in CLI baytlarını ve eski paralel argüman sözleşmesini temiz adayda seçer. Ardışık CLI ve yeni modüller ayrı çalışma olarak kalır. Her iki seçenekte önce aktif paketleyici ile onaylı seçki arasındaki fark çözülmeli, sonra aday SHA/allowlist onaylanmalı. Eski paketleyicinin değişen yol kontrolünden geçmek, izin verilmeyen izlenen dosyaları otomatik olarak ayıklamaz.

## Kanıt ve kapılar

| Kapı | Durum | Açık kabul |
| --- | --- | --- |
| G1 · Kimlik/bütünlük | **UNVERIFIED** | Onaylı iki dosya veya B seçimi, final allowlist, SHA, aday kimliği, paketleyici uyumu ve kilit regresyonu. |
| G2 · Kaynak/izolasyon | **BLOCKED** | Tek motor 4 GiB başlangıç / 3 GiB devam, bağımsız guest kaynak ve quota; tam lab 6 GiB. |
| G3 · Gerçek motor/ingest | **BLOCKED** | Taze digest/config ID, gerçek motor kabulü ve izole lifecycle. |
| G4 · Kalıcılık/recovery | **BLOCKED** | Yeni canlı 4K-T, ayrı restore ve PG–Redis sınır kabulü. |
| G5 · Güvenlik/SOC | **NOT RUN** | Final aday ve exact evidence/rol regresyonu; 4N ayrıca yetkilendirilir. |
| G6 · Bağımsız Windows | **BLOCKED** | Yetkili ayrı Windows 11 PC veya VM ve temiz hedef QA. |
| G7 · Erişilebilirlik/dayanıklılık | **UNVERIFIED** | Fiziksel cihaz/AT ve dayanıklılık kanıtları. |
| G8 · Yayın/rollback | **BLOCKED** | Final RC, son kabul, rollback ve kullanıcı GO. |

4P kuyruğundaki **11 P0 / 5 P1 / 3 P2** açık kaydın hiçbiri bu statik incelemeyle kapanmadı. `working_tree_contains_unreviewed_paths` beklentisi Q01/G1 altında, DLQ/ACK ve scope boşlukları Q08/G4 altında. Aynı riskler ikinci kez sayılmadı.

## Kullanıcı karar sırası

1. A-min veya B seçimini, HOLD dosyalarının kapsamını ve paket yol izin listesini karara bağlama. Bu rapor seçim yapmaz.
2. Ayrı LOW-RAM yetkisiyle **F01, F04, F11 ve F13** mock testlerini tasarlama/uygulama ve tek süreçle hedefli koşma. Özellikle DLQ append başarısızken ACK’in işlenip işlenmediği, append başarılıyken ACK yanıtı kaybolduğunda tekrar ve yanlış scope kanıtı. Gerçek PG/Redis doğrulaması sonraki ayrı yetkiye bağlı.
3. Son aday ve bağımsız Windows/4K-T/lab yürütme pencereleri için ayrı yetkilendirmeler. Kaynak/ortam kabulü ve gerçek motor koşuları önceki kapıları korur.

**`RUNTIME_PILOT_ALLOWED = FALSE`, `REAL_QUOTA_ACCEPTED = FALSE`.** 4K-T kararlı RAM ve yeni bakım onayı bekliyor. 4G ayrı Windows bekliyor. Gerçek motor, tam lab ve 5C **BLOCKED**, 4N **NOT STARTED**. Yerel v1.0 ve production **NO-GO**.

[Dosya matrisi](V1_92_FILE_OVERLAY_DECISION_MATRIX.md) · [İki seçenek](V1_SEQUENTIAL_FEATURE_RELEASE_OPTIONS.md) · [14 hata senaryosu](V1_POSTGRES_REDIS_FAILURE_BOUNDARY_TEST_PLAN.md) · [Aday manifest taslağı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4q-1dcc250b805940c6ae6042f9316fb843/final-candidate-scope-proposal.json) · [4P yürütme kuyruğu](V1_REMAINING_EXECUTION_QUEUE.md)

