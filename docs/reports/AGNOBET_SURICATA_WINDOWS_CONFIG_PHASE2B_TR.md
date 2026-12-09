# AĞNÖBET — Suricata Faz 2B: Windows Yapılandırma Onarımı ve Gerçek Motor Kabulü

Tarih: 9 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` (HEAD `105f5c8`) · Commit/push ve ZIP üretimi yapılmadı.

- Önceki rapor: `AGNOBET_SURICATA_NATIVE_WINDOWS_PHASE2_TR.md`
- Kanıtlar: `docs/evidence/suricata-windows-phase2b/` (yerel kullanıcı yolları `%USERPROFILE%` ile maskelendi)

## Özet

| Kontrol | Durum | Kanıt |
|---|---|---|
| Ayrı Windows offline profili, sabit sürüm ve SHA-256 | **PASS** | `sensors/suricata-windows/`, profil `42689462…` |
| Stoktaki bütün değişkenler korunuyor (15 adres + 12 port grubu) | **PASS** | Stok ile birebir karşılaştırma testi |
| Gerçek motor config doğrulaması (`-T --init-errors-fatal`) | **PASS** | Çıkış 0, "successfully loaded", 0 E / 0 W |
| Stoktaki 27 değişkenin gerçek motorla çözülmesi | **PASS** | `vars-coverage.rules`: 27 kural, 0 E / 0 W |
| Başlangıçta güvenlik açısından önemli uyarı | **PASS** | Analiz sırasında tek uyarı `setrlimit unavailable` (Windows'ta doğal) |
| Fikstür PCAP: 13 kayıt, 1 alarm, 6 ortak akış | **PASS** | 13/13 eşleşme, içerik farkı 0 |
| Adaptöre bağlantı, hash kontrolü, değişiklikte ret | **PASS** | 31 test (10'u gerçek motor) |
| Alarm / incident / evidence, offline etiket, tekilleştirme | **PASS** | Gerçek motor zincir testi |
| Backend ve ingest testleri | **PASS** | 243 + 350 + 87 + 156 |
| Docker profili ve 4M kabul hash'leri korundu | **PASS** | `a3afd2a8…` ve `502d69d6…` değişmedi |
| Docker profilindeki `vars` kusuru | **FAIL (bilinen, dokunulmadı)** | Gerçek motorla yeniden kanıtlandı (§7) |
| MSI olay kurallarının tamamı | **Kısmi** | 392/410 yükleniyor; 18 ICS kuralı stokta kapalı ayrıştırıcılar yüzünden yüklenmiyor (§8) |
| ET Open uyumluluğu | **NOT VERIFIED** | İndirme yapılmadı; ET'de Suricata 8 dizini yok (§8) |
| Canlı fiziksel ağ tespiti | **NOT VERIFIED** (bilinçli olarak yapılmadı) | Kapsam dışı |

---

## 1. Yeni config dosya yolu ve SHA-256

**Profil:** `agnobet-suricata-windows-offline-v1`, klasör `sensors/suricata-windows/`.

| Dosya | SHA-256 | Kaynak |
|---|---|---|
| `agnobet-windows-offline.yaml` | `42689462fa88a408bd1336dc6f90bfb701064c8c8150918dde3329ce5c957241` | MSI `suricata.yaml`'dan türetildi |
| `classification.config` | `54c5b94ba7cb7e1371c1c967dd8c3b95960938eaed6cecb8788195c19622cbd6` | MSI'dan değiştirilmeden kopyalandı |
| `reference.config` | `5b911ec14b8138eb7c5d6d28d51ab1bf154571a94a420c8860ebd72bb6410772` | MSI'dan değiştirilmeden kopyalandı |
| `threshold.config` | `bed55a0e5e31f01ba98edc33be445f1a6d5011baaf5f89e7112b29a8ea6585a9` | Boş (yalnız yorum); eşik veya bastırma yok |
| `validation/vars-coverage.rules` | `a7634aaa9c5b01a48e241d9ea78b54f0fda2d9c4d56631576491fba75a64941a` | Yalnız doğrulama için; asla eşleşmeyen 27 kural |
| Tespit kuralı: `sensors/suricata/rules/agnobet-fixture.rules` | `502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82` | Docker profiliyle ortak, değiştirilmedi |

**Nasıl üretildi:**
- `build_profile.py`, kurulu MSI dosyalarının SHA-256 değerini doğruluyor: `suricata.yaml` için `dc3c44ed…f4307e8`.
- Ardından stok yapılandırmaya **beş kesin metin değişikliği** uyguluyor. Her değişiklik, hedef metnin tam bir kez bulunduğunu kontrol ediyor.
- Çıktı deterministik: üç ayrı üretimde aynı hash çıktı. Bir test, profilin stoktan yeniden üretilebildiğini byte düzeyinde kontrol ediyor.

**Stoktan farklar** (`diff` ile doğrulandı):
1. `HOME_NET` = `[10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7]`. Docker profiliyle aynı; IPv6 ULA eklendi.
2. `stats.enabled: no`. Offline koşuda stats logger yok; stok ayarda "stats enabled but no loggers" uyarısı veriyordu.
3. `outputs`: yalnız `eve-log` (`eve.json`, community-id; alert, flow, dns, http, tls, ssh, anomaly). Olay türleri Docker profiliyle aynı. fast.log, pcap-log ve file-store kapalı.
4. `rule-files: []`. Kurallar yalnız adaptörün verdiği açık `-S` dosyasından gelir; stokta listelenen ve diskte olmayan 47 ET dosyasına başvuru kaldırıldı.
5. `classification-file`, `reference-config-file` ve `threshold-file` göreli adlara çevrildi; eksik `threshold.config` uyarısı da böylece giderildi.

**Canlı yakalama kapalı tutuluyor.** Suricata, `-i/--pcap` gibi bir yakalama bayrağı verilmeden arayüz açmıyor. Adaptörün komutu her zaman `-r <dosya>` ve `--runmode single` kullanıyor. Komut kurulurken `LIVE_FLAGS` kümesindeki bayrakların (`-i`, `--pcap`, `--windivert`, `--af-packet`, `--service-install`, `--unix-socket` …) hiçbirinin olmadığı doğrulanıyor (test var). Profil hiçbir servis veya Unix soketi açmıyor.

## 2. Korunan varsayılan değişkenler

Profilin `vars` bölümü stoktakiyle aynı. Tek fark `HOME_NET`. Testler bunu kontrol ediyor:
- `test_profile_is_reproducible_from_the_verified_stock_config`
- `test_profile_keeps_every_variable_and_only_offline_outputs`

| Tür | Değişkenler |
|---|---|
| Adres grupları (15) | HOME_NET*, EXTERNAL_NET (`!$HOME_NET`), HTTP_SERVERS, SMTP_SERVERS, SQL_SERVERS, DNS_SERVERS, TELNET_SERVERS, AIM_SERVERS, DC_SERVERS, DNP3_SERVER, DNP3_CLIENT, MODBUS_CLIENT, MODBUS_SERVER, ENIP_CLIENT, ENIP_SERVER |
| Port grupları (12) | HTTP_PORTS 80, SHELLCODE_PORTS !80, ORACLE_PORTS 1521, SSH_PORTS 22, DNP3_PORTS 20000, MODBUS_PORTS 502, FILE_DATA_PORTS [$HTTP_PORTS,110,143], FTP_PORTS 21, GENEVE_PORTS 6081, VXLAN_PORTS 4789, TEREDO_PORTS 3544, SIP_PORTS [5060, 5061] |

\* yalnız HOME_NET değiştirildi.

Bunlar dışında `app-layer`, `decoder`, `flow`, `stream`, `detect`, `defrag` ve `pcap-file` bölümlerinin stokla aynı olduğu da testle kontrol ediliyor.

## 3. Gerçek motorun config doğrulaması

`suricata.exe -T --init-errors-fatal` (gerçek 8.0.8 ikilisi, geçici `-l` dizini) matrisi, kayıt `config-tests.txt`:

| Durum | Sonuç |
|---|---|
| A. Windows profili + fikstür kuralı | **PASS**: çıkış 0, "successfully loaded", E=0, W=0 |
| B. Windows profili + 27 değişken kapsama kuralı | **PASS**: çıkış 0, E=0, W=0. Stoktaki her değişken çözülüyor. |
| C. Windows profili + MSI ile gelen 410 olay kuralı | FAIL: yalnız DNP3 (8), Modbus (8) ve ENIP (2) kurallarındaki "protocol cannot be used" hataları. Bu ayrıştırıcılar **stokta kapalı**; değişken hatası yok. |
| C2. Aynı set, bu 18 ICS kuralı çıkarılarak (392 kural) | **PASS**: E=0, W=0 |
| D. Windows profili, çalışma dizini başka bir yerde | FAIL (beklenen): `classification.config` bulunamıyor. Suricata göreli yardımcı dosyaları **çalışma dizinine** göre çözüyor; bu yüzden adaptör motoru profil klasöründe çalıştırıyor. |
| E. Docker profili (stok + `--include` override, salt okunur) + kapsama kuralları | FAIL: §7 |

**Adaptör düzeyi:** `native_suricata.check_config()` sonucu `{"exit_code": 0, "loaded": true, "errors": [], "warnings": []}`.

## 4. PCAP sonuçları ve referans karşılaştırması

Girdi: deterministik lab fikstürü (SHA-256 `4ee8ebdd…6cf88c`, 36 paket). Adaptör `analyze()` ile, yeni profille çalıştırıldı.

| Ölçüt | 14 Kasım referansı | Faz 2B (Windows profili) | Sonuç |
|---|---|---|---|
| Çıkış kodu / süre | 0 / 0,656 s (konteyner) | 0 / 0,402 s motor, 0,648 s toplam | PASS |
| EVE kaydı | 13 | 13 | PASS |
| Türler | flow 6, dns 4, alert 1, http 1, ssh 1 | aynı | PASS |
| Test alarmı | SID 9000001 | SID 9000001, rev 1, 10.20.0.10:41000 → 10.20.0.80:80 | PASS |
| Ortak akış community-id'leri | 6 | 6, birebir aynı küme | PASS |
| Tür + UTC zaman + 5'li eşleşmesi | 13 | 13/13, fazla veya eksik kayıt yok | PASS |
| Run-local alanlar çıkarıldıktan sonra içerik farkı | — | 0 kayıt | PASS |
| Flow başlangıç/bitiş anları (UTC) | — | aynı | PASS |
| Faz 2 Windows koşusuyla (eski config) karşılaştırma | — | 13/13 aynı, fark 0 | PASS |
| `flow_id` | — | farklı (run-local; eşleşme şartı değil) | bilgi |
| Zaman damgası biçimi | `+0000` | `+0300` (aynı an; karşılaştırma UTC'de) | bilgi |

**Motor konsolu (temiz):**
```
i: suricata: This is Suricata version 8.0.8 RELEASE running in USER mode
i: runmodes: thread stack size of 0 too small: setting to 512k
W: suricata: setrlimit unavailable.
i: threads: Threads created -> W: 1 FM: 1 FR: 1   Engine started.
i: pcap: read 1 file, 36 packets, 2536 bytes
```

Faz 2'deki `E: rule-vars …` (3), `W: counters: stats …` ve `W: threshold-config …` satırları **kayboldu**. Kalan `setrlimit unavailable`, Windows'ta çekirdek kaynak sınırı çağrısının bulunmamasından geliyor; bellek sınırını Job Object (512 MiB) sağlıyor. Bu uyarı adaptörde açıkça `BENIGN_WARNINGS` olarak tanımlı. Bunun dışındaki her `W:` satırı ve her `E:` satırı koşuyu reddediyor.

Kapsama kurallarıyla (27 kural) yapılan analiz 12 kayıt ve **0 alarm** verdi. Doğrulama kuralları gerçekten hiç eşleşmiyor.

## 5. Alarm / incident / evidence entegrasyonu

**`native_suricata.py` değişiklikleri:**
- **Profil açıkça tanımlı:** `PROFILE_VERSION`, `PROFILE_DIR`, `PROFILE_PINS` (dört dosya), `RULES_SHA256`.
- **`verify_profile()`:**
  - Bir dosya eksikse `suricata_config_missing`.
  - Bir byte bile değişmişse `suricata_config_unverified`.
  - Bu kontrol motor başlamadan önce yapılıyor ve hiçbir koşu dizini oluşturulmuyor. Gerçek motorla test edildi: profile `stats: enabled: yes` eklendiğinde motor reddediyor.
- **Komut:** `-c <profil> -S <kural> --init-errors-fatal --runmode single -r <pcap> -l <çıktı>`. `--include` artık yok; çalışma dizini = profil klasörü.
- **Motor çıktısı:** `E:` satırı varsa `suricata_engine_errors`, izinli olmayan bir `W:` varsa `suricata_engine_warnings`; ikisinde de manifest yayımlanmıyor.
- **Manifest** yeni `config` bloğunu taşıyor: `{"profile": "agnobet-suricata-windows-offline-v1", "profile_sha256", "rules_sha256", "engine_warnings": ["W: suricata: setrlimit unavailable."]}`.
- **Değişmeyen korumalar:**
  - Sistem PATH'i değişmiyor; Npcap DLL klasörü yalnız alt sürece veriliyor.
  - 512 MiB Job Object (kill-on-close), 120 s zaman aşımı, 16 MiB EVE sınırı.
  - Pinned ikili hash'i, yalnız offline kökenler (`lab_simulation`, `pcap_replay`), başarısız analizde manifest yok.

**Gerçek motor zincir testi** (`test_real_engine_run_flows_into_alert_incident_and_evidence`):
- 13 olayın hepsi `origin = lab_simulation`, `is_synthetic = true`, sensör `offline-suricata-8.0.8`.
- `LIVE_ORIGINS` içinde olay ve sinyal yok; canlı alarm sayaçlarına karışmıyor.
- **Tek** `suricata_sid_9000001` sinyali; Faz 2 tekilleştirmesi korunuyor. Kayıtlı konteyner koşusu ve Windows koşusu aynı sinyale iki kanıt olarak bağlanıyor.
- Incident sinyal sayısı 1, köken `lab_simulation`.
- Kanıt zinciri `pcap → sensor → observation → signal → incident`; iki koşu da listeleniyor. Windows koşusunda `zeek_version: null`.
- Ingest sözleşmesi: `normalize_suricata` 13/13 kaydı kabul ediyor, ret yok; tür, UTC an ve community-id kümeleri referansla aynı.

## 6. RAM ve disk tüketimi

| Ölçüm | Değer |
|---|---|
| Boş RAM (başlangıç / bitiş) | 7,89 GiB / 7,80 GiB (toplam 15,25 GiB) |
| Tepe working set, fikstür kuralı | 52,5 MiB (Faz 2: 52,5 MiB) |
| Tepe working set, 27 kapsama kuralı | 53,0 MiB |
| Tepe private commit | 43,9–44,4 MiB |
| Job Object sınırı | 512 MiB (değişmedi) |
| Profil klasörü (repo) | 89,8 KB (YAML 72,5 KB) |
| Koşu çıktısı | ~11,5 KB (manifest + konsol + eve.json + suricata.log) |
| Faz 2B çalışma klasörü (`%LOCALAPPDATA%\AgNobet\suricata-phase2b`) | 16,0 KB |
| Kanıt klasörü (repo) | 22,9 KB |

RAM güvenlik eşikleri değiştirilmedi.

## 7. Kalan Docker yapılandırma kusuru

- `sensors/suricata/agnobet-overrides.yaml` (SHA-256 `a3afd2a8…`) **değiştirilmedi**. Kabul hash'leri (`scripts/v1_local_acceptance.py` `CONFIG_DIGESTS`) korunuyor; bir test bu iki hash'i kontrol ediyor.
- **Kusur gerçek motorla yeniden kanıtlandı** (durum E):
  - `--include` ile yüklenen `vars:` bloğu stok `vars` düğümünü tamamen değiştiriyor.
  - 27 kapsama kuralından adres grupları (HTTP_SERVERS, SMTP_SERVERS …) ve port grupları (TEREDO/GENEVE/VXLAN …) için toplam 54 `E:` satırı ve stats uyarısı çıkıyor.
- **Etkisi:**
  - Docker hattında gerçek trafik veya ET Open kuralları kullanılırsa tünel çözümleme kapalı kalır ve `--init-errors-fatal` altında motor başlamaz.
  - Fikstür ve 4M kabul sonuçları etkilenmiyor: kurallar `any` kullanıyor.
- **Testle kayıt altında:** `test_real_engine_known_defect_docker_profile_drops_stock_variables` kusuru doğruluyor. Docker profili düzeltilip yeniden sabitlendiğinde bu test **tersine çevrilmeli**.
- **Önerilen düzeltme** (karar ve Docker gerekir):
  - Docker override'ına Windows profilindekiyle aynı tam `vars` bloğu eklenir.
  - `CONFIG_DIGESTS` güncellenir.
  - 4M kabul referansı (19.259 paket; 711 Suricata kaydı) Docker'da yeniden üretilir ve eski kanıt arşivlenir.

## 8. Sonraki Suricata canlı entegrasyon hazırlığı

### 8.1 ET Open uyumluluk analizi (indirme yapılmadı)

**Kaynaklar** (yalnız HTML sayfaları okundu):
- [rules.emergingthreats.net/open/](https://rules.emergingthreats.net/open/) dizininde Suricata için yalnız `suricata-5.0/` ve `suricata-7.0.3/` var; **Suricata 8 için ayrı dizin yok** (8 Aralık 2026 güncellemesi). ET Open'ın 8.0.8 ile kullanımı büyük olasılıkla `suricata-7.0.3` derlemesiyle olacak. Bu **doğrulanmamış bir uyumluluk varsayımı**: 8.0'da değişen veya kaldırılan anahtar kelimeler yükleme hatası üretebilir.
- [ET indirme talimatları](https://rules.emergingthreats.net/OPEN_download_instructions.html): hafta içi günde bir güncelleme; saatte birden sık indirilmemeli (aşılırsa HTTP 429 ve 30 dakika bekleme). İndirmeler için MD5 dosyaları var (SHA-256 değil). Sürüm kontrolü için `version.txt`.
- [suricata-update](https://docs.suricata.io/en/latest/rule-management/suricata-update.html): resmî kural yönetim aracı; kuralları tek `suricata.rules` dosyasında birleştirir ve ağ erişimi gerektirir.
- Lisans adı okunan sayfalarda yazmıyor; Proofpoint kullanım koşulları ayrıca okunmalı.

**Profil tarafında hazır olanlar:**
- ET Open kurallarının dayandığı bütün stok değişkenler tanımlı ve gerçek motorla çözülüyor (B).
- Stoktaki app-layer ayrıştırıcıları açık.

**ET Open'a geçmeden önce yapılacaklar:**
1. **ICS ayrıştırıcıları.** DNP3, Modbus ve ENIP stokta kapalı; `emerging-scada.rules` ve MSI'ın 18 ICS olay kuralı bu yüzden `--init-errors-fatal` altında yüklenmez. Ya bu ayrıştırıcılar açılmalı (ek bellek ve saldırı yüzeyi) ya da SCADA kategorileri `disable.conf` ile kapatılmalı. Önerim: başlangıçta SCADA kapalı.
2. **Doğrulama akışı.** suricata-update çıktısı ayrı ve sabitlenmiş bir kural dosyasına alınmalı (hash ve `version.txt`). Kullanmadan önce `-T --init-errors-fatal` geçmeli; yüklenemeyen kurallar listelenip bilinçli olarak devre dışı bırakılmalı.
3. **Bellek.** Bugünkü 52 MiB, tek kuralla ölçüldü. Suricata belgeleri büyük kural setleri için sayısal bellek değeri vermiyor; yalnız `detect.profile` (low/medium/high) ve `sgh-mpm-context` ayarlarının belleği belirgin biçimde etkilediğini söylüyor ([tuning](https://docs.suricata.io/en/latest/performance/tuning-considerations.html), [suricata.yaml](https://docs.suricata.io/en/latest/configuration/suricata-yaml.html)). Bu Windows derlemesinde Hyperscan yok (build-info), bu yüzden `mpm-algo` olarak Aho-Corasick kullanılacak. Belgeler bu durumda `ac-ks` öneriyor. ET Open ile tepe bellek **512 MiB Job Object sınırını aşabilir**. Önce ölçülmeli; gerekirse sınır ayrı bir kararla yükseltilmeli veya kural seti daraltılmalı.
4. **Yanlış pozitif etkisi.** `emerging-info`, `emerging-policy`, `emerging-hunting` ve `emerging-user_agents` gibi kategoriler normal ev ve kafe trafiğinde (güncelleme servisleri, CDN'ler, oyun istemcileri) çok sayıda bilgi düzeyi alarm üretir. Öneri: ilk etapta `emerging-exploit`, `emerging-malware`, `emerging-current_events`, `emerging-scan`, `emerging-trojan` (varsa) ve `emerging-web_*` gibi yüksek güvenli kategoriler; bilgi ve politika kategorileri yalnız `shadow` modda. Suricata alarmları `liveAlert` yetkisi almadan önce `shadow_ready` aşamasında ölçülmeli.

### 8.2 Diğer hazırlıklar (Faz 2'den devam)

1. **Halka tampon.** dumpcap bugün standart çıktıya yazıyor; boyut ve süre sınırlı, döndürülen pcap dosyaları eklenmeli. Ardından `-r <dizin> --pcap-file-continuous --pcap-file-delete` sentetik dosyalarla denenmeli. Bu modda da aynı profil kullanılabilir: yalnız `-r` hedefi değişir, canlı arayüz açılmaz.
2. **Döndürmeye dayanıklı EVE izleyicisi.** Kimlik dosya adından bağımsız olmalı. Kaynak etiketi girdiden türetilmeli (`live` / `lab_live` / `offline_replay`).
3. **Davranışsal dedektörlerde yeniden analiz tekilleştirmesi.** Faz 2'de yalnız imza alarmları ele alındı.
4. **Arayüzde motor platformu ve config profili.** `platform` ve `config.profile` manifestte var, API ve arayüzde gösterilmiyor.
5. **Yönetici yetkisi.** Bu fazda gerekmedi. Halka tampon ve izleyici için de gerekmiyor. Canlı yakalama izni mevcut dumpcap oturum iznine bağlı.

## 9. Zeek Faz 3 için bağımlılıklar

1. **Docker Desktop.** Başlatılması kullanıcı onayı gerektirir. AFET360 konteynerini (`afet360-eq-runtime-postgis`) otomatik başlatabilir; önce gözlemlenmeli.
2. **Zeek imajı.** Yerel `agnobet-zeek:9.0.1-r7-ubuntu-minimal` (Docker kapalıyken doğrulanamadı). Yoksa digest sabitli `zeek/zeek@sha256:524cb0ce…` çekimi (~1–2 GiB, tahmin).
3. **Kaynak bütçesi.** Docker Desktop VM'i için ek ~1,2–2,4 GiB (3 Aralık ölçümü) + konteyner ≤512 MiB. Başlangıçta ~5,5 GiB boş RAM gerekir; bugün 7,8 GiB.
4. **Disk politikası.** `REAL_QUOTA_ACCEPTED` yerine uygulama düzeyi byte bütçesi kararı.
5. **İsteğe bağlı `.wslconfig` bellek sınırı.** Tüm WSL2 dağıtımlarını etkiler.
6. **Hazır kod:**
   - `normalize_zeek` sözleşmesi ve golden testleri; Zeek 9.0 `ntp.log` atlama testi.
   - Köken guard'ları; Suricata ve Zeek arasında community-id korelasyon testi.
   - Native Suricata adaptörünün manifest yerleşimi: Zeek çıktısı aynı koşu dizinine `zeek/` olarak eklenebilir ve `engines.zeek` doldurulur.
7. **İlk hedef:** aynı fikstürde Zeek 13 kayıt (11 normalize), 6 conn community-id; Windows Suricata koşusuyla birleşince 24 olay ve 6 ortak akış.

---

## Test sonuçları

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` (tümü) | **243/243 PASS** (Faz 2: 227; +16 yeni test) |
| — `test_native_suricata.py` | 31 PASS: 21 gerçek motor gerektirmeyen + **10 gerçek motor** (`test_real_engine_*`) |
| `apps/ingest` birim | 350 PASS, 1 skip |
| `apps/api` birim | 87 PASS (182 entegrasyon testi Docker gerektiriyor, çalıştırılmadı) |
| schema / detector / correlator | 156 PASS |
| `ruff` (yeni ve değişen Python dosyaları) | PASS |

**Gerçek ve mock ayrımı:**
- `test_real_engine_*` testleri bu makinedeki pinned `suricata.exe` ile çalışıyor; ikili yoksa **atlanıyor**, sahte sonuç üretilmiyor.
- `test_adapter_*` ve `test_profile_*` motor çalıştırmıyor.
- `test_recorded_*` 14 Kasım'daki gerçek konteyner koşusunun kayıtlı çıktısını kullanıyor.

**Yeni testler:**
- Profil hash'leri; Docker profil hash'leri.
- Değişen veya eksik profil dosyasında ret (5 dosya).
- Yalnız offline komut; motor mesajı ayrıştırma.
- Stok değişkenlerin ve bölümlerin korunması; profilin stoktan yeniden üretilebilmesi.
- Gerçek motorla: `check_config` PASS, 27 değişkenin çözülmesi, Docker kusurunun kaydı, değişen profilde motor başlamadan ret, manifest `config` bloğu ve konsolda `E:` olmaması.

## Güvenlik kontrolleri

| Sınır | Durum |
|---|---|
| Fiziksel Wi-Fi yakalaması, tarama, DDoS | Yok. Yalnız `-r` ve `-T` |
| Docker / WSL | Başlatılmadı |
| AFET360, S | Dokunulmadı |
| Yönetici yetkisi gerektiren işlem | Yok (Program Files yalnız okundu) |
| Docker yapılandırması | Değişmedi (hash'ler doğrulandı) |
| Büyük kural seti indirmesi, canlı izleme | Yok. ET Open için yalnız HTML sayfaları okundu |
| Sistem PATH'i, RAM eşikleri | Değişmedi |
| ZIP'ler | Üretilmedi veya değiştirilmedi |
| Süreçler | Testlerden sonra çalışan `suricata.exe` yok |
| Git | Commit/push yok |

**Değişen dosyalar** (commit yok):
- yeni: `sensors/suricata-windows/` (profil, yardımcı dosyalar, `build_profile.py`, `validation/vars-coverage.rules`, README)
- değişen: `deploy/professional-live/native_suricata.py`, `deploy/professional-live/test_native_suricata.py`
- rapor: bu dosya
- kanıt: `docs/evidence/suricata-windows-phase2b/`

Faz 1 ve Faz 2 değişiklikleri de hâlâ commit edilmemiş duruyor.
