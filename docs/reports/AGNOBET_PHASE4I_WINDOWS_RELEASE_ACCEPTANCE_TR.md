# AğNöbet — Faz 4I: Windows Sürüm Paketi ve Temiz Çıkarma Kabulü

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Başlangıç commit'i:** `bb55cf85f9a9027ba1d8ff8ed5d9043db2ae01e7` (doğrulandı)
- **Paketin kaynağı:** `bb55cf8` + commit edilmemiş `build.py` düzeltmesi (§2.2) ve testleri
- **Karar:** **PASS: sürüm adayı `v1.3.0-rc1`.** Dağıtım onayı kullanıcı incelemesine bağlı (§10).

**Bu fazda yapılmayanlar:**
- Fiziksel Wi-Fi yakalama, yeni PCAP, PortScan ya da saldırı trafiği yok.
- Suricata/Zeek ile analiz, WSL ve Docker çalıştırılmadı.
- BitLocker ve Npcap ayarları, mevcut 50 profil, Faz 4C kabul profili, USB Demo Kit, AFET360 ve diğer projeler değiştirilmedi.
- Commit ve push yapılmadı. `.claude/launch.json` korundu.

> **Sınırla ilgili not (lütfen inceleyin):** Paketteki başlatıcı her açılışta arka planda ağ arayüzü listesini yeniliyor (`launch.py` → `capture.refresh()`). Bu işlem `tshark -D` ve `dumpcap … -D` / `dumpcap -i <aygıt> -L` çağırıyor. Bu komutlar yalnız arayüz adlarını ve bağlantı katmanı türlerini listeler; **paket yakalamaz, dosya yazmaz.** Kabul için uygulamayı üç kez başlattım, her açılışta bu keşif çalıştı. "dumpcap yok" sınırını kelimesi kelimesine okursak, bu bir sapmadır. Ayrıntı ve öneri: §5.4 ve §9-B2.

---

## 1. Dağıtım paketi

| Alan | Değer |
|---|---|
| **Dosya adı** | `Agnobet-SOC-Delivery-v1.3.0-rc1-Windows.zip` |
| **Sürüm** | Paket **v1.3.0-rc1**. Web `1.0.0-rc.2` (Next.js 16.4.6, standalone, dağıtım dizini `.next-phase5c-f41a20261212`). Gömülü Python 3.12.10, Node v26.13.1. |
| **Konum** | `%USERPROFILE%\AgNobet-Phase4I-20261212\attempt1\delivery\`, yanında `.sha256` dosyası |
| **Önceki aday** | v1.2.4 (`a35b…` serisi, 9 Aralık). Silinmedi, değiştirilmedi. |

Ad `final` içermiyor; `build.py` bunu zaten reddediyor. ZIP `x` kipinde yazıldığı için var olan bir dosyanın üzerine yazılamaz.

**Girdiler** (hepsi önceden doğrulanmış ve v1.2.4 ile aynı hash'te):

| Girdi | Doğrulama |
|---|---|
| `python-3.12.10-embed-amd64.zip` | `PYTHON_SHA` = `4acbed6d…` ✔ |
| `node.exe` (sistem, v26.13.1 x64) ve `node-LICENSE.txt` | v1.2.4 paketindeki dosyalarla aynı ✔ |
| `evaluation.json`, `cicids2017-evaluation.json`, showcase `replay-inputs`, `portscan-research.*` | v1.2.4 paketindeki kopyalarla aynı hash ✔ |
| `.venv` paketleri | lightgbm 4.7.0, numpy 2.5.4, scipy 1.18.1, narwhals 2.28.0 (`build.py` pinleri) ✔ |
| Araçlar | pnpm 12.6.0 (`packageManager` ile aynı), Next 16.4.6 (`package.json` ile aynı), Python `.venv` 3.12.16 |

## 2. SHA-256, boyut ve üretim

| Ölçü | Değer |
|---|---|
| **SHA-256** | `554f921239fa612fdf178ac04eb471075117f39c3abb9d2c6ecce8a90bea44f2` |
| Doğrulama | `build.py`, PowerShell `Get-FileHash` ve `certutil -hashfile` üçü de aynı sonucu verdi. `.sha256` dosyası yazıldı. |
| **ZIP boyutu** | 106.186.960 bayt (101,3 MiB) |
| Açılmış boyut | 289.581.096 bayt (276,2 MiB) |
| Dosya sayısı | 3.448 dosya ve `WINDOWS_LIVE_MANIFEST.json` (her dosya için SHA-256) |
| Üretim süresi | `next build` 17 s; `build.py` 122 s |

### 2.1 İlk deneme bilerek durduruldu (Faz 4F R2'nin gerçek kanıtı)

Next.js standalone çıktısı derleme makinesinin repo yolunu iki dosyaya yazıyor: `server.js` ve `required-server-files.json`. Değişiklik yapılmamış `build.py` ile alınan ilk deneme (`attempt0-unpatched`) bu yüzden `package_policy.audit()` tarafından 4 ihlalle **durduruldu**:
- `build_user_path` ve `user_profile_path`, her iki dosyada.
- Manifest ve ZIP oluşmadı, çıkarma dizini açılmadı (`delivery\` boş).

Kanıt: `docs/evidence/phase4i-windows-release/attempt0-unpatched-build-tail.txt`.

### 2.2 Makineye özgü yollar nasıl ele alındı

**Değişiklik:** `deploy/professional-live/build.py` içine yeni `relocate_standalone_paths()` fonksiyonu eklendi. `copy_web()` bu fonksiyonu çağırıyor. Güvenlik denetimi kapatılmadı, izin listesi genişletilmedi.

Yalnız dört bilinen alan, standalone ağaçtaki karşılığıyla değiştiriliyor:

| Alan | Eski değer | Yeni değer |
|---|---|---|
| `outputFileTracingRoot` | repo kökü | `../..` |
| `turbopack.root` | repo kökü | `../..` |
| `repoRoot` | repo kökü | `../..` |
| `appDir` (yalnız `required-server-files.json`) | `apps/web` mutlak yolu | `.` |

**Neden bu değerler doğru:** `server.js` önce `process.chdir(__dirname)` çalıştırıyor, yani çalışma dizini proje dizini (`app/web/apps/web`) oluyor. Bu dizinden `../..` iki üst klasör olan `app/web` dizinine çözülür. Paketteki izleme kökü tam olarak budur. Böylece göreli düzen derleme zamanındakiyle aynı kalır (`apps/web`).

**Fail-closed koşulları:**
- Alan yoksa ya da değeri tam olarak derleme kökü değilse işlem duruyor.
- JSON kanonik değilse (gidiş-dönüş baytları eşleşmezse) işlem duruyor.
- Dosyalarda başka bir yerde derleme yolu kalırsa işlem duruyor.
- Reddedilen durumda hiçbir dosya yazılmıyor.

Değişiklik deterministik ve özgün satır sonlarını koruyor. Bundan sonra `audit()` her dosyayı yine tarıyor.

**Testler:** `test_build_runtime_modules.py` dosyasına 6 test eklendi:
- Yeniden eşleme ve determinizm
- CRLF korunması
- 4 ret durumu: başka kök, başka `appDir`, artık yol, eksik alan

Paketlenmiş uygulama bu değerlerle temiz çalıştı (§5).

## 3. Paket içeriği güvenlik taraması

| Denetim | Sonuç |
|---|---|
| `package_policy.audit()` (`agnobet-package-policy-v1`, `build.archive()` içinde, manifestten önce) | **PASS**: 3.448 dosya, 0 ihlal. İzinli PCAP'ler yalnız pinli 4 dosya: `fixtures/agnobet-lab-fixture.pcap` ve `showcase/{portscan,dos,ddos}.pcap`. |
| Next çıktısının paketleme öncesi taraması | Repo `.env` ve `.env.local` gizli değerleri (5 anahtar) hiçbir dosyada yok. `.env*` dosyası yok. `NEXT_PUBLIC_AGNOBET_API_URL` istemci koduna gömülü, ancak değeri loopback adresi (`http://127.0.0.1…`); gizli bilgi değil. |
| Bağımsız ikinci tarama (`phase4i_secret_scan.py`, temiz kurulum, 3.127 metin dosyası) | **PASS**. Kapsam: ev ve repo yolu, kullanıcı adı, `.env` değerleri, PEM, AWS, GitHub, Slack, Anthropic, OpenAI, Google, JWT, BitLocker kurtarma düzeni, AğNöbet dosyalarında kişisel e-posta. Tek eşleşme `password:"Password"` arayüz etiketi (i18n); **yanlış pozitif**. |
| Next önizleme ve server-action anahtarları (v1.2.4 açık maddesi §11-5) | 4 anahtarın 4'ü de v1.2.4'tekinden farklı. Her derlemede yenileniyor; karşılaştırma yalnız hash'lerle yapıldı. |
| Gitleaks | **ATLANDI.** Bu makinede bulunamadı; indirme yapılmadı. |
| Yasaklı içerik (temiz kurulumda) | 0. AğNöbet `test_*`/`conftest.py` yok, `virtual_lab.py` yok, profil dosyası, `.env`, `.pem`, `.key` ve `.pyc` yok. Yalnız numpy/scipy'nin kendi `conftest.py` dosyaları var (üçüncü taraf). |
| Kaynakla birebir | `app/*.py` modüllerinin tamamı kaynakla bayt bayt aynı (`sourceMismatch: []`) |

## 4. Paketteki güvenlik kapıları (paketin kendi modüllerinden okundu)

| Kapı | Değer |
|---|---|
| `LAB_LIVE_PUBLISH_ENABLED` / `LAB_LIVE_RUNS_ENABLED` | **False / False** |
| Canlı alarm açık dedektörler | Yalnız `portscan_behavior`. DDoS ailesi `shadow_ready`, `ctu13_botnet_model` `blocked`, CICIDS PortScan `research_only`; DDoS, Botnet ve Shadow canlı değil. |
| Aday Suricata Rev 2 | Pakette **yok**: `candidates/` dizini yok ve `agnobet-scan-candidate` içeriği yok. `app/sensors` içinde yalnız izin listesindeki 8 dosya var. |
| Canlı kural pini | `agnobet-fixture.rules` = `502d69d6…` = `RULES_SHA256` ✔ |
| Suricata profil pinleri | 4/4 eşleşiyor (`PROFILE_PINS`) |
| Demo Studio kayıtlı sonuçları | `recorded-results.json` = `a3b03083…` = `RECORDED_SHA256` ✔ |
| Demo Studio kayıtları | `lab-fixture` ile CICIDS `portscan`, `dos` ve `ddos` pakette ve pinleri eşleşiyor. `detection-scenarios` (27 MB) pakette yok (bkz. §9-B3). |

## 5. Temiz çıkarma ve başlatma testleri

### 5.1 Temiz çıkarma

| Kontrol | Sonuç |
|---|---|
| Hedef | Yeni ve boş klasör: `%USERPROFILE%\AgNobet-Phase4I-20261212\clean-install` (repo dışında, `%LOCALAPPDATA%` dışında) |
| Yöntem | PowerShell `Expand-Archive`, `build.py`'den bağımsız; 12 s |
| Manifest | 3.448 girdi ve diskte 3.449 dosya (manifestin kendisi dahil). **Uyumsuzluk 0, listelenmemiş dosya 0.** |
| Gizli bağımlılık | Gömülü Python `PYTHONPATH` ve `PYTHONHOME` temizlenmiş ortamda 539 modül yükledi. **Kurulum dışından gelen modül 0**, kurulum dışını gösteren `sys.path` girdisi 0. |
| Web proxy | `/api` ve `/health` → `http://127.0.0.1:47632` |
| RAM eşikleri | Değişmedi: `HOST_RESERVE` 2048 MiB, `COMMIT_RESERVE` 1024 MiB, model işçisi 256 MiB |

### 5.2 Başlatıcı kabulü (run3, geçerli kanıt)

Uygulama paketteki **`Agnobet-Professional-SOC.cmd`** ile, kurulum dizininden ve `--no-browser` seçeneğiyle açıldı. Profil olarak **yeni bir yol** verildi: `…\profiles\qa-4i-run3`. Mevcut AğNöbet profilleri kullanılmadı.

| Kontrol | Sonuç |
|---|---|
| Başlatma | **PASS**: 2,45 s içinde yönetici ve analist kimlik bilgileri hazır. Parolalar yalnız stdout'tan okundu, hiçbir yere yazılmadı. |
| Yeni profil ACL'i | **PASS**: ürün profili `ensure_profile` ile oluşturdu. Politika `agnobet-secure-profile-v1`, `state=secure`, `problems=[]`, trustee'ler yalnız `user`, `system` ve `administrators`. |
| `/health/ready` | **PASS**: 200, `ready`, `restricted`. `checks.npcap.status = up`. **`warnings` alanı yok.** |
| Hazırlık paneli (TR/EN) | **PASS**: "KISITLI MOD" / "RESTRICTED MODE". `status-warnings` bloğu **0** (beklenmeyen güvenlik uyarısı yok). |
| Kimlik doğrulama | **PASS**: oturumsuz çağrılar 401 (`/auth/session`, `/telemetry/summary`, `/demo/catalog`). Yanlış parola 401. Çıkış oturumu geçersiz kılıyor. |
| Lab anahtarları (API) | **PASS**: `engineSwitch=false`, `socSwitch=false`, `armed=false`, karar `allowed=false`. Nedenler arasında `lab_live_publish_disabled` ve `lab_live_runs_disabled` var. |
| Motor sağlığı (salt okunur) | Suricata `ready` (ikili ve profil doğrulandı, `live: blocked`), Zeek `ready` (`live: blocked`), `auto_start: false`. Bu kontrol dosya hash'i ve kayıt defteri okuması; **motor çalıştırılmadı.** |
| Kapatma | **PASS**: `/windows/shutdown` 204, başlatıcı çıkış kodu **0**. Kurulumdan çalışan süreç kalmadı. 47631/47632 dinlemiyor. |
| Bellek | Başlatmada 123 MiB (python 36 + node 87). Boşta 154 MiB (python 37 + node 117). Çıkıştan sonra 0. |
| Tarayıcı hataları | JS konsol hatası 0, sayfa hatası 0, API 4xx/5xx 0, harici ağ isteği 0 |

### 5.3 Önceki iki çalıştırma (açıklık için)

- **run1, başarısız (betik hatası):** `demo-health` öğesi bir sekmenin içinde; betik sekmeye tıklamadan bekledi. O ana kadarki 11 kontrol geçti. Süreçler betik tarafından kapatıldı.
- **run2, geçersiz sayıldı:** Bütün kontroller geçti. Ancak betiğin "kurulum süreci" sorgusu Türkçe yerel ayarda boş döndü: PowerShell `ToLower()` "Phase4**I**" adındaki büyük I'yı noktasız "ı" yapıyor. Bu yüzden run2'nin bellek ölçümü ve "süreç kalmadı" ataması kanıt sayılmadı. Betikte `ToLowerInvariant()` kullanıldı; run3 bu düzeltmeyle koşuldu. Ürün kodunda kültüre bağlı `ToLower()` yok (tarandı).

### 5.4 Motor ve yakalama süreci izlemesi

Betik uygulama çalışırken süreç listesini saniyede bir okudu ve `suricata`, `zeek`, `wsl*`, `dumpcap`, `tshark`, `docker` ve `vmmem` adlarını komut satırlarıyla kaydetti.

- **Suricata, Zeek, WSL veya Docker süreci başlamadı.**
- Yalnız başlatıcının arayüz keşfi görüldü:
  - `tshark.exe -D`
  - Onun alt süreci `dumpcap.exe --log-level MESSAGE --application-flavor wireshark -D -Z <pid>`
- Bu çağrılar paket yakalamıyor ve dosya yazmıyor. Test profillerinde `.pcap`/`.pcapng` dosyası **0**.
- **Kayıt düzeltmesi:** Betikteki ilk atama yalnız `tshark -D` ve `dumpcap -i X -L` biçimlerini tanıyordu; tshark'ın kendi `dumpcap -D -Z` alt sürecini tanımadığı için run3'te başarısız oldu. Tanım düzeltildi ve run3 kaydı bu düzeltilmiş tanımla yeniden değerlendirildi: yakalama süreci 0. Uygulama bunun için yeniden başlatılmadı.
- **Sınır:** Bir saniyelik örnekleme çok kısa süren süreçleri kaçırabilir.

## 6. SOC ve Demo Studio sonuçları

| Kontrol | Sonuç |
|---|---|
| SOC ekranları | **PASS: 56 ekran.** 14 rota (`/overview`, `/live`, `/telemetry`, `/detections`, `/incidents`, olay ayrıntısı, `/sensors`, `/admin/users`, `/admin/audit`, `/orbital`, `/model-lab`, `/ml`, `/intelligence`, `/demo`) × TR/EN × masaüstü 1366×768 / mobil 375×812. `<html lang>` seçilen dille eşleşiyor, yatay taşma 0. |
| Demo Studio kataloğu | **PASS**: 5 kayıt listeleniyor, `internetRequired=false` |
| Demo Studio kayıtlı analizler | **PASS**: `/demo/recorded` 200. `recorded_results` = `verified` (hash pinli). "SOC" sekmesinde 7 kayıtlı olay (TR ve EN). |
| Demo Studio sağlık sekmesi | Suricata ✔, Zeek ✔, bellek ✔, kayıtlı sonuçlar ✔, SOC ✔, internet gerekmiyor ✔. **`recordings` ✘**: `detection-scenarios` PCAP'i pakette yok (§9-B3). |
| Canlı lab (Demo) | `startEnabled=false`, `physicalLive=refused`. Karşılanmayan koşullar: BitLocker, disk şifreleme kabulü, izolasyon ve kaynak ayrımı doğrulamaları, iki lab anahtarı. Beklenen durum bu. |
| IDS offline replay (Python, paketteki PortScan PCAP'i) | **PASS**: 1 sinyal, 1 alarm, 1 olay; kaynak `offline_replay`, `liveCounted=false`. Sonrasında `live` 0, `lab_live` 0. Suricata/Zeek kullanılmadı. |
| Ekran görüntüleri | `docs/evidence/phase4i-windows-release/screens/` (13 seçme PNG). Tam set (60+) çalışma klasöründe: `qa-run3\`. |

## 7. Test sayıları

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`, tamamı) | **592 geçti, 18 atlandı** (49,9 s). Atlananlar: 17 gerçek motor kapısı (`real_engines_not_requested`) ve 1 symlink testi (Developer Mode/yükseltme gerekiyor). |
| Paket politikası (`test_package_policy.py`) | 54 geçti, 1 atlandı (symlink) |
| Kural bütünlüğü (`test_rules_integrity.py`) | 9 geçti |
| Paketleme ve modüller (`test_build_runtime_modules.py`) | 9 geçti (6'sı yeni) |
| Güvenli profil ve ACL | `test_secure_profile.py` 35, `test_staging_acl.py` 4, `test_phase4g_acl_judge.py` 17: hepsi geçti |
| Npcap, yakalama ve Demo | `test_npcap_preflight.py` 20, `test_capture_service.py` 12, `test_capture_pipeline.py` 26, `test_demo_studio.py` 32: hepsi geçti |
| Vitest (`apps/web`) | **667/667** (43 dosya) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint (`--max-warnings=0`) | 0 |
| Temiz çıkarma smoke (`verify_clean_install.py`) | PASS (§5.1) |
| Başlatıcı kabulü (`phase4i_acceptance.cjs`, run3) | **13/13 PASS**, ayrıca güvenlik izlemesi PASS (§5.4) |
| Negatif güvenlik testleri (`phase4i_negative.py`) | **5/5 PASS** (§8.1) |
| Arşiv hash doğrulaması | PASS (3 araç aynı) |
| Sır ve kişisel veri taraması | PASS (politika ve bağımsız tarama) |
| `graphify update .` | Çalıştırıldı |

## 8. Başarısız veya atlanan kontroller

### 8.1 Negatif güvenlik testleri (paketlenmiş modüllerle; hepsi fail-closed)

| # | Senaryo | Sonuç |
|---|---|---|
| N1 | Gerçek stage kopyasına 7 yasaklı öğe eklendi: `soc-state.json`, `.pem`, GitHub token düzeni, farklı adla PCAP, aday kural, `pcap-spool/`, ev dizini yolu. | **PASS.** `build.archive()` 9 ihlalle durdu; ZIP ve çıkarma dizini oluşmadı. |
| N2 | Yanlış Suricata pini: düzenlenmiş kural, CRLF, BOM, tek CR ve düzenlenmiş profil YAML'ı | **PASS.** `suricata_config_unverified` / `suricata_config_not_canonical`. Sağlık `blocked`. Paketleme kapısı `engine_config_pin_mismatch` veriyor. Motor çalıştırılmadı. |
| N3 | Npcap yanlış yapılandırması (mock okuyucu; kayıt defteri ve SCM'ye dokunulmadı): kurulu değil, eski sürüm, AdminOnly kapalı, Loopback kapalı, WinPcap uyumlu, görünümler çelişiyor, servis durmuş, okunamıyor | **PASS.** 8/8 BLOCKED ve her biri adlı neden taşıyor. Doğru yapılandırma PASS. |
| N4 | Lab anahtarlarının varsayılanı | **PASS.** False / False (ayrıca API'de doğrulandı, §5.2) |
| N5 | Fiziksel adaptör yakalama yolu | **PASS.** Paketteki `CapturePipeline._open_session` fiziksel adaptör için `physical_capture_not_accepted` döndürüyor; `lab_only` varsayılanı True. Hiçbir süreç ya da dosya açılmadı. |

### 8.2 Atlanan veya yapılamayanlar

| Kontrol | Neden |
|---|---|
| Demo Studio'da kayıt analizi (`/demo/recordings/*/analyze`) ve PCAP yükleme | Gerçek Suricata/Zeek çalıştırır; bu fazda yasak |
| Paketle canlı PortScan, fiziksel yakalama, lab_live | Yasak |
| Model Lab çıkarımı ve bozuk durum (corrupt state) testi | Bu fazın listesinde yoktu; çalıştırılmadı (v1.2.4'te PASS) |
| Gitleaks taraması | Araç yok; indirme yapılmadı. Yerine politika ve bağımsız tarama kullanıldı. |
| Yükseltilmiş oturum ACL testleri | Yeniden koşulmadı; Faz 4G-R'de A1–A4 ve N1 PASS. Normal oturumda 4/4 staging testi geçti. |
| pytest atlananları | 17 gerçek motor ve 1 symlink (yukarıda) |
| Süreç izleme | 1 s örnekleme kısa ömürlü `dumpcap -L` çağrılarını kaçırabilir |

**Başarısız bir ürün kontrolü yok.** Başarısız görünen iki çalıştırmanın (run1 ve run2) ve run3'teki ilk güvenlik atamasının nedeni kabul betiğinin kendi hatalarıydı; ürün davranışı değildi. Bunlar §5.3 ve §5.4'te açıklandı.

## 9. Kalan sürüm engelleri

| # | Madde | Durum ve öneri |
|---|---|---|
| B1 | Paket commit edilmemiş bir ağaçtan üretildi: `bb55cf8` + `build.py` ve test değişikliği. | **Açık.** Yeniden üretilebilirlik için değişikliğin ve kanıtların commit edilmesi gerekiyor. Bu, sizin kararınız. |
| B2 | Başlatıcı her açılışta `tshark -D` ve `dumpcap -D/-L` ile arayüz keşfi yapıyor (yakalama değil). | **Karar gerekiyor.** Öneri: keşif yalnız Live ekranındaki "Yenile" ile ya da onaylı yakalama başlatılırken yapılsın (`launch.py:125`). Böylece salt demo kullanımında Wireshark ikilileri hiç çalışmaz. Kod değişikliği onay ister. |
| B3 | `detection-scenarios` kaydı (27 MB) pakette yok; Demo Studio sağlık sekmesinde `recordings` ✘ görünüyor. | **Açık (UX).** Ya pinli PCAP politikaya eklenir (izin listesine yeni bir pin, ayrı onay gerekir) ya da bu kayıt sağlıkta "isteğe bağlı" olarak sınıflandırılır. Kayıtlı sonuçlar ve diğer 4 kayıt çalışıyor. |
| B4 | Next.js çalışma sırasında kurulum dizinine `route-cache` yazıyor (2 dosya, `icon.svg` önbelleği). | Bilgi. Kurulum dizini yazılabilir olmalı. Manifest denetimi çalıştırmadan **önce** yapılmalı. |
| B5 | Mevcut 50 profil `inherited` ACL ile duruyor (Faz 4G-R). | Açık. Migrasyon planı ayrı onay bekliyor. Yeni profiller güvenli oluşuyor. |
| B6 | ZIP ve EXE için Authenticode imzası yok. | Kapsam dışı; dağıtım öncesi değerlendirilmeli. |
| B7 | USB Demo Kit bu paketle güncellenmedi. | Talimat gereği; sonraki adım. |
| B8 | Rev 2 aday imza bağımsız veriyle doğrulanmadı. | Aday canlı değil, pakette yok; sürüm engeli değil. |

## 10. Nihai kabul kararı

**PASS: `Agnobet-SOC-Delivery-v1.3.0-rc1-Windows.zip` (SHA-256 `554f9212…a44f2`) sürüm adayı olarak kabul edildi.**

- Kritik güvenlik kontrollerinin hiçbiri başarısız olmadı: paket politikası, sır taraması, pinler, lab anahtarları, dedektör kapıları, aday kuralın yokluğu ve fiziksel yolun kapalı olması.
- Gerçek temiz çıkarma ve başlatıcı kabulü tamamlandı (run3, 13/13).
- Paket BLOCKED olarak işaretlenmedi.

**Dağıtıma çıkmadan önce sizin kararınız gereken üç konu:**
1. **B2:** Başlatıcının açılıştaki arayüz keşfi (`dumpcap -D/-L`) kabul edilebilir mi?
2. **B1:** `build.py` düzeltmesi ve kanıtlar commit edilsin mi?
3. **B3:** Demo Studio'daki eksik kayıt için hangi yol seçilsin?

## Ek: dosyalar

**Repo (commit edilmedi):**
- `deploy/professional-live/build.py`: `relocate_standalone_paths`
- `deploy/professional-live/test_build_runtime_modules.py`: 6 yeni test
- `docs/evidence/phase4i-windows-release/`:
  - Betikler: `phase4i_acceptance.cjs`, `phase4i_negative.py`, `phase4i_secret_scan.py`
  - JSON kanıtları (yollar `<home>` ile maskelendi): run1, run2, run3, negatif testler, sır taraması, temiz çıkarma, `build-result.json`
  - `attempt0-unpatched-build-tail.txt` ve 13 ekran görüntüsü

**Çalışma klasörü** (`%USERPROFILE%\AgNobet-Phase4I-20261212\`):
- `attempt0-unpatched\`: durdurulmuş deneme; stage dizini duruyor
- `attempt1\`: stage, `extracted`, `delivery` (ZIP ve `.sha256`)
- `clean-install\`
- `profiles\qa-4i-run{1,2,3}`: yeni test profilleri; yalnız bu kabulde kullanıldı
- `qa-run{1,2,3}\`
- Test çıktıları

Bu klasördeki hiçbir şey silinmedi.

**Derleme dizini:** `apps/web/.next-phase5c-f41a20261212` (gitignore kapsamında)

Rapor ve kod değişiklikleri kullanıcı incelemesini bekliyor. Commit ve push yapılmadı.
