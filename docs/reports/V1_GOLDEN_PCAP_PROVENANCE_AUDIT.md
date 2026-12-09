# AğNöbet — Phase 4M-P Golden PCAP kaynak denetimi

**GOLDEN PCAP SOURCE VERIFIED** · 1 Aralık 2026

Kabul girdisinin üretim kaynağı doğrulandı. Golden PCAP, AğNöbet’in deterministik korelasyon fixture yazıcısıyla yerelde oluşturulmuş sentetik bir dosyadır. Beklenen SHA-256 `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Bu hash’e sahip fiziksel bir kopya, incelenen proje konumlarında bulunmadı. Karar, kaynak kodu ve tarihsel kabul zinciri için geçerlidir. [Kabul betiği](../../scripts/v1_local_acceptance.py) · [Phase 1A raporu](V1_PHASE_1A_REPORT.md) · [RC2 test matrisi](V1_RC2_TEST_MATRIX.md)

## Üretim ve kabul zinciri

1. Korelasyon fixture yazıcısı Git geçmişine 15 Kasım 2026 tarihli `5eac14a0b48e7e391fc4928fffa772c1aeba9f80` commit’iyle girdi. Kabul sürücüsü, 28 Kasım 2026 tarihli `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7` commit’iyle kayda geçti. Phase 0 raporu 19.259 paketlik korelasyon senaryosunu kaydeder. Phase 1A raporu giriş dosyasını beklenen tam SHA-256 ve sayaçlarla ilişkilendirir. İlk fiziksel kopyanın oluşturulduğu kesin saat eldeki kayıtlarda belirlenemedi. [Phase 0 ürün denetimi](V1_PRODUCT_AUDIT.md) · [Phase 1A raporu](V1_PHASE_1A_REPORT.md)
2. `scripts/v1_local_acceptance.py` içindeki `exercise()` geçici çalışma dizininde `correlation.pcap` adını belirler ve correlator CLI’nın `scenario` alt komutunu çağırır. CLI `agnobet_correlator.scenario.write_scenario()` üzerinden sabit UTC zaman tabanı ve sıralı sentetik kayıtları yerelde PCAP baytlarına dönüştürür. Bu üretim yolunda ağdan dosya alma veya arayüz yakalama adımı bulunmaz. Kabul betiği, CLI’nın bildirdiği hash’i ve yazılan dosyanın SHA-256 değerini `FIXTURE_HASH` ile karşılaştırır. Analizden sonra çalışma kopyasının hash’i ve analiz manifestindeki hash de aynı sabitle karşılaştırılır. [Kabul sürücüsü](../../scripts/v1_local_acceptance.py) · [CLI kaydı](../../apps/correlator/pyproject.toml) · [CLI](../../apps/correlator/src/agnobet_correlator/cli.py) · [Fixture yazıcısı](../../apps/correlator/src/agnobet_correlator/scenario.py) · [PCAP serileştiricisi](../../apps/ingest/src/agnobet_ingest/fixture.py)
3. Tarihsel zincir **19.259 paket → 711 Suricata + 619 Zeek normalize kaydı → 1.330 kalıcı gözlem → 16 tespit → 3 vaka**. Kabul kökündeki 25 küçük JSON’un 20’si beklenen fixture hash’ini taşır. Bunlardan durumu `passed` olan 18’inin tamamında gözlenen altı sayaç eşleşti. Diğer iki kayıt `review_required` ve `failed`; yalnız hash eşleşmeleri kabul kanıtı sayılmadı. Phase 1A’da belgelenen iki başarılı profil ayrı run ID’lerine sahiptir. [Taşınabilir kabul JSON’u](../../data/v1-acceptance/ab851cfd7a6b.json) · [Phase 0 imaj profili kabul JSON’u](../../data/v1-acceptance/e8c95029e182.json) · [Phase 4D kabulü](V1_PHASE_4D_REPORT.md)

## Fiziksel dosya ve manifest kontrolü

| Belgelenen konum | Denetim sonucu |
| --- | --- |
| `data/v1-acceptance/v1a-<id>-*/correlation.pcap` ve aynı geçici kökte `data/runs/<run-id-hex>/input/capture.pcap` | Geçici kabul dizini kalmamış. Başarılı koşuda `TemporaryDirectory` kapsamı kapanır ve kök altında `<id>.json` kalır. Kalıcı JSON’un bulunması ve PCAP’in bulunmaması betiğin yaşam döngüsüyle uyumlu. [Kabul sürücüsü](../../scripts/v1_local_acceptance.py) |
| `data/fixtures/agnobet-correlation-scenarios.pcap` | README ve CLI’daki varsayılan yol kontrol edildi. Dosya yok. [README](../../README.md) · [CLI](../../apps/correlator/src/agnobet_correlator/cli.py) |
| `data/fixtures/`, `data/runs/`, `data/e2e-test/` içindeki belgelenmiş örnekler ve dört run manifesti | Altı adayın SHA-256 değerleri salt okunur hesaplandı. Dördü parser fixture’ın, ikisi ayrı E2E örneğinin kopyasıdır. Beklenen Golden hash’i ve kabul run ID’leri bu kalıcı run dizinlerinde bulunmadı. Paket sayıları mevcut manifestlerden alındı. [Phase 4M kanıtı](../../deploy/security-lab/acceptance-20261201.json) |
| RC2 paket kaynakları ve repo dışı QA | Paket doğrulama kodu `.pcap` ve `.pcapng` üyelerini dışlar. Phase 4D raporu PCAP’in arşiv kapsamı dışında olduğunu doğrular. Repo dışı QA, ZIP ve backup/rollback alanları açılmadı. [Paket doğrulayıcı](../../scripts/v1_local_release.py) · [Phase 4D raporu](V1_PHASE_4D_REPORT.md) |

| Örnek | SHA-256 ve kullanım |
| --- | --- |
| Golden korelasyon fixture’ı | `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` · Tarihsel 19.259 paketlik RC2 zinciri. |
| Parser fixture `data/fixtures/agnobet-lab-fixture.pcap` | `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c` · 3.136 bayt ve manifestte 36 paket. `agnobet-ingest fixture` üretir. Repo içindeki Suricata ve Zeek örnek logları bu hash’e ve `596049a4-2fd3-4173-b3c3-377437254190` run’ına aittir. [Parser arşivi](../../apps/ingest/tests/data/golden/README.md) |
| Detector E2E fixture `data/e2e-test/fixtures/agnobet-detection-scenarios.pcap` | `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5` · 27.669.512 bayt ve manifestte 35.551 paket. B modu için tasarlanan 8 MiB sınırını aşıyor. [Phase 4N hazırlık raporu](V1_PHASE_4N_EXECUTION_READINESS.md) |

## Sonraki onaylı koşum için geri getirme

Arşivlenmiş bir kopya sonradan sağlanırsa önce dosyanın SHA-256 değerini beklenen hash ile eşleştirin. Hazır kopya bulunmazsa mevcut `agnobet-correlate` giriş noktasının yalnız dosya yazan `scenario` alt komutu, ayrı onaylı çevrimdışı çalışma alanında yeniden üretim için kullanılabilir. `scenario.py`, PCAP serileştiricisi ve correlator CLI’nın Git blob’ları Phase 1A checkpoint’i, RC2 HEAD’i (`899eb486c876b1bef73df699e1fc4a7079c294c5`) ve mevcut çalışma kopyasında birebir eşleşti. Yeniden üretilen dosyaya ancak tam SHA-256 eşleşirse Golden kimliği verilir. Hash, kaynak commit’i ve üretim çıktısı aynı kanıt manifestine kaydedilir. Tam kabul betiği Docker, veri servisleri ve motor analizi kullandığından yalnız dosyayı geri getirmek için gerekli değildir. Yeni kabul sayıları ayrı yetkilendirilmiş koşumda ölçülür. [CLI ve çıktı sözleşmesi](../../apps/correlator/src/agnobet_correlator/cli.py) · [Kabul sürücüsü](../../scripts/v1_local_acceptance.py)

## Golden kopyası olmadan laboratuvar ve demo

Phase 4M’de yapılandırma, sahiplik ve fail-closed kontrolleri Golden PCAP’ten bağımsızdır. RAM kapısı açılıp altyapı kabulüne izin verildiğinde ağ ve veri ayrımı, Redis ACL, PostgreSQL lab rolleri, pasif client, normal HTTP sağlık isteği ve kaynak limitleri de dosyaya ihtiyaç duymaz. Ayrı onaylı bir fazda küçük parser fixture ve arşiv logları ayrıştırma ve kaynak bağını, kendi hash’leriyle onaylanmış sentetik kayıtlar tespit, korelasyon ve tekrar işleme sınırlarını doğrulayabilir. Kapsam dışı kanıt erişimi sentetik vaka ve lab hesapları gerektirir. RC2’nin tam zincir karşılaştırması Golden hash ile doğrulanmış girdi gerektirir. [Phase 4L tasarımı](V1_PHASE_4L_SECURITY_LAB_DESIGN.md) · [Test kartları](V1_SECURITY_LAB_TEST_CASES.md) · [Phase 4M altyapı kabulü](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md) · [Phase 4M uygulaması](V1_PHASE_4M_SECURITY_LAB_IMPLEMENTATION.md)

Akademik sunumda Golden dosyası elde değilse A bölümünde 19.259 → 1.330 → 16 → 3 zincirini **tarihsel RC2 kabulü** etiketiyle JSON ve kabul raporundan gösterin. Parser arşivini ayrı bir ayrıştırma örneği olarak sunun. B bölümünde ayrı veri alanı ve kanıt kökü ile yalnız B’de ileride ölçülecek sonuçları kullanın. Çalışma zamanı kapısı kapalıyken topoloji diyagramı ve mevcut kanıt dosyalarıyla ilerlenebilir. [Akademik demo planı](V1_ACADEMIC_DEMO_PLAN.md)

Bu denetimde aday dosyalar yalnız SHA-256 için okundu. PCAP oluşturma, yakalama, analiz veya replay yapılmadı. Phase 4M çalışma zamanı kabulü ve Phase 4N başlatılmadı.
