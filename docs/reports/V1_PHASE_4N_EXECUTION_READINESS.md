# AğNöbet v1.0 — Phase 4N hazırlık durumu

**Phase 4N yürütme hazırlığı BLOCKED** · 1 Aralık 2026. Phase 4M kaynak kapısı kapalı. Laboratuvar için tasarım ve dosyalar mevcut, runtime altyapı kabulü henüz tamamlanmadı. Yürütmeye geçiş için Phase 4M’nin çalışma zamanı kontrolleri ve kapsamı belirli ayrı kullanıcı onayı gerekir. [4M kabulü](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md)

## Senaryolar ve negatif kontroller

| Test | Hazır olan | Açık durum ve beklenen sınır |
| --- | --- | --- |
| LAB-01 · Port keşfi | Mevcut detektör ve offline sentetik kart. | Teyitli pozitif/negatif örnek ve temiz scope eksik. `port_scan.vertical` ancak kural koşulları karşılanırsa oluşur. Tek sinyalden vaka beklenmez. |
| LAB-02 · HTTP davranışı | Sabit SID `9000001`, canary ve normal kontrol ölçütleri, Phase 4M için pasif HTTP sağlık fixture’ı. | Canary testi için doğrulanmış hazır sentetik PCAP ve motor/kanıt kabulü gerekir. Yerel imza `IDS_ALERT` olabilir. HTTP girdisinden doğrudan davranışsal DetectionSignal veya vaka beklenmez. |
| LAB-03 · DNS anomalisi | Tunnel ve DGA için offline test kartları. | Pozitif vektör ve kontrol hash’leri bekliyor. DNS servisi kurulmadı. Bir çözümleme anomalileri tetikleyen yeterli veri sağlamaz. |
| LAB-04 · Korelasyon | Mevcut kural ve scope sözleşmesi ile test kartı. | Aynı capture domain’de onaylanmış hazır sinyal/kanıt ve farklı domain karşılaştırması gerekir. Eşleşen kural çifti ve kalıcı üyelik olmadan vaka gösterimi beklenmez. |
| NC-01 · Normal HTTP | `target` için zararsız sağlık yolu. | Runtime Phase 4M kabulü bekleniyor. Beklenti ilgili SID ile sınırlı. |
| NC-02 · Normal DNS | Normal DNS kontrol kartı. | Hazır offline örnek veya yalnız test bölgesine cevap veren lab DNS’i gerekir. Harici çözücü gerekmiyor. |
| NC-03 · Tek TCP | `target` için 8080/TCP dinleyicisi tanımlı. | Çalışan servis ve tek oturuma ait kanıt bekleniyor. İlgili scan/burst/beacon kuralları için kontrol yapılır. |
| NC-04 · Aynı PCAP | Kaynakta `--reuse-existing`, aynı stream girdisi ve correlation replay sözleşmeleri. | İzole persister/detector/correlator koşumu ve önce/sonra kalıcı sayaçları gerekir. Yeni run açmak ayrı durumdur. |
| NC-05 · Yetkisiz kanıt | Mevcut API/UI kapsam denetimi ve 404 beklentisi. | Lab API/UI profili, sentetik vaka ve vaka kapsamı dışındaki ANALYST gerekir. |

Referans yöntemler ve koşullar [Phase 4L test kartlarında](V1_SECURITY_LAB_TEST_CASES.md) ve [tespit matrisinde](V1_DETECTION_CAPABILITY_MATRIX.md) yer alır. Tablodaki hiçbir senaryo 4M’de yürütülmedi.

## Veri kökeni ve sunum

| Kaynak | SHA-256 ve durum |
| --- | --- |
| **A · RC2 kabul PCAP’i** | Beklenen `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Kaynak betik ve yerel kabul JSON’u kaydı eşleşiyor. İncelenen yerel PCAP dosyaları arasında bu hash bulunmadı. Tarihsel referans **19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka**. [Kabul betiği](../../scripts/v1_local_acceptance.py) · [RC2 matrisi](V1_RC2_TEST_MATRIX.md) |
| **Parser fixture** | Fiziksel dosya SHA-256 `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`. Validator 3.136 bayt ve 36 paket gördü. README’deki engine log arşiviyle kaynak hash’i eşleşti. [Parser arşivi](../../apps/ingest/tests/data/golden/README.md) |
| **Başka yerel E2E örneği** | Fiziksel dosya SHA-256 `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5`, 27.669.512 bayt. 4L’de B için tasarlanan 8 MiB sınırını aşıyor. 4M’de motor analizi yapılmadı. [Dosya kanıtı](../../deploy/security-lab/acceptance-20261201.json) |
| **B · New Lab PCAP** | Oluşturulmadı. Packet, engine, gözlem, tespit ve vaka sonuçları bilinmiyor. Bu Compose yalnız B lab altyapısı için hazırlandı. |

A ve B için DB, Redis, hesap, volume ve `golden/<run-id>` ile `controlled/<run-id>` kanıt kökleri ayrılmalıdır. A kendi veri alanında hazırlanır. B’de `postgres` → `migrate` → `redis` → `target` → pasif `client` sırası kullanılır. Offline ön incelemede Suricata ve Zeek ayrı ve ağsız planlanır. Ürünün mevcut bütünleşik CLI’si iki motoru paralel çalıştırdığı için ikisini çalıştıracak kapasite ayrıca hesaplanır. [Tasarım](V1_PHASE_4L_SECURITY_LAB_DESIGN.md) · [İşletim](V1_SECURITY_LAB_OPERATIONS_RUNBOOK.md)

Akademik canlı ekran gösterimi için yalnız ilgili lab DB/Redis’e bağlanan mevcut API ve BFF/UI profili gerekir. Kurulumdan önce stream ve iki DLQ’nun lab namespace’ine eşlendiğini, yerel auth cookie ve loopback peer davranışının korunduğunu doğrulayın. Port açılacaksa `127.0.0.1` ve ayrı, çakışmayan port kesinleştirilir. DB ADMIN/migrator runtime ile paylaşılmaz. Uygulama tarafında ayrı demo ADMIN, kapsamlı ANALYST ve kapsam dışı ANALYST kullanılır. `/incidents/{id}` → evidence → `/orbital` geçişinde aynı run, vaka ve gözlem ID’leri gösterilir. Kaynak baskısı veya ağ/kimlik uyuşmazlığında lab controller ile güvenli duruş uygulanır. Canlı ekran hazır olana kadar etiketli tarihsel RC2 kanıtı, diyagram ve parser özeti kullanılabilir. [Akademik demo planı](V1_ACADEMIC_DEMO_PLAN.md)

Gelecek trafik, capture, motor çalıştırma ve ürün entegrasyonu için ayrı onay, özel test kapsamı ve güncel preflight gereklidir. Phase 4N hazırlığı, canlı PostgreSQL veya Redis bakımına ve üretim yayın kararlarına bağlı değildir.
