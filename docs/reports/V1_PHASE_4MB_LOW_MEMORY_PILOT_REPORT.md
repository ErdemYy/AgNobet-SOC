# AğNöbet v1.0 — Phase 4M-B düşük bellek çevrimdışı pilotu

**V1 PHASE 4M-B LOW-MEMORY OFFLINE PILOT ACCEPTED — FULL LAB STILL BLOCKED** · 3 Aralık 2026

Kullanıcının sınırlı pilot onayı kapsamında beş grup sırayla çalıştırıldı. Tamamlanan koşumda **56 PASS, 0 FAIL, 0 SKIP**. Dış servis gerektiren üç kabul grubu **BLOCKED**. Windows Job Object sınırları doğrulandı. Tepe working set **80,09 MiB**, tepe private commit **64,73 MiB**. [Test matrisi](V1_LOW_MEMORY_PYTHON_TEST_MATRIX.md) · [Kaynak kanıtı](V1_LOW_MEMORY_RESOURCE_EVIDENCE.md)

## Kabul kapsamı ve izolasyon

Parser 20, detection 14, korelasyon 9, idempotency 7, güvenlik regresyonu 6 test geçti. Golden motor çıktıları yerine parser örneğine ait arşiv EVE/Zeek kayıtları ve sentetik Python olayları kullanıldı. HTTP canary imzası ayrıştırıldı. Arşivdeki HTTP ve IDS alarm kayıtlarının davranış detector görünümüne alınmadığı ayrıca doğrulandı. Korelasyon bulguları karar fonksiyonu ve kanıt bağı düzeyindedir. [Parser kayıtlarının kökeni](../../apps/ingest/tests/data/golden/README.md) · [Çalışan pilotun test kayıtları](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/completed-result.json)

Statik incelemede DB, Redis ve Alembic subprocess yolları içeren fixture’lar tespit edildi. Açık test düğümü listesi, fixture closure doğrulaması ve `AGNOBET_SKIP_INTEGRATION=1` bu yolları dışarıda tuttu. Dış pytest eklenti yükleme kapalıydı. Son koşumda ağ bağlantısı, alt süreç veya izin dışı dosya işlemi girişimi kaydedilmedi. Koruma işlevi, gerçek çağrı açmadan audit olaylarıyla sınandı. İlk hazırlık denemelerinde yerel makine adı sorgusu, pytest’in boş aygıt log açılışı ve geçici `current` symlink’i durduruldu. Bu işlemler dış bağlantı veya test verisi aktarımı üretmedi. QA harness’inde yerel makine adı sorgusu ayrıldı, pytest logging eklentisi ve geçici symlink yardımcısı kapatıldı, fixture kimliği doğrulaması düzeltildi. Ürün kodu ve venv paketleri değiştirilmedi. İlk denemelerin tanı dosyaları korunuyor.

## Değişmezlik

| Kaynak | Başlangıç ve bitiş doğrulaması |
| --- | --- |
| PostgreSQL / Redis | Canlı PostgreSQL **17.6 / `0011`** salt okunur sorguda, Redis **8.4.8** yerel binary sürüm kontrolünde eşleşti. R9C/PostgreSQL container ID, start/restart bilgileri ve mount parmak izleri eşleşti. |
| Docker ve rollback | Lab ve lab dışı container, ağ ve volume envanteri parmak izleri eşleşti. 4K ve 4K-T şifreli yedek SHA-256 değerleri ve rollback volume kayıtları eşleşti. |
| Git ve arşiv | `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş ve izlenen ağaç temiz. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Sekiz modelin disk ve ZIP özeti eşleşti. |
| Golden PCAP | Yalnız başlangıç/bitiş SHA-256 okuması. `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` eşleşti. Pilot girdisi olarak açılmadı, kopyalanmadı veya replay edilmedi. |

[Ön kontrol ve koruma manifesti](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/protection-and-preflight.json)

## Kalan kapsam ve riskler

- **P0** Tam Phase 4M çalışma zamanı hâlâ BLOCKED. 6 GiB kapısı korunuyor. Kapsam, gerçek motorlar, Docker izolasyonu ve bağımsız PostgreSQL/Redis çalışma zamanı için kabul üretmedi.
- **P1** Kalıcı Incident/evidence üyeliği, gerçek stream ACK/PEL/DLQ, restart ve uçtan uca idempotency ayrı servisli doğrulama ister. Kısmi offline pilot gerçek SOC ve Yörünge UI kabulü sağlamaz.
- **P2** Kısa pilotun tüketimi büyük veri veya uzun çalışma kapasitesini temsil etmez. Ağ kanıtı, denetlenen CPython işlemlerini ve seçilen saf test zincirini kapsar. [Kaynak ve izolasyon ölçüm sınırları](V1_LOW_MEMORY_RESOURCE_EVIDENCE.md)

Sıradaki inceleme, Phase 4M-L’deki A profili için ayrı geliştirme onayı ve ardışık motor/muhafaza sözleşmesidir. Phase 4K-T, 4G, 5C ve tam Phase 4M **BLOCKED**. Resmî yerel v1.0 ve production **NO-GO**. Phase 4N başlatılmadı. [Düşük bellek yürütme planı](V1_LOW_MEMORY_LAB_EXECUTION_PLAN.md)
