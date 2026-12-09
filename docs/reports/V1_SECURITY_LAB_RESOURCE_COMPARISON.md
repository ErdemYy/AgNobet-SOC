# AğNöbet v1.0 — Düşük bellek profilleri kaynak karşılaştırması

3 Aralık 2026 · Aşağıdaki alternatif bütçeler planlama aralığıdır. Phase 4M-L’de süreç, motor veya container çalıştırılıp tüketim ölçülmedi. [Phase 4M-R ölçümleri](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [Mimari tasarım](V1_PHASE_4ML_LOW_MEMORY_LAB_DESIGN.md)

## Ölçülmüş geçmiş ve tahminler

Phase 4M-R kaydında Windows fiziksel RAM **15,25 GiB**. Docker Desktop yeniden açıldığında host kullanılabilir RAM **3,37–3,57 GiB**. Ayrı bir preflight örneğinde Docker/WSL toplamı yaklaşık **7,38 GiB**, WSL kullanılabilir RAM yaklaşık **6,5 GiB** ve Docker diski yaklaşık **917 GiB** boştu. Önce-sonra farkı Docker Desktop, WSL ve otomatik başlayan canlı servislerin ortak etkisini içerir. Docker kapalıyken alınan **6,28–6,39 GiB** örnekleriyle Docker açıkken alınan değerlerin farkı tek bileşenin tüketimi olarak kullanılamaz. [4M-R takip ölçümleri](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md)

| Ölçüt | A · Ardışık çevrimdışı hat | B · Python offline test | C · Minimal izole Docker |
| --- | --- | --- | --- |
| Tahmini ek host RAM / toplam tepe | Motor fazı +0,75–1,50 GiB · yaklaşık 12,4–13,4 GiB toplam. Entegrasyon ve UI ayrı bütçelenir. | +0,15–0,75 GiB · yaklaşık 11,8–12,6 GiB toplam. | Altyapı +0,75–1,75 GiB · yaklaşık 12,4–13,6 GiB toplam. Offline motor ve UI çakışmaları bu aralığa dahil değildir. |
| Docker/WSL ihtiyacı | Docker zaten açıksa bir motor için 1 GiB container sınırı ve ek VM çalışma payı. Motor fazında yeni lab DB/Redis gerekmez. Önerilen ayrı profilde ön koşul ≥3 GiB WSL kullanılabilir RAM. | Yeni Docker/WSL kaynağı gerekmez. Mevcut daemon veya VM kullanımına müdahale edilmez. | Docker/WSL zorunlu. Mevcut ≥3 GiB WSL ve ≥6 GiB Windows kapısı uygulanır. Docker Desktop yükü genel host ölçümünde yer alır. |
| RAM/CPU/PID sınırları | Mevcut motor sınırları 1 GiB, 2 vCPU, 256 PID. Aynı sınırlar gelecekte sürüm probe’larına da uygulanır. Host normalizer/detector için başlangıç tahmini 0,75 GiB ve 1 vCPU. | Bir Python test süreci, önerilen 0,75 GiB süreç ağacı sınırı, 1 vCPU hedefi ve alt süreç yok. Etkin Windows Job Object sınırları pilotta doğrulanır. | `postgres` 512 MiB/0,75 CPU/64 PID, `migrate` 384 MiB/0,50/64, `redis` 256 MiB/0,50/64, `target` 96 MiB/0,25/24, `client` 64 MiB/0,25/16. Servis başına `/tmp` 16 MiB. |
| Eşzamanlılık | Bir sürüm probe’u veya motor, ardından normalizer/worker fazı. Ayrı ürün entegrasyonu yokken en çok bir lab container. | Bir test süreci, paralel pytest işçisi yok. | Normal tepe dört servis, 928 MiB/1,75 vCPU. İlk migration `postgres+migrate` 896 MiB/1,25 vCPU. Motor işinde hedef/istemci ve gerekmeyen lab servisleri ayrı durdurulur. |
| Disk | ≥2 GiB boş çalışma ve kanıt alanı, pilot run başına 256 MiB kanıt üst sınırı önerisi. İmajlar önceden yerelde hazır. | ≥512 MiB boş alan, run başına 128 MiB geçici çıktı/kanıt üst sınırı. Mevcut venv ve fixture kullanılır. | Host ve Docker diskinde ayrı ayrı ≥2 GiB boş alan. İlk pilot için 1 GiB lab veri/kanıt büyüme bütçesi. PostgreSQL/WAL ve Redis AOF büyümesi ölçülür. |
| Kapatılabilen bileşenler | Yalnız run’a ait motor veya işçi. Üretilen kanıt korunur. | Yalnız kendi test süreci. | Yalnız sahipliği doğrulanmış lab servisleri. Lab volume’leri korunur. |
| Performans maliyeti | Birbirine eklenen motor süreleri, ara dosya hash’i, soğuk başlangıç ve bazen yeniden açılan veri servisi. | Tek süreç ve az I/O. Çalışma süresi hedefli test sayısına bağlı. | Tekrar servis açılışı, AOF/WAL, migration ve readiness beklemeleri. UI ayrı açılırsa tarayıcı yükü eklenir. |
| Önerilen host rezervi | Pilot için **2 GiB** boş rezerv + 1 GiB motor + 0,5 GiB değişken yük → başlangıç önerisi **3,5 GiB**. Her yeni aşama yeniden ölçülür. | **1,5 GiB** boş rezerv + 0,75 GiB süreç bütçesi + 0,25 GiB pay → başlangıç önerisi **2,5 GiB**. | Phase 4M için mevcut **6 GiB başlangıç kapısı**. Yeni ölçümle değişiklik önerilmedikçe geçerli. |

Toplam host tahmini, 15,25 GiB fiziksel RAM’den Phase 4M-R’nin 3,37–3,57 GiB kullanılabilir örneklerinin çıkarılıp tahmini ek yükün eklenmesiyle elde edildi. Bu basit planlama hesabı Windows commit, paylaşılan working set veya WSL cgroup ölçümü değildir. A ve B için önerilen kapılar uygulanmış veya onaylanmış eşikler değildir. A için 3,5 GiB örnek aralığının içindedir. Kararlı geçiş varsayımı yapılmaz. Ölçüm yöntemi ve ayrı onay [yürütme planında](V1_LOW_MEMORY_LAB_EXECUTION_PLAN.md) tanımlıdır.

## Akademik demo uygunluğu

| Beklenen gösterim | A · Ardışık hat | B · Offline test | C · Minimal Docker |
| --- | --- | --- | --- |
| Golden PCAP kimliği | Evet. Aynı dosya hash’i, biçim ve paket sayısı. | Evet. Salt okunur validator. | Evet. Altyapıdan bağımsız doğrulama. |
| Yeni gerçek Suricata/Zeek çıktısı | Ardışık mod ve motor kabulü sonrasında. | Arşiv logları kullanılabilir. Yeni motor çıktısı kapsam dışı. | Ayrı ağsız motor fazı ve kapasite onayı sonrasında. |
| Detection → Incident | Saf kararlar dosya aşamasında değerlendirilebilir. Kalıcı vaka zinciri lab entegrasyonuna bağlı. | Parser, detector ve correlator kararları ayrı test edilir. Kalıcı ürün zinciri ölçülmez. | Lab worker ve DB/Redis entegrasyonu eklendiğinde kalıcı zincir test edilebilir. |
| İdempotency | Dosya/run/olay kimliği doğrulaması mümkün. Redis ACK/restart ve PostgreSQL tekrar teslimi ayrı entegrasyon ister. | Deterministik ID, tekrar girdisi ve duplicate kural yolları sınanabilir. Ürün dayanıklılığı ölçülmez. | Consumer lag/PEL/DLQ ve önce/sonra DB kanıtıyla uçtan uca ölçülebilir. |
| Gerçek SOC UI | Ayrı lab API/BFF/UI profiline bağlı. | Kapalı. Tarihsel kabul ekranları ve rapor kullanılabilir. | Loopback, lab RBAC ve kaynak bütçesi doğrulanan ayrı ürün profiline bağlı. |
| Yörünge 3D | Persist edilmiş gözlem ve vaka bağları ile ürün profili gerekir. | Tarihsel kanıt veya arşiv görseli gösterilebilir. Yeni 3D kanıtı yok. | Ürün profili, gerçek lab evidence ID’leri ve WebGL doğrulaması sonrasında. |
| İzole yeni senaryo | Ayrı onaylı sentetik dosya girişiyle genişler. Trafik üretimi bu profilin parçası değildir. | Yalnız yerel fixture ve kayıt tabanlı testler. | İzole hedef ve pasif istemci zemin sağlar. Sonraki trafik ve capture yetkisi ayrıdır. |
| Eksik tam kabul | Gerçek DB/Redis/işçi ve UI/RBAC koşumu, bunlar eklenmedikçe eksik. | Motor, kuyruk, DB, incident persistence, RBAC ve UI eksik. | Mevcut dört servis tek başına motor, ürün işçisi, API/UI ve tam PCAP zincirini kapsamaz. |

Arşiv parser logları **36 paketlik** ayrı fixture’a aittir. **19.259 → 711 + 619 → 1.330 → 16 → 3** zinciri tarihsel RC2 kabulüdür. Yeni profilin sonuçları kendi run, SHA-256 ve ölçüm tarihiyle sunulur. [Parser arşivi](../../apps/ingest/tests/data/golden/README.md) · [RC2 matrisi](V1_RC2_TEST_MATRIX.md) · [Demo planı](V1_ACADEMIC_DEMO_PLAN.md)
