# AğNöbet — Faz 4I-R: Windows v1.3.0-rc2 Son Düzeltmeler ve Kabul Raporu

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Başlangıç commit'i:** `bb55cf85f9a9027ba1d8ff8ed5d9043db2ae01e7`. HEAD ve çalışma ağacı başlangıçta doğrulandı.
- **Korunanlar:** Faz 4I raporu, rc1 paketi ve rc1 kanıtları (`docs/evidence/phase4i-windows-release/`) değiştirilmedi ve üzerine yazılmadı. rc1 ZIP'i olduğu yerde duruyor: SHA-256 `554f9212…a44f2`, 106.186.960 bayt.
- **Bu fazın kanıtları:** `docs/evidence/phase4ir-windows-rc2/`. Ev dizini yolları `<home>` olarak redakte edildi.

> Bu rapor bir dağıtım kararı vermez. Sonuçlar kullanıcı incelemesine sunulmuştur.

---

## 1. B1 / B2 / B3 durumu

| Karar | Durum | Özet |
|---|---|---|
| **B1:** Checkpoint commit | **YAPILDI** (bkz. §7) | Bütün kritik kontroller PASS olduktan sonra yalnız ilgili kod, test, rapor ve redakte kanıt commit edildi. Push yapılmadı. |
| **B2:** Açılışta otomatik ağ arayüzü keşfi kaldırıldı | **PASS** | Açılışta ve ekranlarda tshark/dumpcap süreci oluşmadı. Bu, çekirdek süreç başlatma olaylarıyla kanıtlandı (§4). |
| **B3:** Pinli detection-scenarios PCAP pakette | **PASS** | Pin ve kaynak doğrulandı. Allowlist'e tek bir kesin yol ve tam pin eklendi. Beş kaydın beşi de pakette ve hash'leri eşleşiyor (§3). |

### B2: yapılan değişiklikler

- **`deploy/professional-live/launch.py`:** açılıştaki `threading.Thread(target=server.capture.refresh).start()` kaldırıldı. Launcher artık hiçbir bağdaştırıcı sorgusu başlatmıyor.
- **`deploy/professional-live/capture.py`:** `Capture` nesnesi `dependency="not_scanned"` ile başlıyor. Bağdaştırıcı listesi boş olduğu için `start()` her arayüzü `interface_not_allowed` ile reddediyor (fail-closed).
- **Keşfin tek yolu:** yöneticinin bilinçli olarak bastığı "Bağdaştırıcıları yenile" düğmesi, yani `POST /windows/live/adapters`. Bu uç yalnız admin rolüne açık; Origin ve CSRF zorunlu.
- **Npcap read-only preflight:** yalnız kayıt defteri ve servis durumunu okuyor, bağdaştırıcı açmıyor. Değişmedi.
- **`apps/web/src/i18n/windows-live.ts`:** yeni durum metinleri eklendi.
  - TR: "Henüz taranmadı · Yenile ile tarayın"
  - EN: "Not scanned yet · use Refresh to scan"
- **`live-network.tsx`:** bağımlılık satırına test kimliği eklendi (`capture-dependency`).
- **Yeni testler:**
  - `deploy/professional-live/test_startup_discovery.py`: 5 test.
    - Bir AST testi, `launch.py` içinde keşif çağrısı olmadığını denetliyor. Bu test eski `launch.py` üzerinde başarısız oluyor.
    - Açılış GET uçları keşif tetiklemiyor.
    - RBAC ve CSRF kuralları denetleniyor.
    - Admin yenilemesi tam olarak bir keşif çağrısı yapıyor.
  - `apps/web/src/components/windows-live/live-network-discovery.test.tsx`: 3 test.
    - TR ve EN'de ilk açılışta "Henüz taranmadı" görünüyor ve hiç POST gönderilmiyor.
    - Keşif yalnız "Yenile" ile başlıyor.
- **Etkisi olmayan alanlar:** offline analiz, SOC ve Demo Studio. Demo sağlık kontrolü `live_lab()` mevcut bağdaştırıcı listesini okuyor, keşif yapmıyor.

### B3: doğrulama ve değişiklikler

- **Pin kontrolü:** `data/e2e-test/fixtures/agnobet-detection-scenarios.pcap` dosyasının gerçek SHA-256 değeri `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5`, boyutu 27.669.512 bayt. Bu değer `demo_studio.RECORDINGS` katalog pinine birebir eşit.
- **Kaynak ve lisans:** katalogda `origin=lab_simulation`, `synthetic=True`, `license=project_own`.
  - Projenin deterministik üreticisi `agnobet_detector.scenario.write_scenarios` ile geçici bir klasörde **yeniden üretildi**. Sonuç bayt bayt aynı (aynı SHA-256 ve aynı boyut).
  - Dosya gerçek ağ trafiği içermiyor, proje tarafından üretilmiş sentetik bir fixture.
- **`package_policy.py`:** `ALLOWED_PCAPS` içine yalnız `"app/fixtures/agnobet-detection-scenarios.pcap": "30fd99cb…9ed5"` eklendi. Joker karakter ya da genel `*.pcap` izni yok.
- **`build.py`:** dosya kopyalanmadan önce SHA-256 değeri politika pinine karşı doğrulanıyor. Uyuşmazlıkta build `ValueError` ile duruyor.
- **Testler (`test_package_policy.py`):**
  - Katalog ↔ allowlist pin senkronu.
  - Allowlist tam olarak 5 kesin yol içeriyor, joker yok.
  - Yeni negatif test: bozuk içerikle `pcap_pin_mismatch`, kardeş dosya ve başka dizinde aynı ad ile `pcap_not_allowlisted` bekleniyor.
- **Korunan davranışlar:**
  - Kayıtlı sonuçların hash doğrulaması değişmedi (`recorded_results: verified`).
  - CICIDS kayıtları `public_dataset` / `engines=["live_ids_replay"]` olarak kalıyor; Suricata/Zeek sonucu gibi sunulmuyor. Bu, kabul testinde ayrıca doğrulandı.
  - Suricata Rev 2 aday imzası pakette yok ve etkin değil (`candidateRulePresent: false`; N1 testi aday dizinini reddediyor).

---

## 2. rc2 paketi

| Alan | Değer |
|---|---|
| Ad | `Agnobet-SOC-Delivery-v1.3.0-rc2-Windows.zip` |
| Konum | `<home>\AgNobet-Phase4IR-20261212\build\delivery\`. Repo dışında; yanında `.sha256` dosyası var. |
| Boyut | 106.980.100 bayt (≈102,0 MiB). Açılmış hali 317.251.503 bayt. |
| Dosya sayısı | 3.449 (manifest), 3.450 (manifest dahil) |
| **SHA-256** | **`6ab14b30b8093fed655bf31d6687115792a231d7d91d7eb635b2e328ca85bae7`** |
| Hash doğrulaması | PowerShell `Get-FileHash`, `certutil` ve Python `hashlib` aynı değeri verdi; `.sha256` dosyası da eşleşiyor. |
| Paket politikası | `agnobet-package-policy-v1`: 0 ihlal, 5 pinli PCAP. |
| Build girdileri | rc1 ile aynı güvenli `build.py` yolu. Next.js 16.4.6 standalone yeni bir dizinde derlendi (`.next-phase5c-f41b20261212`). |
| Yol normalizasyonu | `relocate_standalone_paths` korundu. Build yolu pakette kalmadı. |
| rc1 | Dokunulmadı; ayrı klasörde ve ayrı adla duruyor. |

---

## 3. Beş kaydın hash sonuçları

Temiz kurulumda paketlenmiş dosyanın SHA-256 değeri, katalogdaki değer (`/api/v1/demo/catalog`) ve API'nin `integrity` alanı karşılaştırıldı (run3).

| Kayıt | Paket yolu | Boyut (bayt) | SHA-256 (katalog = paket) | integrity | Sınıf |
|---|---|---:|---|---|---|
| lab-fixture | `app/fixtures/agnobet-lab-fixture.pcap` | 3.136 | `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c` | verified | lab_fixture (sentetik) |
| **detection-scenarios** | `app/fixtures/agnobet-detection-scenarios.pcap` | 27.669.512 | `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5` | verified | lab_fixture (sentetik) |
| cicids2017-portscan | `app/showcase/portscan.pcap` | 146.412 | `6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84` | verified | public_dataset |
| cicids2017-dos | `app/showcase/dos.pcap` | 27.574 | `8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4` | verified | public_dataset |
| cicids2017-ddos | `app/showcase/ddos.pcap` | 1.224.534 | `c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974` | verified | public_dataset |

- **Demo sağlık kontrolleri:**
  - `recordings` **ok = true** (rc1'de bu kontrol eksik kayıt nedeniyle uyarı veriyordu).
  - `recorded_results` = verified.
  - suricata, zeek, memory, soc ve internet kontrolleri ok.
- **Paket kapısı (`gates.json`):** 5/5 `inPackage` ve `pinMatch`; kayıtlı sonuç pini eşleşiyor.

---

## 4. Açılışta otomatik dumpcap/tshark çalışmadığının kanıtı

**Yöntem:** örnekleme değil, olay tabanlı izleme.

- `process_watch.ps1`, çekirdeğin `Win32_ProcessStartTrace` olaylarına abone oldu. Bu olaylar milisaniyeler içinde kapanan süreçleri de yakalar.
- İzleyici launcher'dan önce başlatıldı ve kapanıştan sonra durduruldu.
- **Öz test:** izleyicinin `cmd.exe` ve `whoami.exe` başlatmalarını yakaladığı doğrulandı.
- **Pozitif kontrol:** her koşuda launcher'ın kendi `python.exe` ve `node.exe` başlatmaları görüldü. Yani izleyicinin çalıştığı kanıtlı.

| Pencere | run1 | run2 | run3 |
|---|---|---|---|
| Açılış + 5 sn bekleme | 0 tshark / 0 dumpcap | 0 / 0 | 0 / 0 (16 süreç başlangıcı izlendi) |
| Açılıştan "Yenile"ye kadar | 0 / 0 | 0 / 0 | 0 / 0 (142 süreç başlangıcı izlendi) |
| Kapsanan ekranlar | Auth, RBAC, `/health/ready`, IDS/engine/spool, demo catalog/health, offline replay, 14 rota × TR/EN × masaüstü/mobil (56 ekran), Live "Henüz taranmadı" TR/EN, Demo Studio Library/SOC/Health TR/EN | aynı | aynı |

- **Live ekranı:** `GET /windows/live` → `dependency: "not_scanned"`, `adapters: []`.
  - TR: "TShark / Npcap · Henüz taranmadı · Yenile ile tarayın"
  - EN: "TShark / Npcap · Not scanned yet · use Refresh to scan"

### Ayrı açık test: elle "Bağdaştırıcıları yenile"

Gerçek yakalama yapılmadı.

- **İstek:** yönetici düğmeye bastı, `POST /api/v1/windows/live/adapters` → HTTP 200. Süre ≈4,0 sn (run3) ve ≈6,6 sn (run2).
- **Başlayan süreçler** (her koşuda aynı yapı): backend → `tshark -D` (+ tshark'ın kendi `dumpcap … -D -Z` alt süreci), backend → `dumpcap -i <dev> -L`. Bu küme iki kez çalıştı: biri `discover()`, biri lab bağdaştırıcı kontrolü (`lab_adapter`) için.
- **Komut satırı kanıtı:** run1 ve run2'de `tshark -D` komut satırı yakalandı. Diğer süreçler komut satırı okunamadan (<1 sn içinde) kapandı. Bu durum kanıtta `<exited before lookup>` olarak açıkça işaretlendi.
- **Yenilemeden sonra:**
  - Hiçbir keşif süreci çalışmıyor (`stillRunningAfterRefresh: []`).
  - Durum `idle`, `captureSource: null`, `dependency: ready`, 2 bağdaştırıcı listelendi.
  - Profilde hiçbir PCAP/PCAPNG dosyası yok.
- **Bütün koşu boyunca:** Suricata, Zeek, WSL veya Docker süreci 0.

### Koşu geçmişi (dürüst kayıt)

- **run1:** açılış/ekran kontrollerinin 15'i PASS. Yenileme adımında Playwright `waitForResponse` 60 sn içinde yanıtı yakalayamadı.
  - Süreç günlüğüne göre keşif 16:16:16–16:16:22 arasında tamamlanmıştı.
  - Betik istek/yanıt olaylarını doğrudan kaydedecek şekilde değiştirildi.
- **run2:** yanıt 200 olarak kaydedildi. Değerlendiricimdeki bir dize işleme hatası `<exited before lookup>` işaretini bozdu ve testi yanlışlıkla FAIL saydı.
  - Ürün hatası değil.
  - Bu koşuda temiz kapanış doğrulanamadı.
- **run3:** düzeltilmiş betikle, yeni profille ve sıfırdan **18/18 PASS**. Temiz kapanış da doğrulandı.
- **Kanıt:** üç koşunun JSON'u ve süreç olay özetleri saklandı (`run1..3-acceptance.json`, `run1..3-process-starts.json`).

---

## 5. Temiz çıkarma ve SOC / Demo Studio kabulü

- **Kurulum:** `<home>\AgNobet-Phase4IR-20261212\clean-install`. Repo dışında, yeni ve boş bir klasör; `Expand-Archive` ile çıkarıldı.
- **`verify_clean_install.py`:**
  - Manifest 3.449 girdi.
  - Hash uyuşmazlığı 0, listelenmemiş dosya 0, yasaklı dosya 0, uygulama test dosyası 0.
  - API rewrite yalnız `127.0.0.1:47632`.
  - Gömülü Python 3.12.10: 539 modül; kurulum dışından modül 0, kurulum dışı `sys.path` 0.
- **Launcher:** `Agnobet-Professional-SOC.cmd --no-browser --profile <yeni>` ile hazır olma süresi 2,06 sn (run3).
- **Profiller:** her koşu yeni bir profil kullandı (`qa-4ir-run1..3`). Mevcut 50 kullanıcı profiline ve Faz 4C profiline dokunulmadı.

### run3 kontrolleri (18/18 PASS)

| Kontrol | Sonuç |
|---|---|
| Yeni profil güvenli ACL (`agnobet-secure-profile-v1`) | secure, problem yok |
| `/health/ready` | ready; Npcap `up`; uyarı yok |
| Auth: girişsiz erişim 401; giriş, çıkış ve yanlış parola | PASS |
| RBAC: analist live okuma | 200 |
| RBAC: analist refresh / start / admin users | 403 / 403 / 403 |
| RBAC: admin, CSRF olmadan refresh | 403 |
| IDS: canlı alarm üreten tek dedektör | `portscan_behavior`; DDoS/botnet `live_candidate` değil |
| Motor sağlığı | salt okuma; `auto_start=false`; Suricata/Zeek `live=blocked` (motorlar çalıştırılmadı) |
| Lab anahtarları | `LAB_LIVE_PUBLISH_ENABLED=False` / `LAB_LIVE_RUNS_ENABLED=False`; publish kararı `allowed=false` |
| Npcap preflight | PASS |
| Fiziksel yakalama yolu | Demo `physicalLive: refused`, `startEnabled: false`; N5 paket testinde reddedildi |
| B3: beş kayıt | hash ve katalog eşleşiyor; Demo health `recordings` ok |
| Offline replay (portscan) | `offline_replay`; canlı sayaçlar 0 |
| UI: 14 rota × TR/EN × masaüstü/mobil (56 ekran) | dil doğru, yatay taşma yok; sayfa hatası, API ≥400 ve harici istek 0 |
| Live "Henüz taranmadı" TR/EN; Demo Studio Library, SOC kayıtları ve Health TR/EN; hazırlık paneli | PASS, uyarı 0 |
| Yenilemeye kadar keşif yok / elle yenileme yalnız listeleme | PASS / PASS |
| Kapanış | launcher çıkış kodu 0; kurulum süreci 0; 47631/47632 dinleyen port 0; profilde PCAP 0 |
| Suricata/Zeek/WSL/Docker süreci | 0 |

- **Bellek:** boşta ≈161 MiB çalışma kümesi; kapanış sonrası 0.
- **Konsol hataları:** yalnız kapanıştan sonraki üç `ERR_CONNECTION_REFUSED`. Bunlar, sunucu kapandıktan sonra sayfanın yoklama isteklerinden geliyor; beklenen davranış.
- **Bilerek çalıştırılmadı:**
  - Demo "analyze recording": gerçek Suricata/Zeek motorlarını başlatırdı.
  - PCAP yükleme: yeni PCAP girdisi gerekirdi.
- **Ekran görüntüleri:** `docs/evidence/phase4ir-windows-rc2/screens/` (17 seçki). Kişisel veri veya cihaz adı içermiyor.

---

## 6. Test ve güvenlik taraması sonuçları

Bu fazın çıktıları yeni klasöre yazıldı; rc1 sonuçlarının üzerine yazılmadı.

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`), standart kullanıcı token'ı | **598 passed, 18 skipped, 0 failed** |
| Backend pytest, yükseltilmiş (yönetici) oturum | 597 passed, 17 skipped, **1 failed** (açıklama aşağıda) |
| Vitest (web) | **670/670**, 44 dosya |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `--max-warnings=0` | 0 hata, 0 uyarı |
| Paket politikası negatifleri | `test_package_policy.py` 56/56 (yeni B3 negatifi dahil). N1: yasaklı dosyalar, aday kural, sızan token, kişisel yol ve allowlist dışı PCAP build'i durdurdu; ZIP oluşmadı. |
| Kural bütünlüğü ve pin | N2 PASS: değiştirilmiş kural, CRLF, BOM, tek CR ve YAML → fail-closed. Canlı kural pini ve 4 Suricata profil pini eşleşiyor. |
| Güvenli profil ACL | `test_secure_profile.py` standart kullanıcıda geçti; kabulde yeni profil `secure`. |
| Npcap yanlış yapılandırma | N3 PASS: kurulu değil, eski sürüm, admin-only kapalı → BLOCKED |
| Lab anahtarları ve fiziksel yol | N4 / N5 PASS |
| Temiz çıkarma ve launcher kabulü | PASS (§5) |
| Arşiv hash doğrulaması | 3 araç aynı sonucu verdi + `.sha256` (§2) |
| Gizli bilgi / kişisel veri taraması (`phase4i_secret_scan.py`) | 3.127 metin dosyasında `.env` değerleri, token desenleri ve kişisel yol yok. Tek isabet `password_assignment`, i18n sunucu chunk'ındaki bir arayüz etiketi; rc1'deki ile aynı yanlış pozitif. |
| Kanıt klasörleri taraması | ZIP, PCAP, token, attestasyon ve kişisel işaret yok. Tek `ghp_` eşleşmesi rc1 negatif test betiğinde çalışma anında oluşturulan sahte bir test dizesi. |

**Yükseltilmiş oturumdaki tek FAIL:** `test_secure_profile.py::test_real_windows_refuses_a_foreign_owner_too`.

- Test, Windows'un ilgisiz bir SID'e ait dizin oluşturmayı reddettiğini doğruluyor.
- Bu Claude oturumu yükseltilmiş yönetici token'ıyla çalışıyor (Administrators etkin, yüksek bütünlük). Yönetici, sahipliği başka SID'e atayabildiği için test bu bağlamda geçemiyor.
- Aynı paket `runas /trustlevel:0x20000` ile standart kullanıcı token'ında (Administrators yalnız deny-only) çalıştırıldı: tüm paket 598/598 geçti, bu test dahil.
- Ürün kodu değişmedi. Bu fazın değişiklikleri `secure_profile.py` dosyasına dokunmuyor.
- Uygulamanın birinci savunma hattı ayrı bir test olan `user_sid_mismatch` ile her iki bağlamda da geçiyor. Kayıt: `pytest-backend-elevated.txt`, `pytest-backend-standard-user*.txt`.

**Kod grafiği:** `graphify update .` çalıştırıldı.

---

## 7. Checkpoint commit

- **Mesaj:** `fix(release): finalize Windows rc2 discovery and demo assets`
- **Hash:** commit, bu raporun kendisini içerdiği için hash bu dosyaya yazılamaz. Hash teslim mesajında verildi; `git log -1` ile de görülebilir.
- **İçerik:**
  - B2/B3 kodu ve testleri.
  - rc1'deki `build.py` yol normalizasyonu ve testleri.
  - Faz 4I ve Faz 4I-R raporları.
  - Redakte rc1 ve rc2 kanıtları.
- **Dışarıda bırakılanlar:** ZIP, PCAP, token, attestasyon, gerçek profiller ve `.claude/launch.json`.
- Push yapılmadı; geçmiş yeniden yazılmadı.

---

## 8. Kalan dağıtım riskleri

1. **Sürüm etiketi tutarsızlığı:** web alt bilgisi "Build 1.0.0-rc.2" gösteriyor (`apps/web/package.json`), paket adı ise v1.3.0-rc2. Bu sürümler ayrı ayrı numaralanıyor; dağıtımdan önce ürün sürümünü tek kaynağa bağlamak önerilir.
2. **Kısa ömürlü keşif süreçlerinin komut satırı:** `Win32_ProcessStartTrace` komut satırı taşımıyor. dumpcap alt süreçlerinin tam argümanları okunamadan kapandı.
   - Listeleme dışında bir şey yapmadıkları dolaylı olarak kanıtlı: durum `idle`, `captureSource` null, profilde yakalama dosyası yok, yenilemeden sonra süreç kalmıyor, kaynak kodda yalnız `-D`/`-L` çağrıları var.
   - Daha güçlü kanıt için "süreç oluşturmada komut satırı" denetim politikası (4688) gerekir. Bu bir sistem güvenlik ayarı değişikliği olduğu için bu fazda yapılmadı.
3. **Elle yenileme iki keşif turu yapıyor** (`discover` + `lab_adapter`). İşlevsel olarak doğru ama gereksiz; ileride tek tura indirilebilir.
4. **Next.js çalışma anında kurulum dizinine `route-cache` yazıyor.** rc1'den bilinen bir durum; temiz kurulumda dosya sayısı 3.450'den 3.452'ye çıkıyor. Salt okunur kurulum konumlarında sorun çıkarabilir.
5. **Gitleaks gibi ikinci bir bağımsız gizli bilgi tarayıcısı çalıştırılmadı** (araç sistemde yok). Tarama, paket politikası ve projenin kendi tarayıcısıyla yapıldı.
6. **Kabul yükseltilmiş oturumda yapıldı.** Çekirdek süreç olaylarını izlemek için yükseltilmiş token gerekiyor. Uygulamanın standart kullanıcı token'ıyla uçtan uca kabulü bu fazda yapılmadı; backend testleri standart kullanıcıda geçti.
7. **Gerçek motorlar doğrulanmadı.** Kısıt gereği Demo "analyze recording", Suricata/Zeek ve fiziksel yakalama yolları çalıştırılmadı. Bunlar yalnız durum, pin ve kayıtlı sonuç üzerinden doğrulandı.
8. **CICIDS kayıtları kamu veri setinden geliyor** (UNB CIC, atıf şartlı yeniden dağıtım). Dağıtım belgelerinde atıf metni yer almalı.

---

## Kanıt dizini (`docs/evidence/phase4ir-windows-rc2/`)

- `process_watch.ps1`, `phase4ir_acceptance.cjs`: izleyici ve kabul betiği.
- `run1..3-acceptance.json`, `run1..3-process-starts.json`: koşu kanıtları; süreç olayları yalnız izlenen ikili dosyalar ve ad bazlı sayılar olarak tutuldu.
- `build-result.json`, `verify-clean-install.json`, `gates.json`, `negative.json`, `secret-scan.json`, `Agnobet-SOC-Delivery-v1.3.0-rc2-Windows.zip.sha256`.
- `pytest-backend-elevated.txt`, `pytest-backend-standard-user.txt`, `pytest-backend-standard-user-final.txt`, `pytest-standard-user-groups.txt`.
- `screens/`: 17 ekran görüntüsü.
