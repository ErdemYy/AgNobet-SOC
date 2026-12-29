# AğNöbet 2.0 · Paralel tespit ve AI geliştirme raporu

20 Aralık 2026 · PAR-001–006 · **Çevrimdışı araştırma ve denetim tamamlandı. Fiziksel saldırı ve model aktivasyonu için kabul verilmedi.**

| Revizyon | Değer |
|---|---|
| Depo | `https://github.com/ErdemYy/AgNobet-SOC.git` |
| Dal | `v2/detection-research`, ayrı çalışma ağacı |
| Başlangıç SHA | `5af8396899f480537855628c73bf5452406bc22d`. Başlangıçta temiz, uzak main aynı SHA. |
| Son kod SHA | `a1578645a6ae3ce0322035812889d881a1b20283` |
| Raporu içeren teslim commit'i | `docs(detection): publish PAR-001 through PAR-006 audit and handoff`. Tam SHA bu dosyanın ilk eklendiği commit'tir. Aşağıdaki komut dal ilerledikten sonra da teslim SHA'sını verir. |

```powershell
git log -1 --diff-filter=A --format=%H -- docs/v2/detection-research/PARALLEL_DEVELOPMENT_REPORT.md
```

Dal `origin/main` izliyor. Push, merge, upstream değişikliği ve dal geçişi yapılmadı. Git kullanıcı kimliği tanımlı olmadığından yalnız bu commit'ler için `Codex <codex@localhost.invalid>` kullanıldı. Ortak Git ayarları değiştirilmedi.

## Teknik sonuç

- **PAR-001.** [Denetim](DETECTION_ENGINE_AUDIT.md) ana motorda altı dedektörü ve Windows'ta sekiz canlı alarm adayını ayırıyor. 837 sentetik olay yedi beklenen davranış sinyali verdi. Windows eski saldırı laboratuvarında sekiz senaryo yakalanmış. Fiziksel kanıtlar normal kullanım ve yakalama yaşam döngüsüne ait. Gerçek Suricata/Zeek için izole, kapatılmış PCAP parçası kanıtı var. Fiziksel sürekli IDS kabulü yok.
- **PAR-002.** [13 sınıflı kapsam matrisi](ATTACK_COVERAGE_MATRIX.md) her sınıf için telemetriyi, yöntemi, model gereğini, gözlem sınırını, şifrelemeyi, FP riskini, kanıtı ve hedefi ayırıyor. ARP kapsanmıyor. MITM, botnet üyeliği, yanal hareket ve veri sızdırma niyeti için kesin karar verilemez.
- **PAR-003.** [Hibrit mimari](HYBRID_AI_ARCHITECTURE.md) LightGBM için eşlik ve ağlar arası başarımı önceliklendiriyor. Bro PR-AUC 0,774 ile 0,80 eşiğinin altında. CSV saldırı IP baytı uyumu %16. Botnet modelinin farklı ağdaki başarısı yetersiz. Doğrulanmamış skorlar alarm oluşturmadı.
- **PAR-004.** [Saha doğrulaması](REAL_NETWORK_VALIDATION_PLAN.md) tek adaptör, geçit ve port aynalamayı ayırıyor. UDP laboratuvarında kapasite sorunu kayıtlı. Sürücü kaybı, yön kapsamı ve uçtan uca gecikme henüz sayısal kabul almadı.
- **PAR-005.** [Benchmark](BENCHMARK_PROTOCOL.md) aynı PCAP'ın altı Zeek akışında 84/84 tanımlı özelliği eşledi. Sentetik 837 olaylık 100 grubun p50/p95 işleme süreleri 79,62/92,66 ms. Dört gölge DDoS adayı ve iki beacon penceresi bulunan eski Wi-Fi oturumunda saatlik oran paydalarını ayırdı. İç hizmetlerde yeni hedef artışını inceleyen prototip yalnız sentetik veride test edildi.
- **PAR-006.** [Entegrasyon notu](INTEGRATION_HANDOFF.md) Foundation ile durum etiketleri, ölçüm paydaları, kalite telemetrisi, model kapıları, fiziksel izin ve test bağımlılıklarını listeliyor. Üründeki çelişkiler bu dalda değiştirilmedi.

## Değişen dosyalar

Tamamı yeni dosya. Mevcut modeller, veri kümeleri, test kanıtları, çalışan dedektörler, frontend, ortak belgeler, API ve veritabanı şemaları korunmuştur.

| Yol | Teslim |
|---|---|
| `research/detection/benchmark.py` | Girdi özetleri, normalleştirme, özellik karşılaştırması, tekrar, kalite ve performans |
| `research/detection/peer_baseline.py` | Kapsamı ve geçmişi kontrol eden izole medyan/MAD prototipi |
| `research/detection/tests/test_research.py` | 24 regresyon ve negatif kontrol |
| `docs/v2/detection-research/DETECTION_ENGINE_AUDIT.md` | Kaynak ve kanıt bazlı denetim |
| `docs/v2/detection-research/ATTACK_COVERAGE_MATRIX.md` | Tehdit kapsamı |
| `docs/v2/detection-research/HYBRID_AI_ARCHITECTURE.md` | Katmanlar, yöntem seçimi ve kapılar |
| `docs/v2/detection-research/REAL_NETWORK_VALIDATION_PLAN.md` | Görünürlük ve kalite ölçüm tasarımı |
| `docs/v2/detection-research/BENCHMARK_PROTOCOL.md` | Komutlar, ölçümler ve deney tasarımı |
| `docs/v2/detection-research/PARALLEL_DEVELOPMENT_REPORT.md` | Bu rapor |
| `docs/v2/detection-research/INTEGRATION_HANDOFF.md` | Entegrasyon gereksinimleri |

## Test kaydı

| Son kapsam | Geçti | Ayrıntı |
|---|---:|---|
| Ana backend seçkisi | 236 | Dedektör, motor, ML pipeline, normalleştirme, korelasyon, intel. 48,69 sn. |
| Windows IDS seçkisi | 58 | Live IDS, dağıtık flood, 5A/5B ve doğrulama. 51,12 sn. İki test seçim dışında. |
| Windows yetki ve defter | 17 | Test adaptörü, ağ kimliği, yetki, iptal ve ölçüm toplama. 1,03 sn. 51 test seçim dışında. |
| Yeni araştırma | 24 | Küçük ve geniş sentetik tekrar, eksik/bozuk veri, sayaç farkı, zaman ve kapsam kontrolleri. 2,25 sn. |
| **Toplam** | **335** | Son seçkilerde 0 başarısız, 0 atlanan. Tüm depo testi değildir. |

Ruff check ve format kontrolü geçti. Mypy `--follow-imports=silent` ile üç yeni Python dosyasında hata bulmadı.

İlk Windows seçiminde 50 geçti, dört test eksik manifest nedeniyle hata verdi, bir test senaryo PCAP'ı bulunmadığından atlandı ve beş test seçim dışındaydı. Kardeş çalışma ağacında Git tarafından izlenmeyen, `lab_simulation/lab_fixture` olarak kayıtlı iki sentetik koşunun manifestleri, EVE ve Zeek kayıtları ile senaryo PCAP'ı salt okunur alındı. Bu çalışma ağacındaki önceden bulunmayan `data/` altında 18 yeni dosya kaynak SHA-256 değerleriyle karşılaştırıldı. Kopyalar ve çevrimdışı kurulan `.venv` commit dışındadır. Orijinaller değişmedi. Tekrarda kayıtlı CICIDS2017 testi ve önceki filtreye takılan iki test de kapsama alındı. İlk koşu toplamda ikinci kez sayılmadı.

## Kalan kapsam ve sıra

1. Gerçek motor, Docker/WSL, Redis/PostgreSQL entegrasyonu, canlı IOC sağlayıcıları, HTTP sunucu testi, Windows sentetik tarama provası, paketleme ve frontend testleri son seçkide çalıştırılmadı. Gerçek trafik, saldırı, güvenlik ayarı değişikliği veya ayrıcalıklı işlem yapılmadı. Yeni büyük veri seti indirilmedi.
2. Önce Foundation ile UDP/ICMP gölge etiketi, yerel model doğrulama etiketi ve dedektör başına saat paydasını çözün. Ardından ortak negatif korpusta motorlar arası alarm farkını ölçün. Yeni bir veri kaynağı gerekirse indirmeden önce lisans, kaynak, sıkıştırılmış/açılmış boyut, geçici depolama, RAM ve CPU gereksinimlerini raporlayın.
3. Ayrı onaydan sonra pasif, kapsamı belirli benign oturumlar ve bağımsız kayıp referansı planlanmalı. Sınıf doğrulaması için izole kayıtlar, ağ/aile dışı değerlendirme, kalibrasyon, çekimserlik ve uygulama gecikmesi eksik. Bu açıklar kapanmadan araştırma sonuçları saha başarısı olarak sunulmamalı.
