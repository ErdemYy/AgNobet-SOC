# AğNöbet — Final Completion / Faz 1 Raporu

**Tarih:** 2026-12-09
**Kapsam:** Tüm sistemin denetimi, gerçek eksiklerin tespiti, kapsam içi güvenli düzeltmeler ve teslim hazırlığı.
**Önceki dayanaklar:** `AGNOBET_PRODUCT_COMPLETION_TRACKER_TR.md`, `AGNOBET_HIGH_PORTSCAN_LIVE_LAB_ACCEPTANCE_TR.md`, `AGNOBET_PORTSCAN_LAB_FINAL_ACCEPTANCE_TR.md`, `AGNOBET_MODEL_LAB_MEMORY_ACCEPTANCE_TR.md`, `AGNOBET_SOC_VISUAL_AND_FONT_ACCEPTANCE_TR.md`, `V1_AGNOBET_CLAUDE_FULL_COMPLETION_TR.md`.

## 0. Kısa sonuç

- Kaynak kodu bugün **sağlam**:
  - Windows çalışma ortamı: **197/197** pytest.
  - Monorepo birim testleri: **688** geçti, **1** atlandı.
  - Vitest: **621/621**.
  - `tsc` ve ESLint temiz.
  - Windows modunda offline production build: **PASS**.
- Denetimde **4 gerçek hata** bulundu ve düzeltildi. Biri teslimi doğrudan bozuyordu: `build.py` mevcut kaynaktan paket üretseydi, paketlenen sunucu açılışta `ModuleNotFoundError` ile çökerdi.
- Projenin bitmesine engel olan şey **yeni özellik eksikliği değil**. Engeller teslim süreciyle ilgili:
  1. Teslim edilebilir paketin güncel kaynaktan yeniden üretilip temiz çıkarımla kabul edilmesi.
  2. Ürün kodunun (özellikle `deploy/professional-live/`) git'e alınması.
- Bu iki adım kullanıcı onayı gerektirdiği için bu fazda **yapılmadı** (görev: ZIP üretme, commit yapma).

## 1. Güvenlik ve ortam sınırları (uyuldu)

| Sınır | Durum |
|---|---|
| Fiziksel Wi-Fi yakalaması | Yapılmadı |
| Aktif tarama, DDoS/flood, saldırı üretimi | Yapılmadı |
| Loopback PortScan laboratuvarı | Yeniden çalıştırılmadı (önceki Medium/High kanıtı korundu) |
| AFET360, `C:\Proje\S` ve diğer süreçler | Dokunulmadı, hiçbir kullanıcı süreci kapatılmadı |
| Docker/WSL | Başlatılmadı |
| RAM güvenlik kapıları (`HOST_RESERVE` 2 GiB, `COMMIT_RESERVE` 1 GiB, `MEMORY_MIB` 256) | Değiştirilmedi |
| Mevcut ZIP'ler, model dosyaları, test paketleri, `.next*` dizinleri | Korundu |
| Yeni Windows ZIP | Üretilmedi |
| Git commit / push | Yapılmadı |
| Demo verisi | Üretilmedi |

Bellek, build öncesinde ölçüldü: 4.002 MiB boş RAM, 3.169 MiB boş commit. Build Node heap'i 1.536 MiB ile sınırlandı. Build ayrı bir dizine yazıldı: `.next-phase5c-f1c0f1a00001`. Var olan build dizinlerine dokunulmadı.

## 2. Mimari (doğrulanan)

| Katman | Bileşen | Not |
|---|---|---|
| Teslim ürünü: Windows standalone | `deploy/professional-live/` | `launch.py` → `server.py` (ThreadingHTTPServer, 127.0.0.1) → `soc_engine.py` (kalıcı yerel SOC deposu) + `live_ids.py` / `live_alerts.py` (canlı IDS ve alarm motoru) + `capture.py` (dumpcap, 128 B başlık) + `model_runtime.py` / `model_worker.py` (Job Object ile sınırlı model işçisi) + `showcase.py` (PCAP replay) |
| Frontend | `apps/web` (Next.js 16, standalone) | `NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1` ile Windows modu. Tarayıcı yalnız web origin'ine konuşur; `/api/*` arka uca yönlendirilir. |
| Paketleme | `deploy/professional-live/build.py` | Gömülü Python 3.12 + Node; dosya bazlı SHA-256 manifest; `virtual_lab.py` bilinçli olarak dışarıda. |
| Tam yığın (Docker/Linux) | `apps/api`, `ingest`, `detector`, `correlator`, `intel`, `ml` | PostgreSQL + Redis + gerçek Suricata/Zeek konteynerleri. Teslim paketinin parçası değil; birim testleri geçiyor, canlı motorlar BLOCKED. |

Kaynak ayrımı sözleşmesi:

| Kaynak etiketi | Anlamı |
|---|---|
| `live` | Fiziksel bağdaştırıcı |
| `lab_live` | İzole sanal lab, Npcap loopback `127.77.0.0/24`. Fiziksel ağ değil. |
| `offline_replay` | PCAP replay |
| `lab_simulation` / `derived` | Doğrulanmış offline Suricata/Zeek koşuları |

- Arka uç (`server.py`: `source ∈ {live, lab_live, offline_replay}`) ve frontend (`ALERT_ORIGINS`, `SIGNAL_ORIGINS`) aynı listeyi kullanıyor.
- TR ve EN sözlüklerinde her kaynak etiketi eşit sayıda tanımlı.

## 3. Modül bazlı gerçek çalışma durumu

Sınıflar:

| Sınıf | Anlamı |
|---|---|
| VERIFIED WORKING | Kod + otomatik test + önceki kabul kanıtı var |
| PARTIALLY WORKING | Çalışan kısım doğrulandı ama bir kısmı eksik veya kapalı |
| RESEARCH / SHADOW | Yalnız offline veya gölge mod; canlı alarm üretmez |
| BLOCKED | Dış koşul veya izin gerekiyor |
| NOT IMPLEMENTED | Kod yok |

| # | Modül | Sınıf | Kanıt (kod + test) |
|---|---|---|---|
| 1 | Login, kimlik doğrulama, oturum, RBAC | **VERIFIED WORKING** | `server.py` oturum, CSRF, Origin, Host kontrolleri. `test_http_server_soc_endpoints_rbac_csrf_and_workflows`: oturumsuz 401, yanlış CSRF 403, analyst → `/admin/*` 403 ve denetim kaydı. Vitest `auth`, `server-session`, `safe-redirect`. |
| 2 | Overview / Dashboard | **VERIFIED WORKING** | `overview-view.tsx` Windows dalı gerçek `soc_engine` sayaçlarını okur. Vitest geçti. |
| 3 | Live Network | **PARTIALLY WORKING** | Pasif yakalama, onay kaydı, sanal lab ve IDS sekmeleri (Canlı / Sanal lab / Offline replay) doğrulandı (`test_live_measurement`, `test_virtual_lab*`, `live-alerts.test.tsx`). Fiziksel ağda otomatik alarm bilinçli olarak kapalı. Fiziksel yakalama bugün yeniden çalıştırılmadı; önceki 15 dk ve 30 dk benign kanıtı korundu. |
| 4 | Telemetry | **VERIFIED WORKING** | Doğrulanmış offline Suricata 8.0.8 ve Zeek 9.0.1 koşuları: 861 olay. HTTP testi `total_events ≥ 800`. Olay detayında SHA-256 var. |
| 5 | Detections | **VERIFIED WORKING** | 6 davranışsal dedektör + Suricata imzası (`_run_detectors`). Sinyal detayı ve dedektör kataloğu var. HTTP testi `total ≥ 6`. |
| 6 | Incidents / Incident Details | **VERIFIED WORKING** | Korelasyon; atama, durum geçişi, disposition ve önem (severity) işlemleri; optimistic locking (409); idempotent not; zaman çizelgesi. `test_closed_incident_integrity`, `test_live_alert_merge_incident`. |
| 7 | Evidence / kanıt zinciri | **VERIFIED WORKING** | Zincir `pcap → sensor → observation → signal → incident`. Lab için: `virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident`. `test_evidence_integrity`, `test_source_integrity`. |
| 8 | Sensors | **VERIFIED WORKING** (offline envanter) | 2 offline sensör. Admin kaydı ve PATCH atomik (`test_sensor_patch_consistency`). Uzak mTLS sensör işlemleri yalnız tam yığında; Windows'ta gizli ve dürüst notla belirtiliyor. |
| 9 | Admin / Settings | **VERIFIED WORKING** (kullanıcılar) | Kullanıcı oluşturma/güncelleme, parola sıfırlama, oturum iptali. Ayrı bir "Ayarlar" ekranı yok; teslim için zorunlu değil. |
| 10 | Audit Logs | **VERIFIED WORKING** | Kalıcı `audit-log.json`. `/admin/audit` filtreleri çalışıyor. Reddedilen admin erişimi kaydediliyor. |
| 11 | Orbital 3D | **VERIFIED WORKING** | Soyut topoloji (`geography: "unavailable"`), sahte coğrafya yok. `soc_engine` uçtan uca testi + `orbital.test.ts`. |
| 12 | Model Lab | **VERIFIED WORKING** (araştırma aracı olarak) | Pinlenmiş 2 UNSW-NB15 modeli (SHA-256). Replay kataloğu: `portscan`, `dos`, `ddos`, `ddos_friday_extended`. Bozuk özet reddediliyor. İşçi kurtarma testi var. Tarayıcı replay'i 2026-12-09'da PASS. |
| 13 | AI / Intelligence | **ML: RESEARCH / SHADOW** · **Tehdit istihbaratı (Windows): NOT IMPLEMENTED** | `/ml/health`: `operational_inference: disabled`, `signals_from_ml: not_implemented`. Tehdit istihbaratı beslemeleri yalnız tam yığındaki `apps/intel`'de var (birim testleri geçiyor). Windows'ta boş yanıt dönüyor; arayüz "bu profilde desteklenmiyor" diye dürüstçe yazıyor. |
| 14 | PortScan canlı dedektörü | **VERIFIED WORKING** (izole lab) | `portscan_behavior` `live_candidate`, `liveAlert: True`. Medium (60 port) ve High (100 port) gerçek paketlerle doğrulandı: sinyal → alarm → olay, ayrıca canlı birleşme. Kapsam: yalnız loopback lab. Fiziksel ağda bağımsız doğrulama yok. |
| 15 | DDoS Shadow Mode | **RESEARCH / SHADOW** | `ddos_relative_window` `shadow_ready`, `liveAlert: False`. Uzun replay: 64 gölge aday, 0 alarm, 0 olay. Otomatik canlıya geçiş yok (`live_alerts.py` yalnız `liveAlert: True` olanı kabul ediyor). |
| 16 | Botnet araştırma modeli | **RESEARCH / SHADOW** (katalogda `blocked`) | CTU-13 ağlar arası test başarısız (AUC 0,4707). Çalışma ortamına paketlenmedi. `/ml/health` metni bugün buna göre düzeltildi (bölüm 4). |
| 17 | SSH / FTP dedektörleri | **PARTIALLY WORKING** | Offline: `ssh_bruteforce` Zeek ssh.log üzerinde SOC zincirine bağlı. Canlı: `auth_abuse_rate` `shadow_ready`; bağımsız etiketli veri yok. |
| 18 | DNS / Beaconing dedektörleri | **PARTIALLY WORKING** | Offline: `beaconing`, `dns_tunneling`, `dga` SOC zincirinde. Canlı: `beacon_periodicity` ve `dns_anomaly` `shadow_ready`, alarm üretmez. |
| 19 | Suricata / Zeek entegrasyonu | **Offline: VERIFIED WORKING** · **Canlı: BLOCKED** | Offline `eve.json` ve Zeek logları pakete giriyor. Canlı motorların önünde disk kotası, guest kimliği, izolasyon ve 6 GiB RAM kapısı var. |
| 20 | Windows standalone runtime | **VERIFIED WORKING** (kaynak ağacında) | 197/197 pytest. HTTP API smoke testi gerçek sunucuyu geçici portta açıp çalıştırıyor. Bellek bütçe kapıları test ediliyor. |
| 21 | Windows paketleme / kurulum | **PARTIALLY WORKING** | Paketleme hatası bugün düzeltildi (bölüm 4). Son ZIP (`windows-claude-full-soc-20261208`) Live IDS, alarm birleştirme ve sanal lab özelliklerinden **önce** üretildi; bu özellikleri içermiyor. Güncel paket henüz üretilmedi (bu fazda yasak). |
| 22 | TR/EN, mobil, hata ve boş durumlar | **VERIFIED WORKING** | Sözlük şekil eşitliği tiplerle zorunlu. 375 px taşma düzeltmesi yapıldı (görsel kabul raporu). `/ml` Drift paneli bugüne kadar yanlışlıkla hata durumu gösteriyordu; düzeltildi. |

## 4. Bu fazda düzeltilen hatalar

| # | Hata | Etki | Düzeltme | Doğrulama |
|---|---|---|---|---|
| F1 | `build.py` sabit dosya listesinde `live_ids.py`, `live_alerts.py`, `live_measurement.py`, `live_validation.py` yoktu. `server.py` bunları içe aktarıyor. | **Teslimi bozan hata:** güncel kaynaktan üretilen paket açılışta `ModuleNotFoundError` ile çökerdi. | Liste `RUNTIME_MODULES` sabitine taşındı ve eksik 4 modül eklendi. `virtual_lab.py` aktif sonda aracı olduğu için bilinçli olarak dışarıda bırakıldı. | Yeni `test_build_runtime_modules.py`: launcher, server ve worker'ın geçişli yerel importlarını AST ile tarar ve listeyle karşılaştırır. Eski listeyle başarısız olur. |
| F2 | `deploy/professional-live` pytest, `PYTHONPATH=../professor-demo` verilmeden toplama aşamasında 2 hata veriyordu. | Testler elle ortam ayarı olmadan tekrarlanamıyordu. | `conftest.py` eklendi: `windows_budget.py`'nin bulunduğu dizini `sys.path`'e ekler. Ürün kodu değişmedi. | Düz `pytest`: 197/197. |
| F3 | Windows sunucusunda `/api/v1/ml/drift` yoktu (404). | `/ml` sayfasındaki Drift paneli "yükleme hatası" gösteriyordu. Bu yanıltıcıydı: hata yok, sadece veri yok. | `soc_api.py`'ye dürüst boş rapor eklendi: `{"items": [], "overall": "insufficient_data"}`. Frontend ayrıştırıcısıyla uyumlu; panel boş durumunu gösterir. | HTTP testine `GET /ml/drift` doğrulaması eklendi. |
| F4 | `/ml/health` sınırlama metni CTU-13 Botnet'i "çevrimdışı/gölge modda çalışır" diye listeliyordu. Oysa katalogda `blocked` ve çalışma ortamında yok. | Yanıltıcı kaynak etiketi. | TR/EN metin ayrıldı: CTU-13 yalnız offline araştırma sonucu, engelli, bu ortamda yok. | HTTP testi her iki dilde "blocked/engelli" ifadesini doğruluyor. |

Değişen dosyalar:
- `deploy/professional-live/build.py`
- `deploy/professional-live/soc_api.py`
- `deploy/professional-live/soc_engine.py` (yalnız `ml_health` metni)
- `deploy/professional-live/test_soc_engine_and_api.py`
- Yeni: `deploy/professional-live/conftest.py`
- Yeni: `deploy/professional-live/test_build_runtime_modules.py`
- Graphify grafiği güncellendi: 9.834 düğüm, 29.496 kenar.

## 5. SOC uçtan uca zincirleri

| Zincir | Kaynak | Sonuç | Kanıt |
|---|---|---|---|
| Sensör → veri → algılama → sinyal | `lab_simulation` (offline Suricata/Zeek) | **PASS** | `test_soc_engine_end_to_end_ids_to_incident_and_orbital` |
| Sensör → veri → algılama → sinyal | `lab_live` | **PASS** (2026-12-09 kanıtı korundu) | `docs/evidence/portscan-high-live/`, `portscan-merge-live/` |
| Sinyal → alarm → olay → kanıt | `lab_live` | **PASS** | `test_live_alert_merge_incident`, High canlı lab raporu |
| Olay → analist işlemi → denetim | — | **PASS** | HTTP testi: atama, CSRF, 409, not, denetim kaydı |
| Olay → Orbital ilişkileri | `lab_simulation` / `lab_live` | **PASS** | Uçtan uca test + görsel kabul raporu |
| Model Lab → offline replay → araştırma sonucu | `offline_replay` | **PASS** | `test_ddos_extended_lineage`, `test_readiness_and_showcase`, `test_worker_recovery` |
| Windows backend → API → frontend | — | **PASS** (kaynak ağacı) / **NOT RE-RUN** (paket) | API sözleşme testleri + Vitest + Windows modunda `next build`. Paketlenmiş launcher E2E'si (`acceptance.cjs`) yeni paket olmadığı için koşturulamadı. |

Kaynak ayrımı: `live`, `lab_live`, `offline_replay` ve `lab_simulation` arka uçta ve arayüzde ayrı tutuluyor. Lab alarmı bildirim üretmiyor ve canlı sayılmıyor. DDoS ve araştırma modelleri canlı alarm moduna geçemez: tek anahtar `liveAlert`, ve yalnız `portscan_behavior` için `True`.

## 6. Test sonuçları

| Kontrol | Sonuç |
|---|---|
| Backend pytest — Windows runtime (`deploy/professional-live`) | **197 / 197 PASS** (195 mevcut + 2 yeni; PYTHONPATH gerekmiyor) |
| Monorepo birim pytest (`-m "not integration and not engines and not live"`) | **688 PASS, 1 skipped**, 279 deselected (PostgreSQL/Redis/Docker gerektiren testler) |
| TypeScript `tsc --noEmit` | **PASS** |
| ESLint (`--max-warnings=0`) | **PASS** |
| Vitest | **621 / 621 PASS** (40 dosya) |
| Offline production build (Windows modu, standalone) | **PASS** (17 rota, ayrı dizin, harici istek yok) |
| API smoke (gerçek `LabServer`, geçici port) | **PASS** |
| Kaynak ayrımı / kanıt bütünlüğü | **PASS** (`test_source_integrity`, `test_evidence_integrity`) |
| RBAC / güvenlik regresyonları | **PASS** (401 / 403 / CSRF / Origin / admin denetimi) |
| Paketlenmiş launcher E2E | **NOT RE-RUN** (yeni ZIP üretmek bu fazda yasak) |
| Entegrasyon testleri (PostgreSQL / Redis / motorlar) | **BLOCKED** (Docker başlatılmadı, kaynak kısıtları korundu) |

Başarısız test kalmadı. Vitest çıktısında React `act()` uyarıları görülüyor. Bunlar hata değil ve testleri düşürmüyor; ileride temizlenebilir.

## 7. Windows paketleme hazırlığı

| Madde | Durum |
|---|---|
| `build.py` modül listesi güncel kaynakla uyumlu | **PASS** (düzeltildi ve testle kilitlendi) |
| Aktif sonda aracı (`virtual_lab.py`) pakette yok | **PASS** (testle kilitli) |
| Gömülü Python/Node, SHA-256 manifest, `.env`/anahtar filtresi | Kodda mevcut; son başarılı kullanım 2026-12-08 |
| Font lisansları pakette | **PASS** (`test_font_licenses`) |
| Windows modunda frontend build | **PASS** |
| Güncel kaynaktan yeni ZIP + temiz çıkarım + `acceptance.cjs` + 10 SOC senaryosu | **BLOCKED** (onay bekliyor; bu fazda ZIP üretimi yasaktı) |

Not: Son teslim paketi (`Agnobet-SOC-Functional-Showcase-v1.1-Windows.zip`, SHA-256 `b4d5548a…`) geçerli ve korunuyor. Ancak şunları **içermiyor**:
- Live IDS sekmeleri,
- `lab_live` alarm ve olay akışı,
- alarm birleştirme,
- bu fazın düzeltmeleri.

Teslimde bu ZIP gösterilirse, son haftanın kabul edilmiş özellikleri pakette olmayacak.

## 8. Zorunlu teslim engelleri (öncelik sırasıyla)

| Öncelik | Engel | Neden engel | Ne gerekiyor |
|---|---|---|---|
| **1** | Ürün kodu git'te değil | `deploy/professional-live/` dizininin **tamamı** git'te izlenmiyor (`??`): sunucu, SOC motoru, canlı IDS, paketleyici ve testler. Toplamda 238 değişiklik var, 186'sı izlenmeyen dosya. Teslim edilen ürünün tek kopyası çalışma dizininde. | Kullanıcı onayıyla bir checkpoint commit. Commit'ten önce sır taraması yapılmalı (`.env`, anahtar, kimlik bilgisi). |
| **2** | Güncel teslim paketi yok | Son ZIP, kabul edilmiş PortScan Medium/High, alarm birleştirme ve Live IDS özelliklerini içermiyor. | Onayla, düzeltilmiş `build.py` ile yeni ZIP üretilmeli. Ardından temiz çıkarım, `acceptance.cjs`, 10 SOC senaryosu ve işçi kurtarma testleri. Ad "final" içermemeli (`build.py` bunu zaten reddediyor). |
| **3** | Paket üzerinde tarayıcı kabulü | Görsel kabul dev sunucuda yapıldı; paketlenmiş node/server.js üzerinde yeni özellikler henüz gezilmedi. | Engel 2'den sonra paketlenmiş uygulamada TR/EN gezinti: Live (3 sekme), Detections, Incidents (`lab_live`), Orbital, Model Lab, Admin, `/ml`. |

Bunların dışında **teslimi engelleyen işlevsel eksik bulunmadı.**

## 9. Son ürün kapsamı

### A) Teslim için zorunlu (mevcut ve doğrulanmış)

- Windows'ta tek tıkla açılan yerel SOC:
  - giriş, RBAC, CSRF,
  - Overview, Telemetry, Detections, Incidents, Evidence, Sensors (offline), Admin, Audit, Orbital (soyut), TR/EN.
- Doğrulanmış offline Suricata/Zeek verisinden olay → sinyal → korelasyon → incident → kanıt → analist işlemi → denetim zinciri.
- İzole sanal labda gerçek paketlerden PortScan Medium/High canlı tespiti, alarm, olay ve birleştirme.
- Model Lab:
  - pinlenmiş modellerle offline replay,
  - DDoS Shadow Mode (alarm üretmez, açıkça gölge olarak etiketli).
- Doğru kaynak etiketleri ve dürüst "desteklenmiyor / kapalı" durumları.
- Kurulabilir Windows ZIP: engel 2 kapatıldığında.

### B) Gelecek geliştirme / araştırma (teslim için zorunlu DEĞİL)

- Fiziksel ağda PortScan'in bağımsız doğrulaması (`live_verified` kapısı).
- DDoS ve Botnet için bağımsız çok-ağlı veriyle eğitim/doğrulama ve canlı alarm (CICDDoS2019, CSE-CIC-IDS2018, CTU-13 alt kümeleri).
- SSH/FTP, DNS ve Beaconing canlı dedektörlerinin etiketli veriyle `shadow_ready` aşamasından yükseltilmesi.
- Üretim Suricata/Zeek dağıtımı (Docker/WSL, disk kotası, guest kimliği, izolasyon).
- Windows profiline tehdit istihbaratı beslemeleri (ağ erişimi ve lisans gerektirir).
- Uzak mTLS sensör filosu, 24/7 operasyon, PostgreSQL/Redis tabanlı tam yığın kurulumu.

## 10. PASS / FAIL / BLOCKED tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | Git durumu, roadmap ve kabul raporları incelendi | PASS |
| 2 | Graphify ile mimari çıkarıldı ve grafik güncellendi | PASS |
| 3 | 22 modül sınıflandırıldı (kod + test kanıtıyla) | PASS |
| 4 | Sensör → sinyal zinciri | PASS |
| 5 | Sinyal → alarm → olay → kanıt | PASS |
| 6 | Olay → analist → denetim | PASS |
| 7 | Olay → Orbital | PASS |
| 8 | Model Lab → offline replay | PASS |
| 9 | Windows backend → API → frontend (kaynak ağacı) | PASS |
| 10 | Windows backend → API → frontend (paketlenmiş) | BLOCKED (yeni ZIP onayı) |
| 11 | Backend pytest | PASS (197/197) |
| 12 | Monorepo birim pytest | PASS (688, 1 skip) |
| 13 | Vitest / tsc / ESLint | PASS |
| 14 | Offline production build | PASS |
| 15 | Kaynak ayrımı ve SOC olay bütünlüğü | PASS |
| 16 | RBAC / güvenlik regresyonları | PASS |
| 17 | Paketleme modül eksikliği (F1) | FAIL → düzeltildi → PASS |
| 18 | Pytest ortam bağımlılığı (F2) | FAIL → düzeltildi → PASS |
| 19 | `/ml` Drift yanıltıcı hata durumu (F3) | FAIL → düzeltildi → PASS |
| 20 | CTU-13 yanıltıcı etiket (F4) | FAIL → düzeltildi → PASS |
| 21 | Entegrasyon testleri (PostgreSQL / Redis / motorlar) | BLOCKED (Docker kapalı tutuldu) |
| 22 | Ürün kodu sürüm kontrolünde | BLOCKED (commit onayı) |
| 23 | Fiziksel Wi-Fi, tarama, flood, başka projeler | Dokunulmadı |

## 11. Faz 2 için somut, öncelikli görevler

1. **Checkpoint commit (onayla).**
   - Sır taraması yap (`scripts/phase5c_secret_scan.py` veya eşdeğeri).
   - `deploy/professional-live/` ve ilgili `apps/web` / `docs` değişikliklerini dal üzerinde commit et.
   - `__pycache__`, `.next*` ve büyük kanıt ikililerini `.gitignore` ile dışarıda tut.
2. **Güncel Windows paketini üret (onayla).**
   - `build.py` ile yeni ve ayrı bir klasöre üret; eski ZIP'ler korunur.
   - Temiz çıkarım, manifest SHA-256 doğrulaması, `acceptance.cjs`, 10 SOC senaryosu ve işçi kurtarma testlerini koştur.
3. **Paketlenmiş uygulamada TR/EN tarayıcı kabulü.**
   - Live (Canlı / Sanal lab / Offline replay), `lab_live` olay detayı ve kanıt zinciri, `/ml` (Drift boş durumu), Model Lab replay.
   - Ekran görüntüleri ve `pageErrors: []` kanıtı.
4. **Tek teslim belgesi.**
   - Onlarca rapordan, jüri/hoca için tek sayfalık kurulum + demo akışı + "ne çalışır / ne araştırma" tablosu çıkar.
   - Kaynak: bu rapordaki A/B kapsamı.
5. *(İsteğe bağlı, B grubu)* Vitest `act()` uyarılarını temizle; `portscan_behavior.acceptance.report` alanına lab kabul raporlarını ekle. Kapı değeri (`live_candidate`) değişmemeli.

## 12. Net sonuç

- AğNöbet'in teslim kapsamı (A grubu) **işlevsel olarak tamam ve testlerle doğrulanmış**. Bu fazda bulunan tek kritik ürün hatası, yeni paketin açılmamasına yol açacak paketleme eksikliğiydi; düzeltildi ve testle kilitlendi.
- Projenin bitmesine gerçekten engel olan yalnız üç adım kaldı:
  1. Commit.
  2. Güncel ZIP.
  3. Paket üzerinde tarayıcı kabulü.
- Üçü de kullanıcı onayı gerektiren süreç adımları. Yeni geliştirme gerektirmiyorlar.
- B grubundaki maddeler araştırma kapsamı. Teslim için tamamlanmaları gerekmiyor.
- Faz 2, yukarıdaki 1 → 2 → 3 sırasıyla başlatılabilir.
