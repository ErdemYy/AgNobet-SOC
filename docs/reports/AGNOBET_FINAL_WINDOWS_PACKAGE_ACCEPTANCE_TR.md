# AĞNÖBET — Faz 2: Nihai Windows Paketi ve Temiz Çıkarma Kabulü

Tarih: 9 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` · Kaynak commit: `a2b6f73` + aşağıda listelenen commit edilmemiş düzeltmeler.

> **Güncelleme (9 Aralık 2026, akşam):** v1.2.3'ün yerini **v1.2.4** aldı (offline replay kartındaki "Canlı aday" rozeti düzeltildi). `docs/evidence/windows-package-phase2/` artık v1.2.4 kanıtlarını içerir. Güncel durum için `docs/reports/AGNOBET_FINAL_RELEASE_CANDIDATE_TR.md` raporuna bakın; bu rapor v1.2.3 kabulünün kaydı olarak korunur.

**Sonuç:** Teslim adayı **`Agnobet-SOC-Delivery-v1.2.3-Windows.zip`**. Kaynak ağacı dışında temiz çıkarıldı ve paketin içinden çalıştırıldı. Otomatik kabul kontrollerinin tamamı geçti: 32/32 başlatıcı, 14/14 Faz 2 tarayıcı/API ve 1/1 bozuk durum kontrolü. Bu fazda üç ara paket üretildi; üçü de silinmeden **reddedildi veya yerini yenisine bıraktı** (ayrıntı §1 ve §11).

---

## 1. ZIP yolu

| Sürüm | Yol (`%LOCALAPPDATA%\AgNobet\professional-soc-live\…`) | Durum |
|---|---|---|
| **v1.2.3** | `windows-delivery-phase2d-20261209\delivery\Agnobet-SOC-Delivery-v1.2.3-Windows.zip` | **TESLİM ADAYI** |
| v1.2.2 | `windows-delivery-phase2c-20261209\delivery\Agnobet-SOC-Delivery-v1.2.2-Windows.zip` | Yerini v1.2.3'e bıraktı (`SUPERSEDED.txt`) |
| v1.2.1 | `windows-delivery-phase2b-20261209\delivery\Agnobet-SOC-Delivery-v1.2.1-Windows.zip` | Yerini v1.2.2'ye bıraktı (`SUPERSEDED.txt`) |
| v1.2 | `windows-delivery-phase2-20261209\delivery\Agnobet-SOC-Delivery-v1.2-Windows.zip` | **REDDEDİLDİ** (`REJECTED-DO-NOT-DELIVER.txt`) |

Önceki paketler (ör. `windows-claude-full-soc-20261208`) ve bu fazın ara ZIP'leri silinmedi. `build.py` ZIP dosyasını `x` kipiyle açar, bu yüzden var olan bir dosyanın üzerine yazamaz.

## 2. SHA-256

| Sürüm | SHA-256 | Bayt |
|---|---|---|
| **v1.2.3** | `a35b791460430892f88809b58e6bc7023e24fa09bd9545cd6483bf3c7fafa3a0` | 105.936.565 |
| v1.2.2 | `37786238e01f3d5a4dd58154fefef3afda79e73eee2362f2eb8d306e53648bf8` | 105.936.422 |
| v1.2.1 | `c14b6c06aa9d3b0edaa0159ce4e767e65d41f4931fa31fede050cc1d7d84603c` | 105.936.027 |
| v1.2 | `39efd61442e220543759b29c63003e67b87890601f6bcb512904792a2e29c6dd` | — |

Her ZIP'in yanında `.sha256` dosyası var; `sha256sum -c` sonucu: **OK**. Paketin içindeki `WINDOWS_LIVE_MANIFEST.json` 3.408 dosyanın her biri için SHA-256 değeri taşır. Temiz çıkarmada **0 uyumsuzluk** ve **0 listelenmemiş dosya** bulundu.

## 3. Sürüm

- Paket: **v1.2.3**. Web: `1.0.0-rc.2` (Next.js 16 standalone, dağıtım dizini `.next-phase5c-f1c0f2a00002`).
- Gömülü Python 3.12.10 (`python-3.12.10-embed-amd64.zip`, `PYTHON_SHA` ile eşleşir), Node v26.13.1 ve `node-LICENSE.txt`.
- Model ve kanıt girdileri bir önceki pakette kullanılanlarla aynı karma değerlerine sahip:
  - `live-ai-final-20261205\evaluation.json`
  - `cicids2017-evaluation.json`
  - showcase `replay-inputs`
  - `cicids2017-generalization-20261207`
- Kaynak: `a2b6f73` ve commit edilmemiş şu değişiklikler (commit/push yapılmadı):
  - `build.py`: web API kökeni koruması (`check_web_api_origin`)
  - `soc_engine.py` + `server.py`: okunamayan profil dosyasının yedeklenmesi; denetim kaydı bozulmasının hazırlık durumuna yansıtılması
  - `launch.py`: kendiliğinden durmanın nedenini stderr'e yazma
  - Testler: `test_build_runtime_modules.py`, `test_readiness_and_showcase.py`, yeni `test_launch_monitor.py`
  - Kanıt betikleri: `docs/evidence/windows-package-phase2/phase2_acceptance.cjs`, `verify_clean_install.py`

## 4. Paketlenen modüller

`app/` altında 21 Python modülü var; tümü kaynak ağacıyla **bayt bayt aynı** (`windows_budget.py`, `deploy/professor-demo`'dan alınıyor):

- **Canlı IDS zinciri:** `live_ids`, `live_alerts`, `live_measurement`, `live_validation` (Faz 1'de `RUNTIME_MODULES` listesine eklendi ve AST tabanlı geçişli import testiyle kilitlendi).
- **Diğerleri:** `soc_engine`, `soc_api`, `soc_contract`, `server`, `launch`, `capture`, `model_runtime`, `model_worker`, `model_lab`, `showcase`, `ddos_relative_window` ve diğer yardımcılar.

Pakette **olmayanlar** (doğrulandı):
- `virtual_lab.py` (aktif lab tarama aracı)
- AğNöbet'in kendi `test_*`/`conftest.py` dosyaları
- `.env`, `.pem`, `.key`, `.pyc`
- profil dosyaları (`soc-state`, `audit-log`, `live-alerts`, `model-evidence`, `launch.lock`, `qa-*`)

Pakette kalan `numpy/conftest.py` ve `scipy/conftest.py`, üçüncü taraf kütüphanelerin kendi dosyalarıdır.

Fontlar yerel olarak paketlendi: `JetBrainsMono-OFL.txt`, `Outfit-OFL.txt`, `Poppins-OFL.txt` ve `fonts-manifest.json`.

## 5. Temiz çıkarma

Kanıt dosyası: `docs/evidence/windows-package-phase2/verify-clean-install.json`.

- PowerShell `Expand-Archive`, kaynak ağacı dışında `windows-delivery-phase2d-20261209\clean-install` klasörüne çıkardı (59 s).
- Disk: 3.409 dosya = 3.408 manifest girdisi + manifestin kendisi. Uyumsuzluk 0.
- **Gizli bağımlılık yok.** Gömülü Python, `PYTHONPATH`/`PYTHONHOME` temizlenmiş ortamda `launch`, `server`, `model_worker`, `live_*`, `soc_engine`, `model_lab`, `numpy`, `lightgbm`, `scipy` modüllerini import etti. Toplam 529 modül yüklendi; **kurulum dışından gelen modül 0**, kurulum dışını gösteren `sys.path` girdisi 0.
- Web `routes-manifest.json` yeniden yazma kuralları: `/api` ve `/health` → `http://127.0.0.1:47632` (yerel Windows API).

## 6. Çalışma zamanı

Kabul testleri temiz kurulumun içinden, her biri ayrı bir `qa-*` test profiliyle ve `--no-browser` seçeneğiyle koşuldu. Kullanıcının kalıcı profiline (`%LOCALAPPDATA%\AgNobet\ProfessionalLive`) dokunulmadı.

| Kontrol | Sonuç |
|---|---|
| Başlatma | PASS: 2,28 s içinde `/health/ready` 200 `ready` (`restricted`: Suricata/Zeek canlı motorları ve üretim IDS'i engelli) |
| Kimlik doğrulama | PASS: admin girişi; yanlış parola reddedildi; oturumsuz API çağrısı 401; çıkıştan sonra oturum geçersiz |
| Kapatma | PASS: `/windows/shutdown` → başlatıcı çıkış kodu 0; çıkıştan sonra kurulum yolunda süreç kalmadı, 47631/47632 dinlemiyor |
| Yeniden başlatma | PASS: aynı test profiliyle ikinci başlatma (bozuk durum testi) ve ayrıca başlatıcı kabulünün kendi yeniden başlatmaları |
| Bozuk veri güvenliği | PASS: `soc-state.json` bozuk yazıldı → hazırlık 503 `not_ready`; doğrulanmış offline kanıt sunulmaya devam etti (861 telemetri olayı); ilk analist notu (200) dosyayı yeniden yazmadan önce bozuk orijinal `soc-state.corrupt-<zaman>.json` olarak **saklandı** |
| RAM eşikleri | Değiştirilmedi: `HOST_RESERVE` 2048 MiB, `COMMIT_RESERVE` 1024 MiB, model işçisi 256 MiB (paketten okunarak doğrulandı) |
| Kaynak etiketleri | PASS: `liveAlert` yalnız `portscan_behavior` dedektöründe; DDoS ailesi `shadow_ready`; CICIDS PortScan modeli `research_only`; CTU-13, Suricata ve Zeek `blocked` |
| Manifest | PASS (bkz. §2, §5) |

## 7. SOC ekranları (paket API'si üzerinden, TR/EN)

Faz 2 tarayıcı turunda 13 rota × TR/EN × masaüstü (1366×768) / mobil (375×812) kombinasyonuyla **52 sayfa görüntüsü** alındı:

- **Rotalar:** `/overview`, `/live`, `/telemetry`, `/detections`, `/incidents`, olay ayrıntısı, `/sensors`, `/admin/users`, `/admin/audit`, `/orbital`, `/model-lab`, `/ml`, `/intelligence`.
- **Hatalar:** JS konsol hatası **0**, sayfa hatası 0, API hatası (4xx/5xx) **0**, harici ağ isteği 0.
- **Yerleşim:** yatay taşma 0; `<html lang>` seçilen dille eşleşti.
- **Canlı IDS kaynak sekmeleri:** `CANLI 0`, `SANAL LAB 0`, `OFFLINE REPLAY 1`. Offline replay alarmı "Asla canlı sayılmaz" açıklamasıyla gösteriliyor.
- **Olay ayrıntısı ve kanıt zinciri:** PASS (`tr-incident-detail-full.png`).
- **Başlatıcı kabulü (32/32), gerçek profil verisiyle:**
  - SOC-01…08, denetim, sensörler, mobil, tablet yatay, WebGL Orbital ve gerçek uçtan uca olay akışı.
  - Gerçek veri: telemetri 861, sinyal 8, olay 8, sensör 2, denetim 9.
  - Orbital: 500 gözlem / 5 sinyal / 5 olay, 14 düğüm / 160 kenar; coğrafya `unavailable` (uydurulmadı).
- **Not:** başlatıcı kabulündeki `THREAT-offline-fixture` adımı arayüzü route-intercept fixture verisiyle çizer. Bu yalnız görüntü testidir, **gerçek veri olarak sunulmamalıdır**.
- **Boş/hata durumları:** "Henüz Shadow gözlemi yok", "Yakalama: Başlatılmadı" ve Model Lab'deki "Canlı model entegrasyonu engelli · özellik şeması uyuşmazlığı" uyarısı doğru gösteriliyor.

Ekran görüntüleri: `docs/evidence/windows-package-phase2/phase2-browser/` (57 PNG + JSON) ve `launcher-acceptance/` (11 PNG + JSON).

## 8. Model Lab / replay

- **IDS offline replay (PortScan kaydı):** 1 sinyal → 1 alarm → 1 olay; kaynak `offline_replay`, `liveCounted=false`. Sonrasında `live` alarmı **0**, `lab_live` alarmı **0**. **Fiziksel canlı alarm üretilmedi.**
- **Showcase replay (portscan/dos/ddos):** canlı alarm 0, kaynak `offline_replay`.
- **DDoS Friday genişletilmiş shadow replay:** 12 ısınma + 69 değerlendirilen pencere, 64 eşik üstü aday, maksimum skor 5,7293, 5 durum geçişi. DDoS yalnız **shadow** olarak etiketli, canlı gösterilmiyor.
- **Botnet (CTU-13):** `blocked` / offline araştırma; canlı gösterilmiyor.
- **Model Lab soğuk çıkarım:** RAM yeterliydi (kapı: ≥2304 MiB boş RAM ve ≥1280 MiB boş commit). PASS; işçi süresi 1,2 s; tepe toplam çalışma kümesi 185 MiB. Önbellekli ve önbelleksiz çıkarımlar `flow-bro`/`flow-csv` modelleriyle doğrulandı (ML-reliability).
- **PortScan Medium/High:** bu görevde **yeni aktif PortScan yapılmadı**. Önceki kanıtlar:
  - `docs/evidence/portscan-lab-final` (medium)
  - `portscan-high-live` (high)
  - `portscan-merge-live` (medium + high)

  Bu kanıtları üreten `live_ids.py`, `live_alerts.py` ve `capture.py` sürümleri, pakette ilgili modüllerle bayt bayt aynıdır. Paketteki zincir offline replay ile uçtan uca çalıştırıldı. Paketin kendisiyle canlı PortScan **test edilmedi** (bkz. §12).

## 9. Performans (v1.2.3, Faz 2 turu)

| Ölçüm | Uygulama çalışma kümesi | Sistem boş RAM / boş commit |
|---|---|---|
| Başlatma öncesi | 0 | 4.270 / 3.681 MiB |
| Başlatma (2,28 s) | 124 MiB (python 34 + node 90) | 4.056 / 3.360 MiB |
| Boşta (20 s) | 154 MiB (python 35 + node 119) | 3.637 / 3.002 MiB |
| IDS replay sonrası | 157 MiB | 3.661 / 3.030 MiB |
| Model Lab tepe | 185 MiB (python 37 + node 92 + işçi 56) | 3.654 / 3.018 MiB |
| WebGL sonrası (başlatıcı kabulü) | python 36 + node 157 + işçi 57 MiB | — |
| Çıkış sonrası | 0 | 4.253 / 3.600 MiB |

IDS replay süresi 60–360 ms (soğuk/sıcak). Temiz çıkarma 56–59 s sürdü. Disk boş alanı ~125 GiB.

## 10. Güvenlik

- **Gitleaks 8.30.0** (mevcut kopya, salt okunur, `--redact`):
  - **Git geçmişi:** 18 bulgu, hepsi yanlış pozitif. Bunlar Docker `volume_fingerprints` SHA-256 değerleri, HMAC ile maskelenmiş `dedupKey`, DB rol adları (`agnobet_api_v1`), CSRF etiketi ve denetim karması.
  - **v1.2.3 paket içeriği:** 41 bulgu (`gitleaks-package-v1.2.3-redacted.json`):
    - 36'sı `WINDOWS_LIVE_MANIFEST.json` içindeki dosya SHA-256 değerleri.
    - 5'i Next.js'in derleme sırasında ürettiği önizleme ve server-action şifreleme anahtarları (`prerender-manifest.json`, `server/preview-props.json`, `server-reference-manifest.json`). Bunlar dil seçimi server action'ı (`i18n/actions.ts`) için çalışma zamanında gereklidir ve önceki pakette de vardı. Kullanıcı veya hizmet kimlik bilgisi değillerdir.
  - **Gerçek token, parola veya API anahtarı bulunmadı**, bu nedenle paketleme durdurulmadı.
- **Kimlik bilgileri:** başlatıcı, tek seferlik admin/analist parolalarını yalnız konsola (stdout) yazar. Kanıt JSON'larında parola, oturum çerezi veya CSRF belirteci **yok** (tarandı). Faz 2 betiği başlatıcıdan yalnız stderr kaydeder.
- **Ağ:** API yalnız `127.0.0.1` üzerinde dinliyor; tarayıcı testlerinde harici istekler engellendi ve sayısı 0'dı.
- **Kapsam dışı tutulanlar:** fiziksel Wi-Fi yakalama, aktif ağ taraması, DDoS/flood ve yeni loopback PortScan yapılmadı. AFET360 veya diğer projelerin süreçlerine dokunulmadı; yalnız bu görevin başlattığı süreçler kapatıldı. Docker/WSL kullanılmadı. Global git kimliği değiştirilmedi.

## 11. Açık hatalar ve bulgular

**Bu fazda bulunan ve düzeltilenler:**

1. **v1.2 web derlemesi API'yi yanlış porta yönlendiriyordu (KRİTİK, düzeltildi).**
   - Next derlemesi `AGNOBET_API_INTERNAL_URL` olmadan yapıldığı için `/api` istekleri `127.0.0.1:8000` portuna gidiyor, tüm API çağrıları 500 dönüyordu.
   - Düzeltme: doğru kökenle yeniden derleme, ayrıca `build.py` içinde `check_web_api_origin` koruması ve testi. Koruma, hatalı derlemeyle paketlemeyi artık reddediyor (hatalı dağıtımla elle doğrulandı).
2. **Bozuk profil dosyası ilk yazmada kayboluyordu (düzeltildi, v1.2.2).**
   - Bozuk `soc-state.json` hazırlıkta 503 olarak doğru raporlanıyordu, ancak ilk analist işlemi dosyayı atomik olarak yeniden yazınca bozuk orijinal kayboluyordu.
   - Düzeltme: okunamayan `soc-state.json` veya `audit-log.json`, üzerine yazılmadan önce `*.corrupt-<zaman>.json` olarak saklanıyor. Bozuk denetim kaydı da artık hazırlıkta 503 veriyor.
   - Kilitleyen test: `test_unreadable_profile_file_is_preserved_before_overwrite` (iki parametre).
3. **Başlatıcı uygulamayı nedenini söylemeden durdurabiliyordu (düzeltildi, v1.2.3).**
   - v1.2.2 Faz 2 tarayıcı turunda tüm kontroller geçti, ama son kapatma isteğinde uygulama zaten kapanmıştı (`ECONNREFUSED`). `monitor()`, kaynak kapısı (RAM/commit/CPU) veya web sunucusunun çökmesi durumunda sessizce çıkıyordu.
   - Düzeltme: neden artık stderr'e `AgNobet durduruldu / stopped: …` olarak yazılıyor. Test: `test_launch_monitor.py`.
   - **Kök neden kanıtlanmadı:** v1.2.2'de nedeni yazdıran bir kod olmadığı için ne olduğu bilinmiyor. Tarayıcı + Chrome yükü altında kaynak kapısının devreye girmesi muhtemel bir açıklamadır. v1.2.3 turunda bu tekrarlanmadı (stderr boş, çıkış kodu 0).

**Açık kalanlar (bu fazda düzeltilmedi):**

4. **UX:** offline replay alarm kartında dedektörün kapı etiketi "Canlı aday" rozeti, "Offline replay" kaynak rozetiyle yan yana görünüyor. Kaynak doğru ve sayaçlar canlıya eklenmiyor, ancak rozet yanlış okunabilir. Öneri: kapı rozetini "Dedektör: canlı aday" biçiminde etiketlemek veya replay kartlarında gizlemek.
5. Next.js server-action anahtarları paket içinde statik. Tek kullanıcılı, yalnız loopback üzerinde çalışan kurulumda risk düşük. Yine de her paket derlemesinde anahtarların yenilendiği doğrulanmalı.
6. Suricata/Zeek canlı motorları, üretim IDS'i ve CTU-13 Botnet `blocked`. DDoS `shadow_ready`. Bunlar bilinçli kısıtlardır, hata değildir.

## 12. PASS / FAIL / BLOCKED tablosu (teslim adayı v1.2.3)

| Alan | Durum | Kanıt |
|---|---|---|
| Git/HEAD doğrulama (`a2b6f73`) | PASS | §3 |
| Gizli bilgi taraması (git + paket) | PASS (yalnız yanlış pozitif) | §10 |
| Paket oluşturma, ayrı sürüm adı, üzerine yazmama | PASS | §1 |
| SHA-256 + manifest | PASS | §2 |
| Modül listesi tutarlılığı / yasak dosya yok | PASS | §4 |
| Temiz çıkarma, gizli kaynak bağımlılığı yok | PASS | §5 |
| Başlatma / sağlık / hazırlık | PASS | §6 |
| Giriş / çıkış / oturum / 401 | PASS | §6 |
| Kapatma ve yeniden başlatma | PASS | §6 |
| Bozuk veri güvenliği (+ dosya saklama) | PASS | §6, §11-2 |
| RAM eşikleri değişmedi | PASS | §6 |
| Kaynak etiketleri / dedektör kapıları | PASS | §6, §8 |
| SOC ekranları TR/EN, 1366×768 + 375×812 | PASS | §7 |
| JS konsol / API hataları | PASS (0 / 0) | §7 |
| Olay ayrıntısı + kanıt zinciri | PASS | §7 |
| Orbital (WebGL) | PASS | §7 |
| Offline replay canlı alarm üretmiyor | PASS | §8 |
| DDoS/Botnet canlı gösterilmiyor | PASS | §8 |
| Model Lab çıkarımı (RAM kapısı içinde) | PASS | §8, §9 |
| Bellek ölçümü (başlatma/boşta/Model Lab) | PASS | §9 |
| Pytest (`deploy/professional-live`) | PASS: 202/202 | §3 |
| Paketle canlı PortScan (Medium/High) | **TEST EDİLMEDİ**: talimat gereği yeni aktif PortScan yok; önceki kanıta dayanıyor | §8 |
| Fiziksel Wi-Fi / dumpcap ile canlı yakalama | **TEST EDİLMEDİ**: kapsam dışı (talimat) | §10 |
| Suricata/Zeek canlı, CTU-13 | **BLOCKED** (ürün kapısı) | §11-6 |
| Replay kartı "Canlı aday" rozeti açıklığı | AÇIK (UX, küçük) | §11-4 |

Commit ve push yapılmadı.
