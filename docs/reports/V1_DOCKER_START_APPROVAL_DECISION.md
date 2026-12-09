# Docker açılış onayı ve ilk gözlem sırası

**V1 DOCKER RESTART BLOCKED — INSUFFICIENT SAFETY EVIDENCE**

`DOCKER_START_APPROVAL_REQUIRED = TRUE`  
`DOCKER_START_AUTHORIZED = FALSE`  
`RUNTIME_PILOT_ALLOWED = FALSE`  
`LAB_START_ALLOWED = FALSE`

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` · QA `0dee15cf44ec4b529cc3a0307d0932b1`.

## Açılış öncesi eksikler

- 25 tarihsel ID için güncel restart policy ve kalıcı manuel duruş kanıtı yok. AğNöbet veritabanı ve Redis geçmişte otomatik başladı. 4 Aralık stop istekleri son durum belirsizliğini kapatmıyor. AFET360 dahil başka bir projenin otomatik açılma etkisi dışlanamadı.
- Yerel context kaydı ve VHDX dosya metadata'sı görüldü. Gerçek daemon/data root, image config ID, ağ ve volume sahipliği, iki rollback volume kimliği ve canlı mount ilişkileri yeni başlangıçta karşılaştırılmalı.
- Kapalı Windows kaynakları ölçüldü. Açılış sonrası RAM, commit, CPU, WSL bütçesi ve guest disk rezervi ölçülmeli. 6 GiB tam lab eşiği mevcut tahminde karşılanmıyor.
- Onay kapsamı açıkça Desktop'ın bir kez başlatılmasını, restart policy kaynaklı olası mevcut container başlangıçlarını ve sonrasındaki salt okunur gözlemi içermeli. Diğer proje etkisi çözümlenemiyorsa engel sürer. Bu belgenin oluşturulması onay vermez.

## Yalnız ayrı açılış onayından sonra

1. Başlatma öncesi Windows bellek/commit/CPU/disk örneklerini, beklenen context ve named pipe kaydını, tarihsel tam ID setini ve açılış zamanını sakla. Önceki servis stop kanıtlarını yalnız tarihsel işaret olarak taşı.
2. Ayrı yetkiyle yalnız Desktop açılışı tamamlandıktan sonra Windows süreçleri ve yerel named pipe'ı gözle. Pipe yoksa veya süreç kararsızsa dur. Servisleri kendiliğinden yeniden başlatma. Bu aşamada WSL dağıtımı komutla uyandırılmaz.
3. Açık süreç ve endpoint eşleştiğinde yerel sabit named pipe üzerinden yalnız seçili metadata oku. Önce daemon ID, işletim sistemi/platform, data root, cgroup ve disk bilgisi. Endpoint override, beklenmedik daemon veya Windows container modu görünürse çakışma olarak kaydet ve ilerleme.
4. Her durumda bulunan container'ları listele. Inspect ile tam ID, image ID/digest, Compose ve sahiplik etiketleri, efektif restart policy ve retry parametresi, state, started/finished zamanları, restart sayısı, health, port eşlemeleri, RAM/CPU/PID limitleri, ağ üyelikleri ve mount adları/erişim modlarını seç. Credential/Env, tam inspect ve servis içeriği kayıt dışında kalsın. Olay penceresinde create/start/stop/restart ve beklenmeyen ID farkını karşılaştır. Olay geçmişi eksikse duruş nedeni belirsiz olarak kalır.
5. AFET360 veya başka proje için beklenmedik başlangıç, aynı ad altında yeni ID, paylaşılan/yanlış volume, bind ya da ağ veya health sorunu görülürse QA admission kapalı kalsın. Olayı kaydet. Mevcut container, restart policy, ağ ve volume üzerinde düzeltme işlemi ayrı yetki ister.
6. Kararlı post-start Windows örneklerini al. Guest kaynağı yalnız zaten çalıştığı doğrulanan güvenilir, izinli collector ile ölçülür. Host ve guest sayaçları, namespace pin'leri, gerçek disk rezervi, kota ve lease kanıtı bulununca ilgili test kapısını yeniden değerlendir.

Yeni QA lifecycle ve fault injection, gerçek motor/Golden, canlı bakım ve backup kesimi, WSL/mount/kota ayarları, Phase 4N, bağımsız Windows, paketleme ve Git/yayın işleri bu salt okunur açılış kapsamından ayrıdır. [Test uygulama planı](V1_REAL_SERVICE_ACCEPTANCE_EXECUTION_PLAN.md) · [Başlangıç kanıtı](V1_DOCKER_SAFE_RESTART_READINESS.md)
