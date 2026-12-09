# AğNöbet v1.0 — Ardışık motor kabul matrisi

3 Aralık 2026 · **134 PASS, 0 FAIL, 0 SKIP**. 40 yeni sentetik koşum, 38 runner/PCAP regresyonu ve 56 Phase 4M-B regresyonu. Test seçimi açık düğüm listesi, fixture bağımlılığı izin listesi ve dış servis işaretleri kontrolüyle yapıldı. [Nihai pytest çıktısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/final-console.txt) · [Düğüm başına JSON](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/result.json) · [Vaka bazında CSV](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/acceptance-cases.csv) · [Test yürütücüsü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/run.py)

## Sentetik vakalar

SEQ-15 dışındaki satırlar `apps/ingest/tests/test_ingest_sequential.py` dosyasındadır. SEQ-15 `apps/ingest/tests/test_ingest_engines.py` dosyasındadır. Parametre dalları ve ayrı setup/call/teardown sonuçları JSON’da tam düğüm adıyla kayıtlıdır. CPU, satırın test aralıklarının toplamıdır. Working set, Python sürecinin o ana kadarki tepesidir. CPU sayaç çözünürlüğü kısa vakalarda 0,000 sn gösterebilir.

| SEQ | Test düğümü | Girdi | Beklenen | Gözlenen | Sonuç | CPU / tepe working set |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | `test_seq01_default_parallel` | Mod verilmez veya `parallel` seçilir | Paralel komut çağrılır | İki çağrı aynı CLI yoluna gitti | 1 PASS | 0,219 sn / 82,21 MiB |
| 02 | `test_seq02_explicit_sequential` | `sequential`. Ayrıca `--reuse-existing` çakışması | Kapalı adaptör kontrollü hata, çakışma CLI hatası | Çıkış 3 ve `sequential_runner_unavailable`. Çakışma çıkış 2 | 1 PASS | 0,000 sn / 82,25 MiB |
| 02 | `test_cli_delivers_with_injected_adapter` | CLI ve açıkça enjekte edilen sahte adaptör | Run ve manifest kabulü | Çıkış 0, aynı run ID ve var olan manifest | 1 PASS | 0,063 sn / 82,53 MiB |
| 03 | `test_seq03_order` | İki başarılı motor | Suricata biter ve boş süreç doğrulanır, ardından Zeek | İz `reserve → idle → suricata → idle → idle → zeek → idle → released` | 1 PASS | 0,031 sn / 82,44 MiB |
| 04 | `test_seq04_cleanup` | Suricata süreç kalıntısı | Zeek çağrısının atlanması ve süreç rezervasyonunun temizlenmesi | `engine_process_remaining`. Temizleme çağrıldı, Zeek başlamadı | 1 PASS | 0,016 sn / 82,44 MiB |
| 05 | `test_seq05_input_identity` | 100 bayt PCAP ve değiştirilmiş girdi kopyası | Aynı SHA ve yol. Mutasyon reddi | SHA eşleşti. Mutasyonda `input_changed`, tek motor | 2 PASS | 0,031 sn / 82,51 MiB |
| 06 | `test_seq06_run_scope` | Lab ve yetkili PCAP kökenleri | Ortak run, doğru scope, UTC ve kaynak SHA | İki kökende run, `lab`/`real`, kaynak SHA ve 09:00 UTC doğrulandı | 2 PASS | 0,031 sn / 82,51 MiB |
| 07 | `test_seq07_manifest` | Bir EVE ve bir Zeek NDJSON dosyası | Sıra, kimlik, dosya boyutu, SHA ve kayıt sayısı | İki manifest girdisi fiziksel dosyalar ve kayıt sayılarıyla eşleşti | 1 PASS | 0,031 sn / 82,51 MiB |
| 08 | `test_seq08_bad_output` | Eksik/bozuk/geçersiz zaman/kesik satır. Sayı, allowlist, scope, motorlar arası yazma ve şema itirazları | Her durumda fail-closed | Dokuz parametre beklenen ret kodunu verdi. Teslim yok | 9 PASS | 0,234 sn / 82,51 MiB |
| 09 | `test_seq09_timeout` | Suricata süre aşımı ve hassas adaptör içeriği | Süre aşımı, cleanup ve Zeek’in atlanması | `engine_timeout`. Lease bırakıldı, Zeek çağrılmadı | 1 PASS | 0,031 sn / 82,51 MiB |
| 10 | `test_seq10_zeek_failure` | Suricata başarılı, Zeek çıkış 1 | Normalizasyon başlamaz. İlk motor dosyası denetim için kalır | Normalizasyon çağrıları engel casusuna ulaşmadı. Suricata EVE mevcut, manifest yok | 1 PASS | 0,063 sn / 82,51 MiB |
| 11 | `test_seq11_replay` | Aynı girdiyle iki yeni run. Her dosyada iki özdeş kayıt | Domain sabit, dedup çalışır, yeni run’lar farklı ID üretir | Her motor bir gözlem ve bir duplicate. ID’ler farklı | 1 PASS | 0,031 sn / 82,51 MiB |
| 12 | `test_seq12_collision` | Sabit UUID ile ikinci run | Mevcut teslimin korunması | `run_collision`. İlk manifest baytları eşit. Rezervasyon yok | 1 PASS | 0,000 sn / 82,52 MiB |
| 13 | `test_seq13_limits` | Sahte CPU/RAM/disk rezervasyon ihlali ve 8 MiB üzeri dosya | Ön kontrolde veya çıktıda fail-closed | Üç rezervasyon motoru başlatmadı. Dosya limiti Zeek’i durdurdu | 4 PASS | 0,047 sn / 82,52 MiB |
| 14 | `test_seq14_secret` | Sahte URL/parola içeren exception, sürüm, timeout, exit ve cleanup | Dışa açık hata ve terminalde parola/URL bulunmaz | Beş dalda canary görünmedi. Manifest yok | 5 PASS | 0,063 sn / 82,52 MiB |
| 15 | `test_ingest_engines.py` | Sabit Docker argv ve mock subprocess sonuçları | Mevcut paralel runner sözleşmesi | 16 koşulda mount, seçenek, timeout/kill, sürüm ve hata regresyonu geçti | 16 PASS | 0,281 sn / 84,01 MiB |
| 16 | `test_seq16_no_live_dependencies` | `AGNOBET_REDIS_URL` içinde sentetik secret | Ayar/DB/Redis erişiminden önce ret | `sequential_environment_override`. Secret ve canlı bağımlılık çağrısı yok | 1 PASS | 0,016 sn / 82,52 MiB |
| 17 | `test_seq17_atomic` | İptal, geçici dosya çakışması, cleanup teyit hatası | Tamamlanmış manifest üretilmez | Üç durumda `handoff.json` yok. Var olan `.pending` korundu | 3 PASS | 0,047 sn / 82,53 MiB |
| 18 | `test_seq18_deterministic_evidence` | Aynı girdi ve mock çıkışlarıyla tekrar | Dosya/satır hash’i ve kaynak satırı tekrarlanır | İki run’da tüm dosya SHA ve satır pointer’ları eşit | 1 PASS | 0,109 sn / 82,53 MiB |
| Ek | `test_rejects_traversal_and_bad_pcap` | `..` ve geçersiz PCAP | Motor rezervasyonu öncesi ret | `unsafe_local_path` ve `invalid_sequential_pcap` | 1 PASS | 0,000 sn / 82,53 MiB |
| Ek | `test_rejects_link_ancestor` | Mock symlink ve Windows reparse metadata | Üst dizinde bağ/yönlendirme reddi | Her ikisi `unsafe_local_path`. Motor yok | 2 PASS | 0,031 sn / 82,53 MiB |

SEQ-16 için test sürecinin tamamında socket, subprocess ve izin dışı dosya girişimi sayaçları **0 / 0 / 0**. Ayrı dört `sys.audit` canary’si, gerçek işlem yapmadan socket, subprocess, dotenv okuma ve QA dışı yazma denemelerinin reddini doğruladı. [Guard sayaçları](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/result.json)

## Regresyon grupları ve kaynak ölçümü

| Grup | PASS | Duvar süresi sn | CPU sn | Süreç tepe working set MiB |
| --- | ---: | ---: | ---: | ---: |
| Ardışık ve CLI | 40 | 0,907 | 0,891 | 82,53 |
| Paralel runner | 16 | 0,094 | 0,094 | 84,01 |
| PCAP/PCAPNG | 22 | 0,110 | 0,156 | 84,01 |
| Suricata/Zeek parser | 20 | 0,078 | 0,094 | 84,01 |
| Detector | 14 | 0,078 | 0,063 | 84,01 |
| Korelasyon | 9 | 0,015 | 0,000 | 84,01 |
| Idempotency | 7 | 0,032 | 0,031 | 84,01 |
| 4M-B güvenlik regresyonu | 6 | 0,016 | 0,016 | 84,01 |

- Toplam pytest **3,33 sn**. Harness duvar süresi **4,72 sn**. Açılış ölçümünden kapanışa CPU **4,59 sn**. Başlangıç süresi dahil süreç sayacı **4,83 sn**.
- Tepe working set **84,01 MiB**, tepe private commit **69,13 MiB**. Host kullanılabilir RAM açılışta **4,57 GiB**, kapanışta **4,54 GiB**. QA diski son koruma kontrolünde **184,13 GiB** boş.
- Job Object geri okuması **768 MiB** süreç/job commit, **1** etkin süreç ve **%6,25** host CPU hard cap. Ön kabul **2,5 GiB** host RAM, çalışma rezervi **1,5 GiB**. Watchdog **45 sn** ve örneklemeli **128 MiB** QA denetimi. Son örnek QA ağacı **587 dosya / 40,02 MiB**, hazırlık kayıtları dahil. Ürün motoru için ölçüm sonucu beklemede.
- Native symlink oluşturan eski PCAP testi allowlist’ten çıkarıldı. Yeni iki mock koşul symlink ve reparse üst dizin kontrolünü kapsar. Dış servis isteyen gerçek motor, DB/stream, canlı API ve RC2 E2E grupları **BLOCKED**. Normalizer regresyonu arşivlenmiş metin çıktıları ve sentetik nesneler okudu. Golden PCAP yalnız koruma hash’inde okundu.
- İlk fixture-closure önkoşulu, parametrik testin `text` fixture adı izne eklenene kadar yürütmeyi durdurdu. Windows dosya stat uyuşmazlığı ilk hedefli çalışmada yakalandı ve giderildi. Son kabul, ayrı kanıt dosyalarıyla tamamlandı. [Hazırlık fixture kaydı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/prep-fixture-closure.json) · [Windows stat denemesi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/prep-windows-stat.json)
