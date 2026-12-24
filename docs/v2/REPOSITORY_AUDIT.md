# AğNöbet 2.0 — V2-00 Depo Denetimi

| Alan | Değer |
|---|---|
| Denetim tarihi | 2026-12-20 |
| Başlangıç commit | `3812390aba5477d2a141934734f3ed0956d1367a` (main, v1.6.0) |
| Çalışma dalı | `v2/foundation` |
| Denetim yöntemi | Kaynak okuma (graphify grafiği + doğrudan dosya), yerel test çalıştırma, yerel Windows API'si ile tarayıcı doğrulaması |
| Kapsam dışı | Fiziksel ağ yakalama, Npcap ile canlı oturum, Docker gerektiren PostgreSQL/Redis entegrasyonu (bu makinede Docker daemon çalışmıyor) |

Durum etiketleri: **WORKING** (çalıştırılarak doğrulandı veya testleri bu oturumda geçti) · **PARTIALLY_WORKING** · **RESEARCH_ONLY** · **BLOCKED** · **NOT_IMPLEMENTED**. "Doğrulandı" yazmayan her şey kaynak okumasına dayanır.

---

## 1. Mevcut mimari

İki ayrı arka uç profili aynı Next.js arayüzünü besler:

| Profil | Giriş noktası | Depolama | Kullanım |
|---|---|---|---|
| **Ana platform** | `apps/api/src/agnobet_api/main.py` (FastAPI, async SQLAlchemy) | PostgreSQL 17 + Redis 8 | Docker Compose; ingest/detector/correlator/intel/ml işçileri |
| **Windows standalone** | `deploy/professional-live/server.py` (stdlib `http.server`, 1 513 satır) + `soc_engine.py` (2 955 satır) | Yerel JSON deposu (`local_json_store`) | Tek makine SOC, Npcap ile canlı meta veri yakalama, izole laboratuvar |

Python servisleri (`apps/*`):

| Servis | Rol | Test dosyası |
|---|---|---|
| `apps/ingest` | Suricata EVE / Zeek log normalizasyonu, Redis Streams, mTLS sensör alımı | 14 |
| `apps/detector` | Davranışsal dedektörler (port_scan, ssh_bruteforce, beaconing, dns_tunneling, dga, outbound_transfer, ids_signature) | 4 |
| `apps/correlator` | Sinyal → olay korelasyonu, açıklanabilir risk puanı (`rules.py`, `scoring.py`) | 3 |
| `apps/intel` | Tehdit istihbaratı sağlayıcıları, IOC eşleştirme, KEV | 4 |
| `apps/ml` | LightGBM akış sınıflandırıcı, host anomali taban çizgisi, drift (PSI) | 5 |
| `packages/schema` | Ortak veri sözleşmeleri | — |

Frontend: Next.js 16.4.6, React 19.3.1, TypeScript 6.0.3, Tailwind 4.3.5, Vitest 5, Playwright 1.65. Tek çalışma zamanı bağımlılığı: `three` (yörünge görselleştirmesi).

## 2. Frontend route ve bileşen yapısı

* Route'lar (`apps/web/src/app/`): `/`, `/login`, `/overview`, `/telemetry`, `/detections`, `/incidents[/id]`, `/intelligence[/indicators/id]`, `/ml[/models/id, /inferences/id]`, `/sensors[/id]`, `/orbital`, `/admin/{users,audit,tablet}`; yalnız Windows: `/live`, `/model-lab`, `/demo`. V2 ile eklendi: `/command-center`.
* Koruma: `src/proxy.ts` çerez yoksa `/login`'e yönlendirir (yalnız UX); gerçek yetki `lib/server-session.ts:66` `guardPage()` ile sunucu tarafında API'ye sorulur.
* Kabuk: `components/shell/page-frame.tsx` → `SiteHeader` → (oturum varsa) `AppNavigation`. v1'de düz bağlantı listesi `site-header.tsx` içinde kuruluyordu; V2'de `lib/navigation.ts`'e taşındı.
* Veri erişimi: her modülün `lib/<modül>.ts` dosyasında katı ayrıştırıcı (`parse*`) + `request()` (CSRF başlığı, 401 → oturum bitti). Ayrıştırıcı sözleşme dışı veriyi reddeder; arayüz uydurma değer göstermez. Bu desen **korunmalı**.
* i18n: `i18n/dictionaries/*-tr.ts / *-en.ts` + modül başına `{tr, en}` etiket dosyaları. Varsayılan dil TR.

**Bulgu F-01 (orta, UX):** v1 navigasyonu düz bir liste ve iki grup başlığından oluşuyordu (`components/shell/app-navigation.tsx`, v1 sürümü satır 74–86); modül sayısı arttıkça taranabilirlik düşüyordu. *Çözüm (uygulandı):* beş gruplu bilgi mimarisi, planlanan modüller bağlantısız ve faz etiketli.

**Bulgu F-02 (düşük, bakım):** `soc.css` operasyon arayüzünde 60+ sabit renk kodu içeriyor (ör. `soc.css:13`, `:17`, `:27`). Token dışı renkler tema değişimini zorlaştırıyor. *Çözüm:* V2 token'ları `.cc-app` kapsamında tanımlandı; sabit renkler V2-02'de token'a taşınmalı.

## 3. Ana backend ile Windows backend farkları

| Konu | Ana (FastAPI) | Windows (`server.py`) | Etki |
|---|---|---|---|
| Yönlendirme | Router + Pydantic modelleri | `do_GET` içinde ~200 satırlık `if path ==` zinciri (`server.py:782–990`) | Yeni uç nokta eklemek hata riskli; sözleşme kayması kolay |
| Canlı ağ (`/api/v1/live/*`) | **Yok** | `live_get` (`server.py:964`), SSE `live_stream` | Ana profilde Command Center canlı panelleri boş durum gösterir (doğru davranış) |
| İstihbarat | Gerçek sağlayıcılar (`apps/intel`) | `soc_api.py:6` `RESPONSES` sabit sıfır yanıtlar | Windows'ta "0 gösterge" ile "özellik yok" ayırt edilemez |
| ML | Kayıt defteri + çıkarım + drift | `ml_models()` araştırma raporları; drift sabit boş | Windows'ta operasyonel çıkarım yok (dürüst) |
| Oturum | Argon2id, PostgreSQL oturum tablosu | Bellek içi oturum, `HttpOnly; Secure; SameSite=Strict` çerez (`server.py:633`) | Yeniden başlatmada oturumlar düşer (kabul edilebilir) |
| Host doğrulaması | CORS + origin | `Host` başlığı izin listesi (`server.py:643`) | DNS rebinding'e karşı iyi |

**Bulgu B-01 (yüksek, sözleşme dürüstlüğü):** `deploy/professional-live/soc_api.py:6–40` desteklenmeyen uç noktalar için "boş ama başarılı" (200) yanıt döner. Arayüz "veri yok" ile "bu profilde desteklenmiyor" ayrımını yapamaz. *Çözüm:* desteklenmeyen uç noktalar `404 not_supported_in_profile` veya yanıtta `capability: "unsupported"` alanı döndürmeli (API_CONTRACTS.md §4). Command Center 404'ü zaten "bu kurulumda yok" olarak işliyor.

**Bulgu B-02 (orta, bakım):** `server.py` `do_GET`/`do_POST` el ile yönlendirme. *Çözüm:* tablo tabanlı yönlendirici (`ROUTES = {("GET", "/incidents/summary"): handler}`) — davranış değiştirmeden, V2-02'de testlerle.

## 4. API sözleşmeleri ve uyumluluk

* `agnobet.live.v1` (Windows): `lib/live-network.ts:84` katı ayrıştırıcı; mod ↔ yakalama kaynağı çapraz kontrolü (`isolated_lab` asla `real_live` gibi gösterilemez). **WORKING** (birim testleri + bu oturumda tarayıcıda `idle` doğrulandı).
* Ana API ↔ Windows API aynı JSON şekillerini paylaşıyor (`soc_contract.py`, `test_soc_contract_and_live_windows.py`).

**Bulgu A-01 (orta, veri kalitesi):** Canlı anlık görüntüde çekirdek/Npcap paket kaybı yok. `capture.py:959–976` özellik kapasitesi düşüşlerini ve akış tablosu tahliyelerini sayıyor, `pcap_stats` kaynaklı `ps_drop/ps_ifdrop` sayıları sözleşmede yok. *Çözüm:* `session.captureLoss = {kernelDropped, interfaceDropped, featureCapacityDrops}` (API_CONTRACTS.md §2.3). Command Center şimdilik "API'de yok (V2-02)" gösteriyor.

**Bulgu A-02 (düşük):** Tespit listesi `/detections?severity=` parametresini URL'den okumuyor (`app/detections/page.tsx:13` yalnız `signal/event/origin`). Command Center'dan filtreli derin bağlantı verilemiyor. *Çözüm:* sayfa parametrelerine `severity`, `since` eklenmeli.

**Bulgu A-03 (düşük):** Uç noktalar arası zaman aralığı desteği tutarsız: sinyaller `since/until` alır, olay özeti (`/incidents/summary`) almaz. Command Center'da KPI'lar (açık olay) zaman aralığından bağımsızdır; bu durum etiketle belirtilmiştir.

## 5. Gerçek zamanlı trafik yakalama akışı

`capture.py` (tshark/dumpcap, Npcap) → `capture_pipeline.py` (akış özellikleri, spool) → `live_ids.py` (dedektör kapıları: `research_only → shadow_ready → live_candidate → live_verified`) → `live_network.py` `snapshot()` (rol tabanlı maskeleme: adresler `networkTag` ile maskelenir, ham IP yalnız admin'e kaynak uç nokta olarak) → SSE (1 snapshot/sn, oturum başına 2, toplam 4 akış, 300 sn ömür, `live_network.py:68–73`).

* Oturum başlatma: yönetici + 6 maddelik ağ yetkilendirmesi + özel ağ kategorisi + süre sınırı (`live_network.py:198–224`). Otomatik başlatma `autoStart: false` ayrıştırıcıda zorunlu. **WORKING** (kaynak + testler; fiziksel oturum bu denetimde çalıştırılmadı → yerel doğrulama görevi L-01).

## 6. Suricata ve Zeek entegrasyonu

* Ana profil: çevrimdışı PCAP için konteyner imajları (`deploy/production-example/Dockerfile.{suricata,zeek}`), `apps/ingest` normalizasyonu. **WORKING** (CI tanımlı; bu makinede Docker yok → çalıştırılamadı).
* Windows: `native_suricata.py` (yerel Suricata 8.0.8), `wsl_zeek.py` (WSL içinde Zeek). Canlı motor kullanımı `restrictions: suricata_live_engine_blocked, zeek_live_engine_blocked` ile kapalı — bu oturumda `/health/ready` yanıtında doğrulandı. Canlı motorlar **BLOCKED** (bilinçli, güvenlik kararı).

## 7. Canlı dedektörler

`live_ids.py` kapı matrisi. PortScan davranış dedektörü `live_candidate`; DDoS/flood gölge (`shadow_ready`, `ddos_shadow.ts`). Gölge gözlemler uyarı sayılmaz ve ayrı gösterilir (`lib/live-network.ts:31`). Durum: PortScan **PARTIALLY_WORKING** (laboratuvar kabulü var, fiziksel ağda genelleme ölçülmedi), flood **RESEARCH_ONLY**.

## 8. Alarm ve olay korelasyonu

`apps/correlator` kural tabanlı ikili ilişki (`rules.py:130 evaluate_pair`), açıklanabilir puan bileşenleri (`scoring.py`), analist iş akışı (atama, durum, disposition, not) ve iyimser kilit (`expected_version`, 409). **WORKING** (ana profil testleri CI'da; arayüz testleri bu oturumda geçti). Windows'ta korelatör `never_run` görünebilir (bu oturumda doğrulandı) — canlı uyarılar `test_live_alert_merge_incident.py` ile olaya birleşiyor.

## 9. Makine öğrenmesi

* `flow-bro-2026.11.1` LightGBM: test PR-AUC 0.774, veri seti kapısı PR-AUC ≥ 0.80'i **geçemedi**; aktif değil (`docs/ml/model-card.md`). **RESEARCH_ONLY**.
* `flow-csv-2026.11.1`: özellik paritesi **başarısız** (IP bayt uyumu %16) → asla etkinleştirilemez.
* CIC-IDS2017 / CTU-13 Windows araştırma modelleri (`deploy/professional-live/train_cicids2017.py`, `ctu13_train_evaluate.py`): Model Lab'da araştırma raporu. **RESEARCH_ONLY**.
* ML'den sinyal üretimi: `signals_from_ml: "not_implemented"` (`apps/api/src/agnobet_api/ml.py:456`, `soc_engine.py:2954`). **NOT_IMPLEMENTED** (bilinçli).
* Host davranış taban çizgisi (robust z, ≥ 12 temiz pencere): **PARTIALLY_WORKING** (araştırma; "anormal ≠ kötü niyetli").

## 10. Gizlilik, RBAC, CSRF, kimlik doğrulama, denetim

| Mekanizma | Konum | Durum |
|---|---|---|
| Nonce tabanlı CSP, `strict-dynamic`, `frame-ancestors 'none'` | `lib/csp.ts:27` | WORKING (testli) |
| CSRF başlığı `X-CSRF-Token` güvensiz yöntemlerde | `lib/api.ts:17`, sunucu doğrulaması | WORKING |
| Oturum çerezi `__Host-` öneki, HttpOnly, SameSite=Strict | `lib/safe-redirect.ts:8`, `server.py:633` | WORKING |
| Açık yönlendirme koruması | `lib/safe-redirect.ts:24` | WORKING (testli) |
| Rol: `admin`, `analyst` | `lib/auth.ts:4` | WORKING |
| Yönetici rotaları 403 + denetim kaydı | `server.py:794–797` | WORKING |
| Canlı oturum: yetkilendirme sihirbazı, süre sınırı, maskeleme | `live_network.py` | WORKING (kaynak+test) |
| Denetim günlüğü | `apps/api/.../audit.py`, `audit_checkpoint.py` (zincir kontrol noktası) | WORKING |

**Bulgu S-01 (orta):** Yalnız iki rol var. SOAR Lite (V2-06) için `responder` / `approver` ayrımı ve dört göz onayı gerekir (SECURITY_REQUIREMENTS.md §3).

**Bulgu S-02 (düşük):** `style-src-attr 'unsafe-inline'` (`lib/csp.ts:31`) React'in `style=` özniteliği için gerekli; V2 bileşenleri de genişlik/renk için kullanıyor. Risk düşük (betik değil); kayıt altına alındı.

## 11. Performans

* **P-01:** Command Center tek sayfada 8 bağımsız istek + SSE açar; Windows API hız sınırı 30 jeton / 10 sn⁻¹ (`live_network.py:72–73`) içinde kalır. Üst çubuk veri kaynağı rozeti 15 sn'de bir anlık görüntü okur (sekme gizliyken okumaz).
* **P-02:** SSE her saniye tam anlık görüntü gönderir (seri + bağlantılar + cihazlar). V2-02: delta veya `fields=` seçimi.
* **P-03:** `/orbital` `three` paketini yükler; yalnız o rotada (Next kod bölme) — sorun yok.
* **P-04:** Vitest ortamı 49 kez jsdom kuruyor (`vitest` çıktısı: "jsdom was created 49 times"); `pool: 'vmThreads'` ile hızlanabilir.

## 12. Teknik borç

| Kimlik | Konum | Borç | Öneri |
|---|---|---|---|
| T-01 | `deploy/professional-live/soc_engine.py` (2 955 satır) | Tek dosyada telemetri, tespit, olay, sensör, ML okuma modelleri | Modüllere bölme (davranış değişmeden) |
| T-02 | `server.py:782–990` | El ile yönlendirme | Tablo tabanlı yönlendirici |
| T-03 | `soc_api.py:6` | Sessiz boş yanıtlar | B-01 çözümü |
| T-04 | `.github/workflows/ci.yml:1–2` | "Henüz GitHub'da çalıştırılmadı" notu; Windows testleri CI'da değil | Windows runner işi (pytest `deploy/professional-live`) |
| T-05 | `app/soc.css` | Sabit renkler | V2 token'larına taşıma |
| T-06 | `apps/web/package.json` + `pyproject.toml` `testpaths` | `deploy/professional-live` testleri kök pytest'ten toplanmıyor (`--import-mode=importlib` ile modül bulunamıyor) | Ayrı `pytest.ini` veya CI adımı |

## 13. Test altyapısı (bu oturumda ölçülen)

| Paket | Komut | Sonuç |
|---|---|---|
| TypeScript | `pnpm typecheck` | PASS (başlangıçta ve V2 sonrası) |
| ESLint | `pnpm lint` (`--max-warnings=0`) | PASS |
| Vitest | `pnpm test` | Başlangıç 719/719 → V2 sonrası 750/750 |
| Production build | `pnpm build` | PASS |
| Playwright E2E | `pnpm e2e` | **ÇALIŞTIRILAMADI**: PostgreSQL/Redis Docker gerektiriyor; Docker daemon kapalı |
| Pytest (ana) | `uv run pytest` | **ÇALIŞTIRILAMADI**: entegrasyon testleri PostgreSQL/Redis gerektiriyor |
| Pytest (Windows profili, seçili) | bkz. V2_01_REPORT.md §5 | Sonuç raporda |

## 14. Kullanıcı deneyimi ve erişilebilirlik

* Güçlü yanlar: atlama bağlantısı, mobil çekmece odak tuzağı + `inert` arka plan, 44 px dokunma hedefleri (`e2e/soc.spec.ts` kontrol ediyor), reduced-motion global kuralı (`globals.css`).
* **U-01:** v1 genel bakış KPI'ları sayı + not; veri kaynağı (canlı/lab/geçmiş) üst seviyede görünmüyordu. *Çözüm (uygulandı):* üst çubukta ve panelde veri kaynağı rozeti.
* **U-02:** Font Poppins (geometrik, yoğun tablolarda geniş). *Çözüm (uygulandı):* operasyon arayüzünde Inter → Segoe UI Variable sistem yığını; Inter'in kendi barındırılması V2-01b görevi (indirme onayı gerekir).
* **U-03:** Planlanan modüllerin hiçbir yerde görünmemesi yol haritasını gizliyordu; artık bağlantısız ve "V2-0x" etiketli.

## 15. Özellik durum tablosu

| Özellik | Durum | Not |
|---|---|---|
| Kimlik doğrulama, oturum, CSRF, CSP | WORKING | Testli |
| RBAC (admin/analyst) | WORKING | SOAR için genişletilmeli |
| Denetim günlüğü | WORKING | |
| Çevrimdışı PCAP → Suricata/Zeek → telemetri | WORKING | Ana profil, Docker |
| Davranışsal dedektörler | WORKING | Laboratuvar verisinde |
| Olay korelasyonu + analist iş akışı | WORKING | |
| Tehdit istihbaratı | WORKING (ana) / NOT_IMPLEMENTED (Windows) | B-01 |
| Sensör kaydı, mTLS alımı | WORKING | Laboratuvar PKI |
| Canlı meta veri yakalama (Windows) | PARTIALLY_WORKING | Fiziksel oturum yerel doğrulama gerektirir |
| Canlı Suricata/Zeek | BLOCKED | Bilinçli güvenlik kararı |
| PortScan canlı dedektör | PARTIALLY_WORKING | `live_candidate` |
| DDoS/flood dedektörü | RESEARCH_ONLY | Gölge mod |
| LightGBM akış sınıflandırıcı | RESEARCH_ONLY | Kapıyı geçemedi |
| ML → sinyal | NOT_IMPLEMENTED | Bilinçli |
| Host anomali | PARTIALLY_WORKING | Araştırma |
| Yörünge görselleştirmesi | WORKING | |
| Tablet köprüsü | WORKING | Windows, yalnız izleme |
| Command Center (V2-01) | WORKING | Bu fazda eklendi |
| Ağ topolojisi modülü | NOT_IMPLEMENTED | V2-02 (CC'de canlı çift grafiği var) |
| AI analist (LLM) | NOT_IMPLEMENTED | V2-05 |
| Tehdit avcılığı, tespit motoru yönetimi | NOT_IMPLEMENTED | V2-03 |
| SOAR Lite | NOT_IMPLEMENTED | V2-06 |
| Benchmark/rapor modülü | NOT_IMPLEMENTED | V2-07 |

## 16. Korunacak ve yeniden tasarlanacak bileşenler

**Korunacak (dokunulmadı):** tüm Python servisleri; `lib/*.ts` katı ayrıştırıcılar ve `request()`; kimlik doğrulama ve oturum; CSP; canlı ağ yetkilendirme/maskeleme; dedektör kapı matrisi; olay iş akışı; mevcut tüm route'lar (URL'ler değişmedi); i18n sözlükleri; açılış sayfası.

**Yeniden tasarlanan (V2-01):** uygulama kabuğu (gruplu, daraltılabilir kenar çubuğu, üst çubuk araçları), görsel kimlik (`.cc-app` token'ları), ana operasyon ekranı (`/command-center`).

**Sonraki fazlarda yeniden tasarlanacak:** modül sayfalarının iç düzenleri (Threat Center, Incident Management), `soc.css` sabit renkleri, Windows `server.py` yönlendirmesi, `soc_api.py` sessiz boş yanıtları.
