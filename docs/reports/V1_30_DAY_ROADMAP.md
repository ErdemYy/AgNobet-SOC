# AğNöbet v1.0 — 30 günlük yerel teslim planı

**Hedef 28 Aralık 2026, İstanbul saati.** Teslim kapsamı loopback üzerinde çalışan, çevrimdışı PCAP ile gösterilebilen ve yeniden kurulabilen yerel sürümdür. Phase 5B ACCEPTED/CLOSED, R9C LOCAL REDIS CUTOVER ACCEPTED, Phase 5C BLOCKED ve Production NO-GO.

[P0–P2 kapsamı ve kanıtlar](V1_PRODUCT_AUDIT.md) · [Checkpoint kapsamı](V1_SAFE_CHECKPOINT_PLAN.md)

| Dönem | Teslim ve sıra | Bağımlılık ve bağımsız kabul |
| --- | --- | --- |
| 28 Kasım–1 Aralık | P0 başlangıç durumu, denetlenmiş checkpoint adayları, ayrı test profili ve çalıştırılabilir PCAP tarifi. P0 motor imajı seçimini kurulum adımına bağla. | Dosya listesi ve secret taraması, origin korumalı API smoke, iki sağlıklı bağımlılık, tarayıcı giriş smoke, imaj kimliği ve sürüm kaydı. Checkpoint için ayrı kullanıcı kararı. |
| 2–8 Aralık | P0 Ana Akış. Kurulumdan sentetik PCAP seçimine kadar tek belgeli CLI akışı. Girdi sınıflandırması, tekrar işleme ve worker drain. Overview → Telemetry/Detections → Incident → Orbital kanıt geçişleri. P1 kullanılabilir boş/hata/yükleniyor durumları ve sürdürülebilir vaka akışı. | Sıfırdan izole profil, doğrulanmış imajlar, model/uzak sensör gerektirmeyen fixture. Her kayıtta köken, gerçek API sayıları, sıfır sessiz düşüş, sabit fixture için aynı beklenen zincir. İkinci çalıştırmada mevcut deliller korunur, retler anlaşılır. Kritik Chromium masaüstü ve mobil akış geçer. |
| 9–15 Aralık | P0 kayıt/rol ayrımı ve kapalı ingestion güven sınırı. P1 kontrollü sensör yönetimi, heartbeat/sertifika durumunun açık gösterimi, hata/ret akışları. ML registry ve araştırma etiketi, gerçek inference/SHAP ve veri yetersizliği görünümü. | Loopback test CA ve sentetik fixture. Analyst yazma retleri, admin işlem sonucu, disabled sensör ve hatalı trust sınırı. ML artifact hash doğrulaması, tekrarlanabilir küçük eğitim testi, model/çıkarım izlenebilirliği ya da açık veri yetersizliği. Model terfisi ve otomatik yaptırım kapsam dışı. |
| 16–22 Aralık | P0 Orbital’de kaynak ve vaka bağının tutarlılığı, statik fallback. P1 kamera, seçim, klavye, filtre ve mobil okunurluk. P2 görsel inceltme, sahne yoğunluk ayarı ve isteğe bağlı yerel gezinme iyileştirmeleri. | Aynı fixture ile API ↔ sahne node/edge ve filtre eşliği. Boş veri, GPU yokluğu, context loss ve yeniden deneme. 390/1440 pikselde kamera/seçim ve delil paneli kullanılabilir. Desteklenen referans makinede yükleme süresi ve frame ölçümü kaydedilir. |
| 23–28 Aralık | 23 Aralık feature freeze. P0 kapsamlı regresyon, temiz kurulum, R9C ile restart/readiness, yedek/kurtarma provası, release candidate ve final karar. P2 açık işler ertelenir. | Kurulan digest ve paket manifesti, ayrı QA kaynaklarında testler ve kurulum kılavuzu. Kullanıcı verisi ve secret içermeyen kanıt paketi. Tüm P0 kabul koşulları geçmeden aday v1.0 olarak etiketlenmez. |

## Her geliştirme diliminin testleri

- Değişen modülün hedefli birim ve entegrasyon testlerini çalıştır. API liveness/readiness, oturum ve modüle ait salt okunur endpoint ile smoke uygula.
- Web değişirse TypeScript ve ilgili tarayıcı senaryosunu masaüstünde ve bir mobil genişlikte çalıştır. Eylem sonucunu API, kayıt veya kullanıcı oturumu üzerinden izle.
- Persistence, imaj, işçi veya sertifika değişirse ilgili Docker/DB kontrollerini, seçilmiş replay/restart ve negatif yetki probunu izole profilde çalıştır.
- Her dilim gözlenen sonuç, ölçülemeyen koşul ve kanıt diziniyle kabul edilir. Fail/skip sebepleri açık yazılır.

## Final release kabulü

- Tam Python ve web birim/entegrasyon seti, TypeScript, build ve kapsamlı tarayıcı regresyonu. Temiz yerel kurulum ve ikinci başlangıç. Anonim, analyst, admin ve CSRF/oturum iptal testleri.
- PCAP motor/normalizasyon, disk ve kuyruk tutarlılığı, tekrarlanabilir işleme, sahte veri etiketleri, risk açıklaması, dashboard ve Orbital eşliği. İlgili verileri yalnız sahte profile geri yükle.
- Sensör kayıt/revoke/ret ve çevrimdışı davranış, Intel lab güncelleme kuyruğu ve ML artifact/inference/SHAP sınırları. Mobil ve masaüstünde klavye, boş/hata/yükleniyor ve WebGL fallback.
- Kullanım kılavuzu, boyut/süre ölçümleri, bilinen sınırlamalar, yerel artefact checksum’ları ve final rapor. 28 Aralıkta açık P0 varsa yerel v1.0 yerine doğrulanmış aday ve açık kapılar raporlanır. P1 için işleyen çekirdek akışı koruyan belgeli erteleme kararı gerekir. P2 yayın engeli değildir.

## Üretim kapısında kalan işler

Phase 5C kapanış matrisinde Zeek kaynak/ABI/tedarik zinciri ve açık güvenlik kayıtları, hedef digest taramaları, kontrollü PostgreSQL güvenlik geçişi, hedef ortama ait roller ve TLS/harici CA, KMS/escrow, immutable audit, şifreli off-host backup, WAL/PITR ve DR/RPO/RTO, gerçek topolojide worker recovery, gözlemlenebilirlik, retention ve legal hold kanıtları kalır. Uzak trafik, public ingestion ve production deploy ayrı kapılara tabidir. [Phase 5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)
