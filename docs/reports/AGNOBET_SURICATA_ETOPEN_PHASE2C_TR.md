# AĞNÖBET — Suricata Faz 2C: Güvenlik Checkpoint'i + ET Open Uyumluluğu ve Çevrimdışı Doğrulama

**Tarih:** 2026-12-09
**Dal:** `checkpoint/final-completion-phase1`
**Kapsam:** Yalnızca çevrimdışı. Fiziksel yakalama, PortScan, saldırı, Docker/WSL, yeni ZIP ve push yok.
**Kanıt klasörü:** `docs/evidence/suricata-etopen-phase2c/`

## Özet

- Faz 1–2B çalışması güvenlik taramasından ve testlerden geçti; **`01f36e9`** commit'iyle kayda alındı. Push yapılmadı.
- **İndirme:** ET Open, suricata-update'in Suricata 8.0.8 için kendi ürettiği resmî adresten indirildi (ruleset sürümü 11352). MD5 eşleşti; SHA-256 kaydedildi.
- **Ayrı deneysel paket:** Yüksek güvenli malware/C2, exploit/saldırı ve DNS göstergelerinden oluşuyor (17.361 kural).
- **Gerçek motor sonucu:** 17.361 kuralın tamamını yükledi; 0 reddedilen, 0 hata, 0 uyarı. Tepe bellek 466 MiB.
- **Sınır payı dar:** Doğrulanmış 512 MiB iş nesnesi sınırının altında, ama pay yalnızca ~46 MiB.
- **Tam set sınırı aşıyor:** ET'nin varsayılan etkin setinin tamamı (53.209 kural) 512 MiB'ye sığmadı. Motor iş nesnesinin içinde `Out of memory` ile kendiliğinden durdu. Güvenlik kapısı beklendiği gibi çalıştı ve gevşetilmedi.
- **Fikstür PCAP** (deneysel paket + fikstür kuralı):
  - 13/13 kayıt, 1 uyarı (SID 9000001), 0 içerik farkı.
  - ET kuralları bu zararsız sentetik trafikte **hiç uyarı üretmedi**. Bu beklenen bir sonuç; ama kuralların gerçek bir saldırıyı yakaladığına dair **henüz kanıt yok**.
- **Değişmeyenler:** Doğrulanmış Windows profili, Docker profili, 4M kabul kanıtları ve ZIP'ler. 31 gerçek motor testi ve 243 testlik süit yeniden geçti.

---

## 1. Commit hash'i

| Alan | Değer |
|---|---|
| Commit | **`01f36e9`** `feat(ids): native Windows Suricata 8.0.8 offline engine with pinned config profile` |
| Üst commit | `105f5c8` (v1.2.4 teslim adayı, değişmedi) |
| Yazar | Önceki checkpoint'lerle aynı kimlik, komut satırında `-c` ile verildi. Global git yapılandırması değiştirilmedi. |
| İçerik | 47 dosya, +4538 / −5 satır. Kaynak kod (`normalize.py`, `soc_engine.py`, `native_suricata.py`), testler, `sensors/suricata-windows/*`, Faz 1, 2 ve 2B raporları, maskelenmiş kanıtlar |
| Push | **Yapılmadı** |

**Güvenlik kontrolleri (commit öncesi):**
- **gitleaks 8.30.0** (`--redact`), commit'e giren 47 dosyanın kopyasında: **0 bulgu**.
- **Özel desen taraması:** e-posta, kullanıcı adı, parola, token, anahtar ve özel yol yok. Yerel yollar `%USERPROFILE%` ile maskelendi. Kanıtlardaki IP'ler yalnızca sentetik `10.20.0.x` adresleri ve yapılandırmadaki RFC1918 ağları.
- **Dışarıda bırakılanlar:** PCAP, ZIP, MSI, exe, veritabanı, geçici profil ve önbellek commit'e girmedi.
- **Testler:**
  - Windows çalışma zamanı (`professional-live`): 243 geçti.
  - ingest: 350 geçti, 1 atlandı.
  - API birim: 87 geçti.
  - şema/dedektör/korelasyon: 156 geçti.
  - ruff temiz.
- **Satır sonu kontrolü:** `.gitattributes` metni LF tutuyor. Temiz bir klonda sabitlenmiş profil ve kural hash'leri çalışma kopyasıyla birebir aynı.

> Faz 2C'nin kendi çıktıları (bu rapor ve `docs/evidence/suricata-etopen-phase2c/`) henüz **commit edilmedi**. Görev yalnızca 1. adımda commit istiyordu.

## 2. ET Open kaynağı ve lisansı

**Kaynağın belirlenmesi.** Adres tahmin edilmedi; aracın kendi kuralından çıkarıldı:
- OISF'in suricata-update indeksi (`https://www.openinfosecfoundation.org/rules/index.yaml`, `et/open`) şu adres şablonunu veriyor: `https://rules.emergingthreats.net/open/suricata-%(__version__)s/emerging.rules.tar.gz`.
- suricata-update kaynak kodu (`suricata/update/sources.py`, `DEFAULT_ETOPEN_URL`; `main.py` `load_sources()`) `__version__` değerini motorun `major.minor.patch` sürümüyle dolduruyor. Suricata 8.0.8 için sonuç `.../open/suricata-8.0.8/emerging.rules.tar.gz`.

**İndirilenler:**
- `emerging.rules.tar.gz` (5.695.896 bayt)
- `emerging.rules.tar.gz.md5`
- `version.txt`

Yalnızca HTTPS kullanıldı; boyut sınırı uygulandı.

**Kimlik bilgileri:**

| Alan | Değer |
|---|---|
| Ruleset sürümü (`version.txt`) | `11352` (2026-12-08T23:24:32Z) |
| Yayımlanan MD5 | `4f7a5f93353a52d878a2f727bec09657`, hesaplanan değerle **eşleşti** |
| SHA-256 (yerel olarak hesaplandı; ET yayımlamıyor) | `de3a777b82e46b814e5cfc44fa6b17d97c8a4b9338ffc46fe9f5be953884e52f` |

**8.0.8 ve 7.0.3 dizinleri aynı içeriği sunuyor.** ET'nin genel dizin listesinde yalnızca `suricata-5.0/` ve `suricata-7.0.3/` görünüyor, `suricata-8.0.8/` adresi yine de HTTP 200 dönüyor. İki adres de aynı içeriği sunuyor: aynı ETag (`6b1891b0-56e998`), aynı MD5, aynı `version.txt`. Yani ET, Suricata 8 için ayrı bir derleme yayımlamıyor; 7.0.3 derlemesini sunuyor. Bu nedenle uyumluluk ancak gerçek motorla ölçülerek gösterilebilir (§3).

**Lisans.**
- Indeksteki `license: MIT` etiketi, arşivin kendi `LICENSE` dosyasıyla çelişiyor. Bağlayıcı olarak arşivdeki dosya esas alındı. Bu dosyaya göre:
  - SID 1–3464 ve 100000000–100000908: GPLv2.
  - SID 2000000–2799999: Emerging Threats, BSD lisansı (© 2003-2026 Emerging Threats; yeniden dağıtımda telif bildirimi korunmalı).
  - SID 2800000–2900000: ETPRO lisansı.
- **Deneysel paketteki 17.361 kuralın tamamı BSD aralığında** (SID 2000565–2527021). GPL ve ETPRO aralığından kural yok.
- Paket dosyasının başlığına kaynak, sürüm, arşiv SHA-256'sı ve BSD/ET LICENSE atfı yazıldı.
- Kurallar **depoya alınmadı**; yalnızca manifestleri ve hash'leri kanıt olarak tutuluyor.

**suricata-update durumu:**
- Bu makinede **kurulu değil**: PATH'te yok, MSI kurulumunda yok, Python ortamlarında `suricata` modülü yok.
- Kurulmadı. İndeks ve kaynak kod yalnızca adresi belirlemek için okundu.
- Kategori seçimi ve birleştirme, depo dışındaki küçük, denetlenebilir betiklerle yapıldı (`scripts/select_rules.py`).
- Not: GitHub'daki son sürüm 1.3.6, PyPI sayfası 1.3.3 gösteriyor; Windows desteği iki sayfada da belirtilmiyor.

## 3. Suricata 8.0.8 uyumluluğu

Ölçüm Windows'ta kurulu, hash'i sabitlenmiş Suricata 8.0.8 ile yapıldı. Değiştirilmemiş `agnobet-windows-offline.yaml` kullanıldı; yalnızca `-S` ile farklı bir kural dosyası verildi.

| Test | Yüklenen | Reddedilen | E / W | Sonuç |
|---|---:|---:|---|---|
| Deneysel paket, `-T --init-errors-fatal` | **17.361** | **0** | 0 / 0 | **PASS** |
| ET varsayılan etkin set (53.209), `-T` | 53.200 | **9** | 19 E | FAIL: `unknown rule keyword 'file.magic'` |
| Aynı set, `file.magic` kuralları çıkarılmış (53.200) | 53.200 | 0 | 2 E | FAIL: 512 MiB içinde `Out of memory` (§6) |

**Reddedilen 9 kuralın nedeni.**
- Hepsi `file.magic` anahtar kelimesini kullanıyor. Bu kelime libmagic gerektiriyor; Windows MSI derlemesinde `Libmagic support: no` (Faz 2 `build-info.txt`).
- Kurallar `emerging-exploit` ve `emerging-hunting` dosyalarında. SID'ler: 2065690 ve 2064945–2064952 (TAR/ZIP Zip Slip ile 7-Zip CVE-2023-31102).
- Bu bir sürüm uyumsuzluğu değil, **Windows derlemesinin bir özellik eksiği**. Deneysel pakette bu kurallardan **hiçbiri yok**.

**Diğer kontroller:**
- **Eksik değişken yok.** Windows profili 15 adres ve 12 port grubunu taşıyor. Hiçbir koşuda `undefined variable` veya adres/port hatası çıkmadı.
- **Desteklenmeyen protokol:**
  - Paket ve tam set için protokol ayrıştırma hatası yok.
  - ET'nin `emerging-scada` kuralları (90 etkin) `modbus/dnp3/enip` uygulama katmanı anahtar kelimelerini **kullanmıyor**; `tcp`, `http` ve `tls` kuralları.
  - Faz 2B'de görülen 18 ICS hatası Suricata'nın kendi `*-events.rules` dosyalarına ait. O ayrıştırıcılar stok yapılandırmada kapalı ve kapalı kalıyor.
- **Sınıflandırmalar:** Paketteki bütün `classtype`'lar profilin `classification.config` dosyasında tanımlı. ET'nin dosyasında ek olarak yalnızca `inappropriate-content` var; paket bunu kullanmıyor. Profil dosyası değiştirilmedi.

**Sonuç.** ET Open 11352, Suricata 8.0.8 Windows motorunda sözdizimi açısından uyumlu: 53.209 kuraldan 53.200'ü yüklendi, 9'u libmagic eksikliği nedeniyle reddedildi. Tam setin bütün halinde kullanılabilmesinin önündeki engel **bellek**.

## 4. Seçilen kategoriler

Seçim dosya adına göre değil, **kural düzeyinde** yapıldı. ET'nin kendi metadata alanları kullanıldı (`scripts/select_rules.py`).

**Kural:** Kural varsayılan olarak etkin olmalı ve iki koşuldan birini sağlamalı:
- `confidence High` ve `signature_severity Major|Critical`, **ya da**
- C2 IP listesi (`botcc`, `threatview_CS_c2`).

Ardından **flowbits kapanışı** uygulandı: seçilen bir kuralın beklediği flowbit'i ayarlayan kural da pakete eklendi. Çözülemeyen flowbit kalmadı (0 kural düşürüldü).

| Kaynak dosya | Seçilen | Gerekçe |
|---|---:|---|
| `emerging-malware` | 15.769 | Malware ve C2 göstergeleri (+29 flowbit ayarlayıcısı) |
| `emerging-exploit` | 831 | Bilinen zafiyet istismarı (+7 ayarlayıcı) |
| `emerging-attack_response` | 487 | Başarılı ele geçirme sonrası yanıtlar |
| `emerging-web_server` | 117 | Web sunucusuna yönelik saldırılar |
| `emerging-current_events` | 49 | Güncel kampanyalar |
| `emerging-shellcode` | 24 | Shellcode bayt kalıpları |
| `threatview_CS_c2` / `botcc` | 22 / 5 | Cobalt Strike ve botnet C2 IP adresleri |
| `emerging-coinminer` | 17 | Madenci havuzu ve stratum |
| `emerging-dns` | 6 | DNS tabanlı tehdit göstergeleri |
| `emerging-info` / `emerging-hunting` | 29 / 5 | **Yalnızca flowbit ayarlayıcıları.** 24'ü `noalert`, kendi başına uyarı üretmiyor. |
| **Toplam** | **17.361** | SHA-256 `d532d338…ea4f`, 12.021.108 bayt |

**Başlangıçta kapalı tutulanlar:**
- `scada`
- `info` (ayarlayıcılar hariç), `hunting` (ayarlayıcılar hariç)
- `policy`, `user_agents`, `games`, `chat`, `p2p`, `dyn_dns`, `tor`, `inappropriate`
- `adware_pup`, `phishing`, `exploit_kit`, `web_specific_apps`, `web_client`, `scan`, `dos`
- IP itibar listeleri: `ciarmy`, `compromised`, `drop`, `dshield`
- `deleted`, `retired`

**Kuralların gerçekte ne algıladığı.** Kategori adına göre değil, kural gövdesine göre sayıldı (`what-detects.json`):

| Algılama biçimi | Kural |
|---|---:|
| DNS sorgusunda bilinen kötü amaçlı/C2 alan adı (`dns.query`) | ~6.245 |
| TLS SNI'da bilinen C2 alan adı (`tls.sni`) | ~4.625 |
| HTTP C2 check-in, yük indirme, User-Agent ve istek kalıbı | ~4.233 |
| Kötü amaçlı TLS sertifikası alanları (abuse.ch, APT sertifikaları) | ~992 |
| Protokolden bağımsız TCP/UDP yük imzası (C2 protokolü, exploit baytı) | ~954 |
| RDP, SMTP, FTP, SSH, SMB, ICMP ve diğerleri (ör. sahte RDP alan adları, SSH C2 banner'ları, Exim RCE) | ~277 |
| Yalnızca IP'ye dayalı kurallar (motor sayımı) | 27 |

`classtype` dağılımı:
- `domain-c2` 7.000, `trojan-activity` 6.648, `command-and-control` 2.102
- `attempted-admin` 649, `web-application-attack` 159
- 614 kural CVE referansı taşıyor.

**Dürüst değerlendirme:**
- Paketin büyük kısmı (~11.000 kural) **alan adı tabanlı gösterge (IOC)**. Bunlar ancak trafik bu alan adlarına giderse tetiklenir.
- Göstergelerin bir kısmı eski: 2010–2019 arasında oluşturulmuş 2.020 kural var. Bunlar düşük maliyetli ama zamanla değeri azalan imzalar.
- Gerçek davranış ve exploit imzaları daha az: exploit, attack_response, web_server ve shellcode yaklaşık 1.450 kural.
- Bu fazda kuralların gerçek kötü amaçlı trafiği yakaladığı **gösterilmedi**. Yalnızca izin verilen zararsız fikstür işlendi (§7).

## 5. Yüklenen ve reddedilen sayılar

| Küme | Kural satırı | Yüklenen | Başarısız | Atlanan | İmza (motor) | IP-only / payload / app-layer |
|---|---:|---:|---:|---:|---:|---|
| Deneysel paket | 17.361 | **17.361** | **0** | 0 | 17.363 | 27 / 1.255 / 16.075 |
| Fikstür + paket (analiz) | 17.363 | tümü | 0 | 0 | — | — |
| ET varsayılan etkin (tam) | 53.209 | 53.200 | 9 (`file.magic`) | 0 | — | — |
| Tam set, `file.magic` olmadan | 53.200 | 53.200 | 0 | 0 | 53.205 | 1.325 / 4.550 / 47.287 |

**Arşiv envanteri** (`rule-inventory.json`): 61 dosya, 58,3 MB açılmış. 53.209 etkin ve 19.521 varsayılan olarak yorum satırına alınmış kural var. Arşivden çıkarma sırasında **reddedilen üye yok**: güvenli açıcı mutlak yol, `..` ve link içeren üyeleri reddediyor, böyle bir üye bulunmadı.

## 6. RAM ve disk bütçesi

**RAM.** Ölçüm `suricata.exe` tanıtıcısı üzerinden `GetProcessMemoryInfo` ile yapıldı. Hepsi 512 MiB'lik, kapanınca süreci öldüren (kill-on-close) Job Object içinde:

| Koşu | Tepe çalışma kümesi | Tepe commit | Sonuç |
|---|---:|---:|---|
| Yalnızca fikstür kuralları (Faz 2B referansı) | 52,5 MiB | 43,9 MiB | — |
| Deneysel paket `-T` | **466,2 MiB** | 465,0 MiB | PASS |
| Fikstür + paket, fikstür PCAP'i (`-r`) | **466,4 MiB** | 464,6 MiB | PASS |
| Tam set, `file.magic` olmadan (53.200) | 500,4 MiB | **521,1 MiB** | Motor iş nesnesi içinde `SCRealloc failed … Out of memory. The engine cannot be initialized` mesajıyla **kendiliğinden durdu**. Arkada süreç kalmadı. |

**Değerlendirme:**
- Bellek kural sayısıyla birlikte artıyor; maliyetin büyük kısmı tespit motorunun kurulumundan geliyor. Fikstür PCAP'i bu değere fark edilir bir şey eklemedi.
- Deneysel paket sınıra **~46 MiB pay** bırakıyor. Canlı trafikte akış ve stream tabloları büyüyeceği için bu pay **canlı kullanım için yetersiz** (§10).
- 512 MiB sınırı, HOST_RESERVE 2048 ve COMMIT_RESERVE 1024 **değiştirilmedi**. Sınır aşıldığında güvenli durma, tam set ile gerçek olarak gösterildi.

**Disk.** Hepsi depo dışında, `%LOCALAPPDATA%\AgNobet\suricata-etopen\11352\` altında:

| Bölüm | Boyut |
|---|---:|
| `download/` (arşiv, md5, version) | 5,5 MiB |
| `extracted/` (61 dosya) | 56 MiB |
| `pack/` (paket, fikstür+paket, manifest) | 23 MiB |
| `runs/` | 46 KiB |
| **Toplam** | **~85 MiB** |

Bütçe ölçümü için oluşturulan iki geçici tam set dosyası (70 MiB) SHA-256'ları `SHA256SUMS.txt`'ye yazıldıktan sonra silindi.
- **SHA-256 manifestleri:**
  - Yerel depo: `SHA256SUMS.txt` (depodaki kopyası `sha256sums-local-store.txt`).
  - Açılan 61 dosya: `extract-manifest.json`.
  - Paket: `pack-manifest.json`.
- **Depoya eklenen kanıt:** 174 KiB. Kural metni yok; yalnızca fikstür koşusunun 13 kayıtlık EVE çıktısı var.

## 7. Gerçek motor sonuçları

**Fikstür analizi.**
- **Komut:** `-c agnobet-windows-offline.yaml -S agnobet-fixture+etopen-experimental.rules --init-errors-fatal --runmode single -r capture.pcap -l …`. Canlı arayüz bayrağı yok.
- **Girdi:** Fikstür PCAP'i, `write_fixture` ile yeniden üretildi; SHA `4ee8ebdd…6cf88c`, 36 paket.
- **Paket dosyası:** Fikstür kuralı + ET paketi, SHA-256 `feba625e…c8ef`.

| Ölçüt | Sonuç |
|---|---|
| Çıkış kodu / süre | `0x0` / 2,79 s |
| Motor hataları | 0 |
| Motor uyarıları | Yalnızca bilinen zararsız `W: suricata: setrlimit unavailable.` |
| EVE kayıtları | 13: dns 4, flow 6, http 1, ssh 1, alert 1 |
| Uyarılar | **1**: SID 9000001 `AGNOBET FIXTURE canary URI`, 10.20.0.10:41000 → 10.20.0.80:80 |
| ET uyarısı | **0** |

**Neden ET uyarısı yok.** Fikstür kasıtlı olarak zararsız. İçinde yerel `10.20.0.x` adresleri, bir canary URI'si, DNS sorguları ve bir SSH banner'ı var; hiçbiri ET'nin alan adı, IP veya içerik göstergelerine uymuyor. Ek uyarı çıkmaması **yanlış pozitif olmadığını** gösteriyor. ET kurallarının **gerçek pozitifleri yakaladığını göstermiyor**.

**Ingest ve kaynak etiketleri** (`ingest-check.txt`, `normalize_suricata`):
- 13 olay üretildi, reddedilen yok.
- Tür dağılımı: `flow` 6, `dns` 4, `ids_alert` 1, `http` 1, `ssh` 1.
- 13 olayın tamamı `origin = lab_simulation`, `producer = suricata-offline` olarak etiketlendi.
- `ruleset = agnobet-fixture+etopen-experimental-v1` alanı bütün olaylarda taşındı.
- Çevrimdışı normalleştirici canlı veya dış etiketi reddetmeye devam ediyor (Faz 1 korumaları).

**Üretim adaptörüne dokunulmadı.** `native_suricata.analyze()` yalnızca sabitlenmiş fikstür kuralını kabul ediyor. Deneysel koşu ayrı bir kanıt betiğiyle yapıldı (`scripts/run_experimental.py`). Betik aynı exe hash'i, aynı profil pin'leri, aynı komut kurucu, aynı 512 MiB iş nesnesi ve aynı zaman aşımını kullanıyor. SOC çalışma zamanına bir manifest **yayımlanmadı**.

## 8. 13/13 referansının korunması

**Deneysel paketli koşu, 14 Kasım konteyner referansına karşı** (`compare-etopen-vs-nov14.txt`):
- 13/13 kayıt eşleşti: beşli bağlantı tanımı (5-tuple) ve UTC zaman damgasıyla.
- Koşuya özgü alanlar çıkarıldıktan sonra **0 içerik farkı**.
- 6 akışın community ID'si ve bütün kayıtlarınki eşit.
- `flow_id`'ler beklendiği gibi farklı (koşuya özgü); her kayıt kendi akışına bağlı.
- Uyarı sayısı değişmedi: **eski 1 uyarılık referans korunuyor**. Uyarı sayısı artmadığı için, hangi kuralın farka yol açtığını açıklamaya gerek kalmadı.

**Değişmemiş profil** (`agnobet-suricata-windows-offline-v1`):

| Dosya | SHA-256 (ilk 16) |
|---|---|
| `agnobet-windows-offline.yaml` | `42689462fa88a408` (değişmedi) |
| `classification.config` | `54c5b94ba7cb7e13` (değişmedi) |
| `reference.config` | `5b911ec14b8138eb` (değişmedi) |
| `threshold.config` | `bed55a0e5e31f01b` (değişmedi) |
| `agnobet-fixture.rules` | `502d69d60071ccc7` (değişmedi) |
| Docker `agnobet-overrides.yaml` | `a3afd2a8a67ce580` (değişmedi) |

- `git status`: depodaki izlenen dosyalarda değişiklik yok. Yalnızca yeni rapor ve kanıt klasörü eklendi.
- `test_native_suricata.py`: **31/31 geçti**, 10 gerçek motor testi dahil (motor kurulu olduğu için hiçbiri atlanmadı). Doğrulanan:
  - pin kontrolü ve config testi
  - değişken kapsamı
  - Docker kusuru
  - düzenlenmiş profilin reddedilmesi
  - 14 Kasım EVE eşleşmesi
  - ingest sözleşmesi
  - uyarı → olay → kanıt zinciri
  - arkada süreç kalmaması
- `professional-live` süiti: **243/243**.
- Önceki 19.259 paketlik Docker kabul kanıtlarına ve Windows ZIP'lerine dokunulmadı.

## 9. Kalan Docker config kusuru

Durum değişmedi; bilerek dokunulmadı.
- **Kusur:** `sensors/suricata/agnobet-overrides.yaml` dosyası `--include` ile yükleniyor. Dosyadaki `vars:` bloğu stok yapılandırmadaki `vars` düğümünü **bütünüyle değiştiriyor**. Sonuçta 12 port grubu ve stoktaki diğer adres grupları kayboluyor.
- **Etkisi:** Değişken kapsama kurallarıyla `-T` çalıştırıldığında 54 `E:` satırı çıkıyor.
- **ET Open açısından:** Bu profil ET Open ile kullanılırsa `$HTTP_PORTS`, `$DNS_SERVERS`, `$SMTP_SERVERS` gibi değişkenlere bağlı birçok kural **yüklenmez**. Docker hattına ET Open eklenmeden önce bu kusur giderilmeli.
- **Neden düzeltilmedi:** Dosya, `scripts/v1_local_acceptance.py` `CONFIG_DIGESTS` içinde 4M (19.259 paket) kabulüne sabitlenmiş (overrides `a3afd2a8…`, rules `502d69d6…`).
- **Düzeltme yolu:**
  1. Windows profilindeki yöntem uygulanır: stok yaml'dan türetilmiş tam bir profil kullanılır, yalnızca hedefli düzenlemeler yapılır.
  2. Pin yeniden hesaplanır.
  3. 4M kabulü Docker'da yeniden koşulur.
  4. Kusuru belgeleyen `test_real_engine_known_defect_docker_profile_drops_stock_variables` testi tersine çevrilir.
- Bu işlem Docker başlatmayı gerektirdiği için bu fazın kapsamı dışında.

## 10. Canlı entegrasyon koşulları

ET Open, aşağıdakiler sağlanmadan SOC'a veya canlı izlemeye **bağlanmamalı**:

1. **Bellek payı.** Paket şu an 466 / 512 MiB kullanıyor. Canlı akış ve stream tabloları için ölçülmüş bir pay gerekiyor. Seçenekler:
   - Paketi daraltmak: eski alan adı IOC'lerini (2010–2019) ve `updated_at` alanı eski kuralları çıkarmak.
   - `detect.profile` / `sgh-mpm-context` ayarlarını ayrı bir profil sürümünde, ölçerek denemek. Hyperscan olmadığı için `ac-ks` değerlendirilmeli.
   - Sınırı yükseltmek: **yalnızca kullanıcı kararıyla** ve host RAM kapıları korunarak.
2. **Gerçek pozitif doğrulaması.** Seçilen imzaların gerçekten tetiklendiğini gösteren, **izin verilmiş ve zararsız** test PCAP'leri gerekiyor. Örnekler: yalnızca IOC alan adına yapılan DNS sorgusu, sentetik HTTP User-Agent. Bunlar yerel olarak üretilmeli; dışarıya trafik gönderilmemeli. Bu fazda yalnızca fikstür işlenebildiği için yapılmadı.
3. **Gürültü taban çizgisi.** İzin verilen, zararsız bir kayıt üzerinde yanlış pozitif oranı ölçülmeli. `domain-c2` kurallarındaki paylaşımlı barındırma ve CDN alan adları özellikle incelenmeli.
4. **Adaptör desteği.** `native_suricata` şu an tek ve sabit bir kural dosyası kabul ediyor. Yapılması gerekenler:
   - İkinci, sabitlenmiş bir kural paketi tanımı: SHA-256, ET sürümü, manifest.
   - Manifestte `ruleset: etopen-experimental-v1@sha256:…` etiketi.
   - Değişmiş veya eski paketin reddedilmesi.
   - Bunlar için birim testleri.
5. **Güncelleme süreci.** ET hafta içi her gün güncelleniyor. Yeni sürüm otomatik yüklenmemeli; her sürüm için şu döngü izlenmeli:
   1. indir ve MD5 doğrula
   2. SHA-256 manifesti oluştur
   3. `-T` ile config testi yap
   4. bellek ölçümü yap
   5. fikstürde 13/13 kontrolü yap
   6. ancak bunlardan sonra sabitle
   - İstek limitine (HTTP 429) uyulmalı.
6. **Lisans atfı.** Paket dağıtılacaksa ET BSD telif bildirimi ve LICENSE dosyası korunmalı. GPL ve ETPRO aralığındaki kurallar paketten dışarıda tutulmalı (şu an 0 adet).
7. **Kaynak etiketi.** Canlı kullanımda olaylar `live_*` kaynak etiketlerini ancak ayrı ve onaylanmış bir canlı yakalama fazında alabilir. Bu fazdaki her şey `lab_simulation` olarak etiketli.
8. **libmagic eksikliği.** `file.magic` kullanan kurallar (9 adet) Windows MSI derlemesinde çalışmaz. Kalıcı olarak hariç tutulmalı ve bu belgelenmeli.

## 11. Sonraki Zeek kurulum adımları

Zeek şu an Windows'ta çalışmıyor. Analiz manifestinde `zeek: not_run` olarak kaydediliyor; sürüm uydurulmuyor.

**Önerilen sıra.** Her adım ayrı onay gerektirir.

1. **Resmî kaynak araştırması (indirme yok).**
   - zeek.org ve GitHub `zeek/zeek` sürüm sayfalarından şunlar okunmalı:
     - Windows için resmî ikili paket olup olmadığı
     - kaynaktan derleme desteğinin durumu ve hangi sürümle geldiği
     - desteklenen çevrimdışı mod (`zeek -r`)
     - imza ve sağlama toplamı bilgisi
   - Sürüm numarasından adres tahmin edilmemeli.
2. **Seçenek değerlendirmesi:**
   - a) Resmî bir Windows ikilisi varsa: Suricata'daki gibi imza/hash doğrulaması, depo dışında kurulum ve hash ile sabitleme.
   - b) Yalnızca kaynaktan derleme varsa: derleme araç zinciri, disk ve süre maliyeti çıkarılıp kullanıcıya sunulmalı.
   - c) Mevcut Docker Zeek imajı: Docker/WSL başlatmayı gerektiriyor; ayrı onay ister.
3. **Ön kontroller:** disk, RAM (HOST_RESERVE ve COMMIT_RESERVE korunarak), Npcap'e ihtiyaç olmadığının doğrulanması (`-r` ile çevrimdışı okuma), servis kurulmaması ve PATH değiştirilmemesi.
4. **Çevrimdışı profil:**
   - `local.zeek` için sabitlenmiş, en küçük bir profil.
   - Yalnızca sözleşmedeki log akışları: `conn`, `dns`, `http`, `ssl`, `ssh`, `notice`, `weird`.
   - JSON çıktı.
   - Zeek 9'da sözleşme dışında kalan akışlar zaten atlanıyor (Faz 1 testi).
5. **Gerçek motor kabulü:**
   - Fikstür PCAP'inin 14 Kasım Zeek referansıyla UTC karşılaştırması: uid koşuya özgü, community ID eşit olmalı.
   - Ingest sözleşmesi: `zeek-offline` producer, `lab_simulation`.
   - Suricata ile aynı akışın ayrı kayıtlar olarak kalması (Faz 1 testi).
6. **Adaptör:**
   - `native_suricata` ile aynı korumalara sahip bir `native_zeek`: hash pin, iş nesnesi, zaman aşımı, yalnızca çevrimdışı kaynak etiketleri.
   - Manifestte `zeek.status = succeeded` ancak gerçek koşudan sonra yazılmalı.

---

### Kanıt dosyaları (`docs/evidence/suricata-etopen-phase2c/`)

| Dosya | İçerik |
|---|---|
| `sha256sums-local-store.txt` | İndirilen arşiv, paket ve bütçe dosyalarının SHA-256'ları |
| `extract-manifest.json` | Açılan 61 dosyanın boyutu ve SHA-256'sı; reddedilen üye listesi (boş) |
| `pack-manifest.json` | Paket tanımı: kaynak, sürüm, seçim kuralı, kategori gerekçeleri, sayılar, SHA-256 |
| `rule-inventory.json` | Bütün kural dosyalarının etkin/kapalı sayıları, confidence/severity dağılımları ve flowbit haritası |
| `what-detects.json` | Paketin algılama biçimine göre dökümü ve örnek mesajlar |
| `config-test-pack.log` | Paketin `-T --init-errors-fatal` konsol çıktısı ve motor logu |
| `budget-tests.txt` | Tam set testleri ve bütün tepe bellek ölçümleri |
| `run-fixture-etopen/` | Fikstür koşusunun `eve.json`, `summary.json` ve konsol logu |
| `compare-etopen-vs-nov14.txt` | 14 Kasım referansıyla karşılaştırma |
| `ingest-check.txt` | `normalize_suricata` sözleşme ve etiket kontrolü |
| `scripts/` | `extract.py`, `inventory.py`, `select_rules.py`, `config_test.py`, `run_experimental.py`, `what_detects.py`, `ingest_check.py` |

**Bu fazda yapılmayanlar:** fiziksel yakalama, PortScan veya saldırı, Docker/WSL, AFET360/S değişikliği, RAM/disk kapılarını gevşetme, ZIP oluşturma veya değiştirme, push, suricata-update kurulumu, SOC'a ET manifesti yayımlama.
