# AğNöbet — Ürün Tamamlama ve Uçtan Uca SOC İzleme Belgesi

Son güncelleme: 9 Aralık 2026 (Final Completion / Faz 1 — ayrıntı: `docs/reports/AGNOBET_FINAL_COMPLETION_PHASE1_TR.md`)  
Önceki güncelleme: 8 Aralık 2026 (ayrıntı: `docs/reports/V1_AGNOBET_CLAUDE_FULL_COMPLETION_TR.md`; aşağıdaki bölüm 1–4 o turun kaydıdır)  
Çalışma dizini: `C:\Users\Erdem\Documents\AgNobet`

## Güncel Durum — 9 Aralık 2026 (Faz 1)

### Teslim engelleri (öncelik sırası)

| Öncelik | Engel | Durum | Sahip / Onay |
|---|---|---|---|
| 1 | `deploy/professional-live/` (Windows ürünü) git'te izlenmiyor; 238 değişiklik var, 186'sı izlenmeyen dosya | **AÇIK** | Kullanıcı onayı: sır taraması + checkpoint commit |
| 2 | Son ZIP (`windows-claude-full-soc-20261208`) Live IDS, `lab_live` alarm/olay ve birleştirme özelliklerini içermiyor | **AÇIK** | Kullanıcı onayı: düzeltilmiş `build.py` ile yeni ZIP + temiz çıkarım kabulü |
| 3 | Paketlenmiş uygulamada TR/EN tarayıcı kabulü (yeni özellikler) | **AÇIK** (2'ye bağlı) | Faz 2 |

### Modül durumu (22 modül)

| Modül | Durum |
|---|---|
| Login/RBAC, Overview, Telemetry, Detections, Incidents, Evidence, Sensors (offline), Admin kullanıcıları, Audit, Orbital, Model Lab, TR/EN/mobil | **VERIFIED WORKING** |
| PortScan canlı dedektörü | **VERIFIED WORKING** (yalnız izole loopback lab; fiziksel ağ doğrulaması B grubu) |
| Windows standalone runtime | **VERIFIED WORKING** (kaynak ağacı) |
| Live Network, SSH/FTP, DNS/Beaconing, Windows paketleme | **PARTIALLY WORKING** |
| DDoS Shadow, Botnet (CTU-13, katalogda `blocked`), ML çıkarımı | **RESEARCH / SHADOW** |
| Suricata/Zeek | Offline **VERIFIED WORKING** · Canlı **BLOCKED** |
| Tehdit istihbaratı (Windows profili) | **NOT IMPLEMENTED** (tam yığında var; arayüz durumu dürüstçe belirtiyor) |

### Bu fazda düzeltilenler

| # | Düzeltme | Test |
|---|---|---|
| F1 | `build.py`: canlı IDS modülleri (`live_ids`, `live_alerts`, `live_measurement`, `live_validation`) paket listesine eklendi. Eksikleri paketlenen sunucuyu açılışta çökertirdi. | `test_build_runtime_modules.py` |
| F2 | `conftest.py`: pytest artık `PYTHONPATH` gerektirmiyor | 197/197 |
| F3 | `/api/v1/ml/drift` Windows profilinde 404 dönüyordu; artık dürüst boş rapor dönüyor | HTTP testi |
| F4 | `/ml/health`: CTU-13 "çalışıyor" gibi listeleniyordu; artık "engelli / offline araştırma" olarak yazıyor | HTTP testi |

### Test özeti (9 Aralık)

| Kontrol | Sonuç |
|---|---|
| pytest (Windows runtime) | 197/197 |
| pytest (monorepo birim) | 688 geçti, 1 atlandı |
| Vitest | 621/621 |
| tsc, ESLint | PASS |
| Offline build | PASS |
| Paketlenmiş E2E | NOT RE-RUN (yeni ZIP yasaktı) |

---

## Kabul Durumu Özeti (İki Ayrı Kapı)

| Kabul Kapısı | Durum | Gerekçe |
| --- | --- | --- |
| **`PRODUCT_FUNCTIONAL_COMPLETION`** | **PASS (Desteklenen Ürün Kapsamı)** | Tüm temel AğNöbet SOC modülleri (Genel Bakış, Canlı Wi-Fi İzleme, Telemetri, Tespitler, Korelasyon, Olay Yönetimi ve Kanıt Zinciri, Yörünge Soyut Topolojisi, Sensörler, Kullanıcı/Denetim Yönetimi, Model Lab, PortScan + DDoS Uzun Shadow Replay) gerçek backend motorlarına entegre edildi ve yeni temiz çıkarım Windows paketinde (`windows-claude-full-soc-20261208`) **66/66 `pytest` + 581/581 Vitest + 32/32 launcher E2E + 10/10 SOC işlev senaryosu + model işçi kurtarma** testlerinden sıfır sayfa hatasıyla geçti. |
| **`PRODUCTION_IDS_READINESS`** | **BLOCKED (Dürüst Koruma)** | Gerçek canlı Docker/WSL Suricata & Zeek motorları; sert disk byte/inode kotası (`REAL_QUOTA_ACCEPTED = FALSE`), bağımsız guest kimliği, AFET360 ağ izolasyonu ve 6 GiB RAM kapısı (`RUNTIME_PILOT_ALLOWED = FALSE`, `LAB_START_ALLOWED = FALSE`) nedeniyle üretim için engelli bırakılmıştır. Canlı DDoS/Botnet otomatik alarmı için bağımsız çok-ağlı doğrulama ve ≥300 pencerelik yeni benign Wi-Fi örneklemi henüz toplanmamıştır. |

---

## 1. Tamamlanan 15 Modül Durumu

| Modül | Mevcut Gerçek İşlev | Bağlı Backend / Veri | Durum |
| --- | --- | --- | --- |
| **1. SOC Genel Bakış (`/overview`)** | Gerçek yerel telemetri, tespit, olay ve oturum sayaçlarını gösterir; TR/EN destekler. | `server.py` → `soc_engine.py` | **PASS** |
| **2. Canlı Ağ İzleme (`/live`)** | Yetkili Wi-Fi adaptöründen `dumpcap` ile pasif 128 B başlık, 16 özellikli akış çıkarımı, kapasite/kapanış sayaçları ve DDoS Shadow Mode (`minWarmupWindows: 12`, `evaluationState`). | `capture.py`, `pcap_features.py`, `ddos_relative_window.py` | **PASS** *(yeni izinsiz canlı yakalama başlatılmadı; önceki 15 dk kanıt korundu)* |
| **3. Telemetri (`/telemetry`)** | Doğrulanmış çevrimdışı Suricata 8.0.8 (`488`) + Zeek 9.0.1 (`373`) toplam **`861`** olay, filtreleme, sayfalama ve SHA-256 kanıtlı olay detayı (`/events/{id}`). | `soc_engine.py` (`data/e2e-test/runs/...` + `data/runs/...`) | **PASS** |
| **4. Tespitler (`/detections`)** | 6 davranışsal dedektör (`port_scan`, `ssh_bruteforce`, `beaconing`, `dns_tunneling`, `dga`, `outbound_transfer`) + Suricata imza uyarısı (`sid:9000001`), toplam **`8`** sinyal, detay + kanıt listesi + dedektör kataloğu. | `soc_engine.py` | **PASS** |
| **5. Olaylar ve Olay İnceleme (`/incidents`, `/incidents/[id]`)** | Korelasyon kuralları, heuristik risk skor kırılımı, **`8`** olay (`5 high`, `2 medium`, `1 low`), atama, yaşam döngüsü geçişleri, disposition, severity override, optimistic locking (`409 incident_conflict`), idempotent notlar, zaman çizelgesi, kanıt zinciri ve kalıcı disk kaydı (`soc-state.json`). | `soc_engine.py` + `server.py` | **PASS** |
| **6. Makine Öğrenmesi / Model Lab (`/model-lab`, `/ml`)** | UNSW-NB15 (`flow-bro`, `flow-csv`), CICIDS2017 PortScan (`55/71`), kısa DoS/DDoS, yeni uzun **`ddos_friday_extended`** (`12` ısınma → `69` değerlendirme → `64` gölge aday, dedektörden yeniden hesaplanan `maxScore 5.7293` (önceki kayıplı girdide `protocol_packets` eksikti → 5.6976), `0` alarm/incident, `5` geçiş kilometre taşı), `/ml/health` dürüst kısıtlamalar. | `model_lab.py`, `model_runtime.py`, `showcase.py`, `ddos_relative_window.py` | **PASS** |
| **7. Yörünge / Ağ Topolojisi (`/orbital`)** | `GET /api/v1/visualization/observations` ile **`500`** gerçek doğrulanmış gözlem, **`5`** sinyal, **`5`** olay, **`14` düğüm / `160` kenar** soyut 3D topoloji; `geography: "unavailable"`; illüstratif DEMO küresinde sahte coğrafi nokta yok (`data-hosts="0"`). | `soc_engine.py` (`visualization_observations`) | **PASS** |
| **8. Sensörler (`/sensors`, `/sensors/[id]`)** | Doğrulanmış çevrimdışı Suricata 8.0.8 (`488` gözlem) ve Zeek 9.0.1 (`373` gözlem) sensör envanteri (`mode: "offline_pcap"`, `status: "inactive"`, `connection_state: "not_measured"`), admin kayıt (`POST /admin/sensors`) ve güncelleme (`PATCH /admin/sensors/{id}`: zorunlu `expected_updated_at`, önce doğrula-sonra yaz atomik güncelleme, `409 sensor_changed` / `409 sensor_exists` / `422 invalid_hostname` / `422 invalid_network_scope`, hatada kayıt değişmez, yeniden başlatmada kalıcı). | `soc_engine.py` + `server.py` | **PASS** |
| **9. PCAP Replay (`/api/v1/windows/replay`)** | `portscan`, `dos`, `ddos` ve yeni `ddos_friday_extended` (gerçek SHA-256 doğrulama, bozuk özet reddi, 64 KiB sınırlı işçi çerçevesi). | `showcase.py` + `model_runtime.py` | **PASS** |
| **10. Suricata** | Doğrulanmış çevrimdışı Suricata 8.0.8 `eve.json` (`488` olay, `sid:9000001` dahil) SOC zincirine bağlı. Canlı Docker motoru **BLOCKED**. | `soc_engine.py` + `app/ids_runs/` | **OFFLINE PASS / LIVE BLOCKED** |
| **11. Zeek** | Doğrulanmış çevrimdışı Zeek 9.0.1 `conn.log`, `dns.log`, `http.log`, `ssh.log`, `ssl.log` (`373` olay) SOC zincirine bağlı. Canlı Docker motoru **BLOCKED**. | `soc_engine.py` + `app/ids_runs/` | **OFFLINE PASS / LIVE BLOCKED** |
| **12. Korelasyon Motoru** | `recon_to_ssh`, `recon_to_suspicious_comm`, `ssh_to_beacon`, `dns_tunnel_to_outbound`, `dga_to_beacon`, `repeated_activity` kuralları + deterministik heuristik skorlama. | `soc_engine.py` | **PASS** |
| **13. Kanıt ve Kayıt Yönetimi** | Olay kanıt zinciri (`pcap → sensor → observation → signal → incident`), SHA-256 kayıt özetleri, `model-evidence.json` + kalıcı `audit-log.json` + standart `capabilityStatus` taksonomisi (`7` durum). | `soc_engine.py` + `soc_contract.py` | **PASS** |
| **14. Kullanıcı, Rol ve Yetki Yönetimi (`/admin/users`, `/admin/audit`)** | RBAC (`admin`/`analyst`), CSRF, Origin, Host, oturum yönetimi, kullanıcı oluşturma/güncelleme/parola sıfırlama/oturum iptali ve filtrelenebilir gerçek denetim günlüğü (`/admin/audit`). | `server.py` + `soc_engine.py` | **PASS** |
| **15. Windows Uygulaması ve Başlatıcı** | Temiz çıkarım tek paket (`windows-claude-full-soc-20261208`, `Agnobet-SOC-Functional-Showcase-v1.1-Windows.zip`), `Agnobet-Professional-SOC.cmd`, yeniden başlatma kalıcılığı (`SOC-07`), sıfır harici istek, sıfır artık süreç. | `build.py`, `launch.py` | **PASS** |

---

## 2. Uçtan Uca Kabul Senaryoları (A–G)

| Senaryo | Kaynak Türü | Sonuç | Kanıt Özeti |
| --- | --- | --- | --- |
| **A. Canlı Wi-Fi → Telemetri → SOC** | `live` / `live_research_shadow` | **PASS (Pasif Keşif + Korunan 15 dk Kanıt)** | `NET-01`, `NET-06`, `NET-07`, `NET-10` PASS; yeni izinsiz fiziksel yakalama başlatılmadı (Bölüm 14). Önceki 15 dk gerçek Wi-Fi kanıtı (`46.688` paket, `169` pencere, `0` alarm) korundu. |
| **B. PortScan PCAP → AI → Kanıt → SOC** | `offline_replay` / `offline_research` | **PASS** | `REPLAY-PortScan-Windows-Matrix` PASS (`995/997` kesit akışı, bağımsız aynı-lab `55/71`, `F1 0,8730`, `FPR %0`, `alerts: 0`). |
| **C. DDoS Uzun Replay → Baseline → Shadow Adayı → Kanıt** | `offline_replay` / `offline_research` | **PASS** | `REPLAY-DDoS-Friday-Extended` PASS (`ddos_friday_extended`, girdi SHA-256 `92d8453a…`, kaynak `d3139f50…`, `12` ısınma → `69` değerlendirme → `64` gölge aday, `maxScore 5,7293`, `5` geçiş, `0` alarm/incident). |
| **D. Botnet PCAP → Araştırma Modeli** | `offline_research` | **PASS (Araştırma Kapsamı — Canlı Kapalı)** | CTU-13 araştırma modelleri korundu; çapraz-ağ `CTU-13 → 2018` başarısızlığı (`AUC 0,4707`, `FPR %48,75`) gizlenmedi ve canlı alarma bağlanmadı. |
| **E. Doğrulanmış IDS → Korelasyon → Olay → Kanıt → Analist İşlemi** | `lab_simulation` (doğrulanmış offline Suricata 8.0.8 + Zeek 9.0.1) | **PASS** | `SOC-03-real-e2e` PASS (`861` olay → `8` sinyal → `8` olay → detay/kanıt zinciri/atama/idempotent not + yeniden başlatmada kalıcılık). |
| **F. Gerçek İlişki Verisi → Yörünge → Topoloji** | `lab_simulation` (`geography: "unavailable"`) | **PASS** | `SOC-04-real-data` + `SOC-04-WebGL` PASS (`500` gözlem, `5` sinyal, `5` olay, `14` düğüm, `160` kenar; DEMO kürede `0` coğrafi nokta). |
| **G. Sensör Durumu → Sağlık ve Yönetim** | `offline_pcap` (canlı uzak sensör kapalı) | **PASS** | `SOC-sensors` + `SOC-audit` PASS (`2` çevrimdışı doğrulanmış sensör, admin `POST`/`PATCH` + `409 sensor_changed`/`sensor_exists` + `422` atomik ret + `403` analyst RBAC). |

---

## 3. Son Windows Paketi ve Doğrulama Kanıtları

Önceki tüm ZIP'ler ve klasörler (`windows-full-soc-20261207`, `windows-showcase-20261207`, `windows-rc-20261207-ddos-shadow` vb.) değiştirilmeden yeni paket ayrı klasörde üretilmiştir. Ad, üretim IDS FINAL iddiası taşımaz (`build.py --archive-name` "final" içeren adları reddeder).

- **Windows ZIP yolu:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-claude-full-soc-20261208\delivery\Agnobet-SOC-Functional-Showcase-v1.1-Windows.zip`
- **Boyut / Envanter:** `106.050.476` bayt (`3.407` dosya + `WINDOWS_LIVE_MANIFEST.json`, açılmış `288.806.551` bayt)
- **SHA-256:** `b4d5548a61e498adb03720451f9defeecc6fabfbafef4a29a22522bfd5cd06e5` (yanında `.sha256` dosyası)
- **Temiz çıkarım klasörü:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-claude-full-soc-20261208\extracted` (her dosya manifest SHA-256 ile doğrulandı)
- **Test kanıtları:**
  - `pytest` (`deploy/professional-live`): **`66/66 PASS`**
  - `tsc --noEmit` PASS, ESLint PASS, Vitest **`581/581 PASS`**
  - Temiz çıkarım launcher E2E (`acceptance.cjs`): **`32/32 PASS`**, `maxScore 5.7293`, `pageErrors: []`, `external: []`, sıfır artık süreç (`qa\windows-acceptance.json`)
  - Paketlenmiş node/server.js + backend üzerinde 10 SOC işlev senaryosu: **`10/10 PASS`** (`docs/evidence/claude-full-completion/qa-result.json`)
  - Paketlenmiş model işçi kurtarma: **PASS** (`qa\worker-recovery.json`)

---

## 4. Dış Bağımlılıklar ve Sonraki İsteğe Bağlı Adımlar

1. **Codex/Antigravity devri kapandı:** B1 (DDoS veri sözleşmesi), B2 (`sensor_patch` atomikliği) ve B3 (istemci kopması) Claude tarafından düzeltildi ve test edildi.
2. **Canlı Üretim IDS (`PRODUCTION_IDS_READINESS`):** Gerçek Docker/WSL Suricata/Zeek pilotu için sert disk kotası, guest kimliği, AFET360 izolasyonu ve 6 GiB RAM kapısı için ayrı altyapı/izin gerekir.
3. **Uzun Canlı Wi-Fi Benign Örneklemi:** Canlı DDoS alarmı değerlendirmesi için kullanıcı onaylı ≥25–30 dk (`n ≥ 300` pencere) yeni benign Wi-Fi yakalaması gerekir.

### Faz 2 — Nihai Windows paketi (9 Aralık 2026)

- Teslim adayı: `Agnobet-SOC-Delivery-v1.2.3-Windows.zip`, SHA-256 `a35b7914…fa3a0`. Temiz çıkarma + kabul: 32/32 başlatıcı, 14/14 tarayıcı/API, bozuk durum PASS; pytest 202/202.
- Ara paketler: v1.2 reddedildi (API kökeni 8000), v1.2.1 ve v1.2.2 yerini yenisine bıraktı. Hiçbiri silinmedi.
- Bu fazdaki düzeltmeler: web API kökeni koruması (`build.py`), bozuk profil dosyasının yedeklenmesi, başlatıcının durma nedenini yazması.
- Açık: replay kartındaki "Canlı aday" rozeti (UX); paketle canlı PortScan test edilmedi (talimat).
- Ayrıntı: `docs/reports/AGNOBET_FINAL_WINDOWS_PACKAGE_ACCEPTANCE_TR.md`.

### Release candidate (9 Aralık 2026, akşam)

- Nihai teslim adayı: `Agnobet-SOC-Delivery-v1.2.4-Windows.zip`, SHA-256 `71c5f946…53614`. Kabul: 32/32 başlatıcı, 14/14 tarayıcı/API, bozuk durum PASS. Testler: web 627/627, backend 202/202.
- Düzeltilen: offline replay kartındaki "Canlı aday" rozeti. İlk rozet artık kaynağı adlandırıyor; dedektör kapısı ayrı bir detay alanında.
- Ayrıntı: `docs/reports/AGNOBET_FINAL_RELEASE_CANDIDATE_TR.md`.
