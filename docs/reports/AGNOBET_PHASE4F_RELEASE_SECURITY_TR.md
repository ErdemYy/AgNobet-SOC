# AğNöbet — Faz 4F: Windows Sürüm Güvenliği Sertleştirmesi

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Temel commit:** `84a30b34ad4db55853a9e559a5021a6b671f6703`
- **Karar:** P6 kod değişiklikleri (kullanıcı onayı)

**Bu fazda yapılmayanlar:**
- Suricata, Zeek, WSL ve Docker başlatılmadı.
- Veri indirilmedi, yeni PCAP oluşturulmadı, ağ yakalaması yapılmadı.
- `lab_live` anahtarları açılmadı.
- BitLocker ve Npcap ayarlarına, gerçek kabul profiline ve USB Demo Kit'e dokunulmadı.
- EXE veya ZIP üretilmedi.
- **Commit ve push yapılmadı.**
- `.claude/launch.json` ve diğer yerel dosyalar korundu.

## 1. Kod değişiklikleri

| Dosya | Tür | Değişiklik |
|---|---|---|
| `deploy/professional-live/package_policy.py` | Yeni | Fail-closed paket içerik politikası (`audit`, `check_engine_config`, `safe_name`, `canonical_text_problem`) |
| `deploy/professional-live/build.py` | Değişti | `archive()` manifest ve arşivden **önce** `package_policy.audit()` çağırıyor. `stage()` kural ve yapılandırma dosyalarını kopyalamadan önce `check_engine_config()` çağırıyor. `path_name` ile `ENGINE_CONFIG_FILES` tek kaynaktan, politika modülünden geliyor. `npcap_preflight.py` pakete eklendi. Sonuç özetine politika raporu eklendi. |
| `deploy/professional-live/npcap_preflight.py` | Yeni | Salt okunur Npcap ön kontrolü: kayıt defteri (32/64-bit görünümler) ve servis durumu (SCM, sorgu izniyle) |
| `deploy/professional-live/capture_service.py` | Değişti | `SpoolService(npcap_gate=…)`. `decision()` Npcap PASS değilse lab yakalamasını reddediyor (`npcap_not_verified` ve ayrıntılı nedenler). `health()` Npcap sonucunu gösteriyor. |
| `deploy/professional-live/server.py` | Değişti | `/health/ready` yanıtına `checks.npcap` ve uyumsuzlukta `warnings` eklendi. Yanıt hâlâ 200; çevrimdışı ve demo özellikleri engellenmiyor. |
| `deploy/professional-live/native_suricata.py` | Değişti | `non_canonical()` eklendi. `verify_profile()` BOM, CRLF veya CR gördüğünde pin kontrolünden önce `suricata_config_not_canonical` hatası veriyor. |
| `.gitattributes` | Değişti | Açık satırlar: `*.rules`, `*.zeek` ve `sensors/suricata-windows/*.yaml\|*.config` ile `sensors/zeek-wsl/*.sh\|*.conf` için `text eol=lf` |
| `sensors/suricata/rules/candidates/agnobet-scan-candidate.rules` | Çalışma kopyası | Faz 4D'den kalan CRLF çalışma kopyası Git blob'undaki LF baytlarıyla eşitlendi (`29cd3c16…`). **İçerik farkı yok** (`git diff` boş). Aday hâlâ etkin değil. |
| `apps/web/src/lib/health.ts` | Değişti | `warnings` alanı ayrıştırılıyor (en çok 16 kod, `^[a-z0-9_]{1,64}$`); hatalı yük reddediliyor. |
| `apps/web/src/components/health/status-panel.tsx` | Değişti | Ayrı bir "Güvenlik uyarıları" bloğu (`status-warnings`). "Tasarım gereği kapalı yetenekler" listesiyle karıştırılmıyor. |
| `apps/web/src/i18n/dictionaries/tr.ts`, `en.ts` | Değişti | Npcap uyarı metinleri (TR ve EN) |
| Testler | Yeni ve değişti | `test_package_policy.py` (55), `test_rules_integrity.py` (9), `test_npcap_preflight.py` (20), `test_capture_service.py` (Npcap stub enjeksiyonu), web: `health-restricted.test.ts`, `status-restricted.test.tsx` |

## 2. Paket güvenlik politikası (`agnobet-package-policy-v1`)

`build.archive()` artık önce tüm hazırlık dizinini denetliyor. Tek bir ihlal bile **manifest yazılmadan ve ZIP dosyası oluşmadan** paketlemeyi durduruyor ve bütün ihlalleri listeliyor. Bunu test kanıtlıyor: ret sonrası ZIP ve çıkarma dizini oluşmuyor.

**Reddedilenler:**

| Kategori | Kural |
|---|---|
| Bağlantılar | Dosya veya dizin olan her symlink, junction ve reparse point (`os.walk(followlinks=False)` ve `lstat`) |
| Yollar | Mutlak yol, `..`, Windows'ta ayrılmış adlar (CON, NUL…), `:<>\|?*"`, sonda nokta veya boşluk, büyük/küçük harf çakışması |
| Profil ve lab verisi | `soc-state*.json`, `audit-log.json`, `live-alerts.json`, `*consents.json`, `pcap-spool-ledger.jsonl`, `*attestation*.json`, `live-ids-replay.key`, `model-evidence.json`, `attempt1-results.json` |
| Dizinler | `pcap-spool`, `lab_live_runs`, `engine_runs`, `.staging-*`, `Phase4C-LiveAcceptance-*`, `agnobet-real-engine-*`, `candidates`, `phase4d-suricata-candidate`, `docs/evidence`, `.git`, `.claude`, `.venv`, `__pycache__`, `graphify-out`; `app/` altında `validation`, `evidence`, `profile`, `data` |
| Recorded runs | `app/ids_runs/` altında yalnız iki sentetik çalıştırma (`ed147e2d…`, `596049a4…`) |
| Anahtar ve imaj | `.key`, `.pem`, `.pfx`, `.p12`, `.kdbx`, `.ppk`, `.env*`, `id_rsa`, `.npmrc`, `.netrc`, `.vhd(x)`, `.ova`, `.tar`, `.tgz`, `.7z`, `.rar`, `.zip` (tek istisna `app/python/python312.zip`), `.jsonl` |
| PCAP | Uzantıya **veya** sihirli baytlara göre algılanan her yakalama dosyası, yalnız kendi pinli yolunda ve pinli hash'iyle kabul ediliyor: `app/fixtures/agnobet-lab-fixture.pcap` (`4ee8ebdd…`), `app/showcase/{portscan,dos,ddos}.pcap`. Pinler `demo_studio.RECORDINGS` ile testle eşitleniyor. |
| Motor yapılandırması | `app/sensors` altında yalnız allowlist'teki 8 dosya. Her biri UTF-8, BOM'suz ve yalnız LF. Suricata profil ve kural pinleri (`PROFILE_PINS`, `RULES_SHA256`) birebir eşleşmeli. |
| Gizli bilgi (tüm metin dosyaları) | PEM özel anahtarı, AWS erişim anahtarı, GitHub, Slack, Anthropic ve OpenAI token biçimleri, BitLocker kurtarma anahtarı düzeni (8×6 hane) |
| Derleme kullanıcısının yolları (tüm metin dosyaları) | `USERPROFILE`, `LOCALAPPDATA` ve repo yolu, üç yazımıyla (`\`, `/`, `\\`) |
| AğNöbet'in kendi dosyaları | Herhangi bir `X:\Users\<ad>` yolu (yer tutucular `<user>` ve `%…%` serbest) ve kişisel e-posta (izinli alanlar: example.*, agnobet.local, localhost, noreply) |

**Gereksiz yere engellenmeyenler:**
- Gömülü Python ve Node ikilileri ile lisans dosyaları.
- `node_modules` ve `site-packages`. Bu üçüncü taraf dosyalar yalnız gizli bilgi ve derleme kullanıcısı yolu için taranıyor. Genel kullanıcı yolu ve e-posta kalıpları onlara uygulanmıyor.
- İkili dosyalar (`.pyd`, `.dll`, `.exe`) metin taramasına girmiyor.

**Yanlış pozitif ölçümü (gerçek girdilerle, paket üretmeden):**

| Girdi | Dosya | Bayt | Sonuç |
|---|---|---|---|
| AğNöbet'e ait paket girdileri: `RUNTIME_MODULES`, `demo/recorded-results.json`, iki ids_runs, 8 motor yapılandırması, `windows_budget.py`, 2 kılavuz, başlatıcı `.cmd`, showcase JSON'ları | 62 | 1.170.852 | **PASS** (0 ihlal) |
| Paketlenen Python kütüphaneleri: lightgbm, numpy, scipy, narwhals ve `.libs` | 1.499 | 131.958.173 | **PASS** (0 ihlal, 19 s) |
| Repo `sensors/` için `check_engine_config` | 8 | — | **PASS** |

Next.js standalone çıktısı ve Node `node_modules` yerelde bulunmadığı için bu denemeye girmedi (bkz. Bölüm 6, R2).

## 3. Npcap ön kontrol sonuçları

**Yöntem (salt okunur):**
- `winreg` ile `KEY_READ` erişimi kullanılıyor:
  - Kurulum sürümü: `SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\NpcapInst` (32-bit görünüm, yoksa 64-bit)
  - Yükleyicinin kaydettiği değerler: `SOFTWARE\Npcap` (32-bit görünüm, yani `WOW6432Node`; yoksa 64-bit)
  - Sürücü parametreleri: `SYSTEM\CurrentControlSet\Services\npcap\Parameters` (64-bit görünüm)
- Servis durumu Service Control Manager'dan `SC_MANAGER_CONNECT` ve `SERVICE_QUERY_STATUS` izinleriyle okunuyor. Süreç başlatılmıyor.
- Kaynakta yazma veya servis kontrol çağrısı bulunmadığı testle doğrulanıyor: `SetValue`, `StartService`, `subprocess`, `dumpcap`, `KEY_WRITE` geçmiyor.
- Sürücü değerleri belirleyici. İki görünüm çelişirse sonuç ayrıca reddediliyor (`npcap_registry_views_disagree`).

**Bu makinede ölçülen değerler (2026-12-12):**

| Denetim | Beklenen | Gerçek | Sonuç |
|---|---|---|---|
| Sürüm (`NpcapInst DisplayVersion`) | 1.89 | 1.89 | PASS |
| AdminOnly (sürücü / yükleyici) | 1 | 1 / 1 | PASS |
| LoopbackSupport (sürücü) | 1 | 1 | PASS |
| WinPcapCompatible (sürücü / yükleyici) | 0 | 0 / 0 | PASS |
| Servis `npcap` | Running | Running | PASS |
| **Genel** | | | **PASS** |

**Davranış:**
- **İzole lab yakalaması fail-closed çalışıyor.** `SpoolService.decision()` Npcap PASS değilse `allowed: false` döndürüyor; nedenler `npcap_not_verified` ve ayrıntılı kodlar. Başlatma her şeyden önce reddediliyor: token harcanmıyor, bayt yazılmıyor, dumpcap başlamıyor. Okunamayan durum (`npcap_state_unknown`) da BLOCKED sayılıyor.
- **Hazırlık ekranı uyarı veriyor.** `/health/ready` 200 / `restricted` kalıyor. `checks.npcap` alanı `degraded` oluyor, `warnings` alanı nedenleri ve `lab_capture_blocked_by_npcap` kodunu taşıyor. Web arayüzü bunları "Güvenlik uyarıları" başlığı altında, TR ve EN metinlerle gösteriyor.
- **Diğer özellikler etkilenmiyor.** Çevrimdışı analiz, replay ve Demo Studio Npcap'ten bağımsız. Fiziksel adaptör reddi (`physical_capture_not_accepted`) aynen duruyor.

## 4. Suricata hash ve LF doğrulamaları

| Dosya | Durum | sha256 |
|---|---|---|
| `sensors/suricata/rules/agnobet-fixture.rules` (canlı) | LF, BOM yok; **pin değişmedi** | `502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82` = `RULES_SHA256` |
| `sensors/suricata/rules/candidates/agnobet-scan-candidate.rules` (Rev 2, aday) | LF; **etkin değil** (`candidate_not_live` ×2, canlı yolda değil) | `29cd3c16eaeb07bee964c83b324add0667f331a832779ec66d8ec86a0e7f0d4d` |
| `docs/evidence/phase4d-suricata-candidate/agnobet-scan-candidate.rev2.rules` | **Tarihsel CRLF çalışma kopyası korundu**, değiştirilmedi | `9bdb849b…` (test edilen baytlar); LF normalleştirmesi `29cd3c16…` |
| `rev2-results.jsonl` | Değiştirilmedi; test edilen hash `9bdb849b…` kaydı duruyor | — |
| Repo `sensors/**` altındaki tüm `.rules`, `.zeek`, `.yaml`, `.config`, `.sh`, `.conf` dosyaları | Hepsi LF ve BOM'suz | — |

**Testlerle sabitlenenler** (`test_rules_integrity.py`):
- Canlı pin değeri ve dosya ile uyumu.
- Repo genelinde LF kuralı.
- `.gitattributes` satırları ve `git check-attr` sonucu `eol: lf`.
- `verify_profile` reddi: CRLF, BOM ve tek başına CR için `suricata_config_not_canonical`; LF ama düzenlenmiş kural için `suricata_config_unverified`.
- Adayın aday olarak kalması.
- Kanıttaki CRLF/LF farkının korunması: kayıtlı hash `9bdb849b…`, LF normalleştirmesi `29cd3c16…`, Rev 1 FAIL kaydı.

## 5. Test sonuçları

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`, tamamı) | **534 geçti**, 18 atlandı. Atlananlar gerçek motor kapısı, platform koşulu ve yetki gerektiren symlink testi. |
| `test_package_policy.py` | 54 geçti, 1 atlandı. Symlink oluşturmak Developer Mode veya yükseltme gerektiriyor; NTFS junction kaçış testi gerçek olarak **geçti**. |
| `test_rules_integrity.py` | 9 geçti |
| `test_npcap_preflight.py` | 20 geçti: hazır, kurulu değil, sürüm, AdminOnly, Loopback, WinPcap, servis, görünüm çelişkisi, okunamayan durum, lab kapısı, hazırlık uyarısı, fiziksel adaptör |
| Vitest (`apps/web`, tamamı) | **665 geçti** (43 dosya). Npcap uyarısını ayrıştırma, hatalı yük reddi ve TR/EN görüntüleme testleri eklendi. |
| `tsc --noEmit` | 0 hata |
| ESLint | 0 hata |
| Ruff (yeni modüller, F/B/S/PL/RUF) | Temiz. Satır uzunluğu (E501) dizinin mevcut ~120 karakter stiline bırakıldı. |
| Gizlilik ve sır taraması (değişiklik farkı + yeni dosyalar) | Kişisel yol, e-posta veya gerçek anahtar yok. Testlerdeki sahte anahtarlar dış tarayıcılar yanlış alarm vermesin diye parçalı yazıldı. |
| `graphify update .` | Çalıştırıldı |

Bu fazda motor, ağ ya da yakalama kullanılmadı. PCAP algılama testi yalnız 4 baytlık sihirli değerle yapıldı; paket verisi içermiyor.

## 6. Kalan sürüm engelleri

| # | Engel | Durum |
|---|---|---|
| R1 | Faz 4C/4D/4F kodu paketlenmiş olarak temiz çıkarma kabulünden geçmedi (son kabul v1.2.3, `a2b6f73`). | **Açık.** P7 paket oluşturma ve kabul onayı gerekiyor. |
| R2 | Politika Next.js standalone çıktısı ve `node_modules` üzerinde gerçek veriyle denenmedi; yerelde derleme yok. Next standalone dosyaları (ör. `required-server-files.json`) derleme makinesinin mutlak yolunu taşırsa politika paketlemeyi **durdurur**. Bu doğru ve fail-closed bir davranış, ama ilk gerçek paketlemede düzeltme gerekebilir. | **Açık.** İlk P7 denemesinde ölçülecek. |
| R3 | Zeek ACL düzeltmesinin yükseltilmiş oturumda doğrulanması (Faz 4E §3, A1–A5). | **Açık.** P4. |
| R4 | Npcap gereksinimi kodda denetleniyor. | **Kapandı.** |
| R5 | Rev 2 aday imzanın bağımsız veriyle doğrulanması. | NOT VERIFIED. Aday canlı olmadığı için sürüm engeli değil. |
| R6 | Kural dosyaları için kanonik LF politikası. | **Kapandı:** `.gitattributes`, `verify_profile`, `build.stage` ve `audit` |
| R7 | Kabul profilindeki erişilemeyen `zeek\` dizini. | Paket dışı; P5 onayı bekliyor. |
| R8 | `lab_live` anahtarları kaynakta `False`. | Korunuyor. P7 paket testinde yeniden doğrulanmalı. |
| R9 | Fiziksel adaptör canlı yakalama yolu (`capture.discover`) Npcap ön kontrolünü kullanmıyor. Yalnız servisin Running olduğuna bakıyor. | Bilgi. Bu faz kapsamında yalnız lab kapısı istendi; fiziksel yol ayrıca değerlendirilebilir. |

## 7. Önerilen sonraki adımlar

### P4 — Yükseltilmiş staging ACL testi (önerilen ilk adım)

Kapsam: yalnız birim testleri. Motor, ağ ve yakalama yok; gerçek kabul profiline dokunulmaz.

1. Kişi yükseltilmiş PowerShell açar ve şunu çalıştırır: `cd <repo>\deploy\professional-live; ..\..\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider test_staging_acl.py`
   - Beklenen: 4/4 PASS.
   - `mkdtemp` kök neden testi yükseltilmiş oturumda korumalı DACL'i yeniden üretmeli.
2. Aynı oturumda, normal kullanıcının `%LOCALAPPDATA%` altında açılacak bir test profiline sahte motorlarla `analyze_offline` çalıştırılır (A2). Bunun için küçük bir yardımcı betik onaydan sonra hazırlanır.
3. Normal oturumda `icacls` ve `Get-Content` ile okuma doğrulanır; ACE'lerin `(I)` olduğu ve `Everyone` bulunmadığı kontrol edilir; `.staging-*` dizini kalmamış olmalı (A3, A4).
4. Test profili silinir (A5). Sonuç PASS, FAIL veya BLOCKED olarak raporlanır.

### P1 — Bağımsız veri indirme (P4'ten sonra)

1. Onaydan önce şunlar belirtilir: veri seti, URL, tam dosya listesi, tahmini boyut, lisans metni. Önerilen: CTU-13'ten bir senaryonun yalnız başlık içeren PCAP'i (CC BY, küçük), negatifler için; pozitif tarama için CSE-CIC-IDS2018'in etiketli günü (yalnız gereken host dosyası).
2. İndirme `/data/independent/` altına yapılır (gitignore'da). Ham dosya hash'i, kaynak URL'si ve indirme tarihi kaydedilir.
3. **Kural önceden dondurulur:** `29cd3c16…` ve beklenen sonuçlar indirmeden önce yazılır.
4. Sonraki adımlar ayrı onay gerektirir:
   - P2: yalnız başlık içeren alıntılar
   - P3: gerçek motor; yalnız Suricata, 512 MiB, 120 s
5. Pozitif ve negatif aynı ham kayıttan kesilmez. Paket ya da USB kitine yalnız lisansı yeniden dağıtıma izin veren alıntılar girebilir; UNSW-NB15 giremez.

Bu rapor ve kod değişiklikleri kullanıcı incelemesini bekliyor; commit edilmedi.
