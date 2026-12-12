# AğNöbet — Faz 4E: Bağımsız IDS Doğrulama ve Sürüm Hazırlığı

Tarih: 2026-12-12 · Dal: `checkpoint/final-completion-phase1` · Temel commit: `84a30b34ad4db55853a9e559a5021a6b671f6703`

Bu faz yalnız okuma ve inceleme içerir.
- Yeni veri indirilmedi.
- Suricata, Zeek, WSL ve Docker başlatılmadı.
- Yakalama ve PortScan yapılmadı.
- `lab_live` anahtarları kapalı kaldı.
- Canlı kurallara, gerçek kabul profiline ve USB kitine dokunulmadı.
- EXE ve ZIP üretilmedi.
- Commit ve push yapılmadı.

## Özet

| Konu | Sonuç |
|---|---|
| Rev 2 bağımsız doğrulama | **NOT VERIFIED.** Yerelde bağımsız veri yok. Üç açık veri adayı belirlendi; indirme ayrı onay gerektirir. |
| Rev 2 kural bütünlüğü (CRLF/LF) | **PASS.** Tek fark satır sonları; mantıksal kural aynı. BLOCKED değil. |
| Zeek ACL regresyon hazırlığı | Test planı hazır. Canlı doğrulama onay bekliyor. |
| USB Demo Kit | 5 kayıt denetlendi; kapsam önerisi aşağıda. Kit oluşturulmadı. |
| Windows sürüm hazırlığı | **Sürüm engelleri var** (Bölüm 5.4). Paket üretilmedi. |

---

## 1. Rev 2 bağımsız doğrulama — **NOT VERIFIED**

### 1.1 Eğitim/ayar verisi olarak işaretlenen PCAP'ler

Aşağıdaki dosyalar Rev 1 tasarımında, Rev 1 testinde ya da Rev 2 düzeltmesinde görüldü. Bağımsız doğrulamada **kullanılamazlar.**

| Dosya | sha256 | Kaynak | Rolü |
|---|---|---|---|
| `showcase/portscan.pcap` | `6c529ee4…3e84` | CIC-IDS2017, Cuma 2017-07-07 (capture MD5 `7366c552…`) | Rev 1/2 pozitifi; tasarım istatistiği |
| `showcase/ddos.pcap` | `c9890ffa…d974` | CIC-IDS2017, **aynı Cuma kaydı** (`7366c552…`) | Rev 1 FAIL; Rev 2 düzeltmesinin nedeni |
| `showcase/dos.pcap` | `8fa08805…acf4` | CIC-IDS2017, Çarşamba 2017-07-05 (`a8c9cd0e…`) | Rev 1/2 negatifi |
| `data/fixtures/agnobet-lab-fixture.pcap` | `4ee8ebdd…f88c` | Bu repodaki deterministik üreteç | Rev 1/2 benign negatifi |
| `data/e2e-test/fixtures/agnobet-detection-scenarios.pcap` | `30fd99cb…9ed5` | Bu repodaki sentetik senaryo üreteci | Rev 1 tasarımında istatistiği çıkarıldı (70 SYN/10 s, 39 RST+ACK) |

Yerel envanter (`*.pcap`, `*.pcapng`, `*.cap`) ayrıca 13 dosya daha buldu. Bunların hepsi yukarıdaki iki sentetik dosyanın birebir kopyası (`4ee8ebdd…` ve `30fd99cb…`), yani yeni veri değil. Faz 4C canlı lab yakalaması retention gereği güvenli silinmişti, mevcut değil.

Repo dışında, kullanıcının İndirilenler klasöründe 8 küçük PCAP daha bulundu (≤0,2 MB): `ftp_authentication`, `http_authentication`, `http_file_extraction`, `telnet_authentication`, `smtp_packet_analysis`, `voip_packet_analysis`, `reverse_shell_analysis`, `cryptocurrency_transfer_tracking`.
- Adları protokol analizi alıştırmalarını düşündürüyor.
- Kaynakları, lisansları ve etiketleri bilinmiyor.
- Kimlik bilgisi içerebilirler.
- Hiçbiri tarama, DoS ya da DDoS olarak etiketli değil.
- Bu nedenle içerikleri açılmadı ve bağımsız doğrulamaya **uygun sayılmadı.**

### 1.2 Sızıntı ve oturum bölünmesi bulguları

- **Aynı oturumun bölünmesi kanıtlandı.** `portscan.pcap` ile `ddos.pcap` aynı CIC-IDS2017 Cuma kaydından kesilmiş: aynı capture MD5'i, aynı kurban (192.168.10.50), aralarında 35 dakika (`startUtc` 1499451720 ve 1499453820). Rev 1/2 testlerindeki pozitif ve negatif aynı oturumdan geliyor. Bu nedenle Rev 2 sonucu bağımsız sayılamaz.
- **Bütün CIC-IDS2017 kayıtları aynı test yatağından geliyor.** Farklı bir günden alınsa bile ağ, kurban ve araç seti ortak. Bu yüzden başka bir CIC-IDS2017 alıntısı da bağımsız veri sayılmamalı.
- **Sentetik dosyalar bağımsız değil.** İkisi de aynı repo üreteç soyundan geliyor ve biri Rev 1 tasarımında incelendi.
- Sonuç: **Yerelde bağımsız veri yok. VERIFIED sonucu üretilmedi.**

### 1.3 Bağımsız veri adayları (araştırıldı, indirilmedi)

| Aday | Erişim | Lisans | Pozitif | Negatif | Bağımsızlık ve riskler |
|---|---|---|---|---|---|
| **CSE-CIC-IDS2018** (UNB CIC + CSE) | AWS Open Data, `s3://cse-cic-ids2018/`, hesapsız `--no-sign-request` | AWS kaydı lisansı veri sahibine bırakıyor. CIC sayfasındaki koşul indirme anında **doğrulanmalı**; CIC-IDS2017'de "atıfla yeniden dağıtım serbest". | Infiltration günündeki Nmap/portscan; "DDoS+PortScan" senaryosu | DoS-Hulk, GoldenEye, Slowloris günleri; benign zaman pencereleri | Farklı yıl ve AWS tabanlı farklı test yatağı. Aynı araştırma grubundan geldiği için yöntem benzerliği var. Ham PCAP'ler çok büyük ve host başına bölünmüş; resmî etiket CSV'leriyle dar bir pencere seçilmeli. |
| **CTU-13** (Stratosphere Lab, ČVUT) | `mcfp.felk.cvut.cz/publicDatasets/CTU-13-Dataset` | **CC BY** (sürümü kaynakta doğrulanmalı) | Tarama içeren senaryolar, etiketlere göre seçilmeli (**doğrulanmadı**) | Normal ve arka plan trafiği (yalnız başlık PCAP'i) | Farklı kurum, ağ ve yıl. Gizlilik nedeniyle tam PCAP yalnız botnet trafiği için var; normal ve arka plan trafiği yalnız başlık içeriyor ki bu kurala yeterli. Proje CTU-13'ü daha önce başka dedektörler için kullandı, Rev 2 için kullanmadı. |
| **UNSW-NB15** (UNSW Canberra) | `research.unsw.edu.au/projects/unsw-nb15-dataset` (SharePoint) | Akademik araştırmada serbest; **ticari kullanım yazar onayı gerektirir.** Atıf zorunlu. | "Reconnaissance" kategorisi | Normal ve DoS kategorileri | Farklı kurum ve test yatağı (IXIA). **USB kitine ve pakete konamaz.** Yalnız iç doğrulama için uygun. |

Kaynaklar:
- [UNB CIC IDS 2018](https://www.unb.ca/cic/datasets/ids-2018.html)
- [AWS Open Data: CSE-CIC-IDS2018](https://registry.opendata.aws/cse-cic-ids2018/)
- [Stratosphere CTU-13](https://stratosphereips.org/datasets-ctu13)
- [CTU-13 yansısı](https://mcfp.felk.cvut.cz/publicDatasets/CTU-13-Dataset)
- [UNSW-NB15](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

### 1.4 Bağımsız doğrulama protokolü (önerilen, başlatılmadı)

1. **Kuralı önceden dondur.** Veriye bakmadan önce kural Git'teki LF sürümüyle sabitlenir: sha256 `29cd3c16eaeb07bee964c83b324add0667f331a832779ec66d8ec86a0e7f0d4d`. Beklenen sonuçlar yazılı olarak önceden kaydedilir: pozitifte en az 1 alert, her negatifte 0 alert. Test sırasında kural değiştirilmez. Bir FAIL kaydedilir, aynı veriyle "düzeltilip" yeniden koşulmaz.
2. **En az 1 pozitif ve 3 negatif kullan.** Pozitif: etiketli dikey tarama. Negatifler: benign, DoS ve DDoS.
   - Tercihen negatiflerden en az biri pozitiften farklı bir veri setinden gelsin. Örneğin pozitif CSE-CIC-IDS2018'den, benign ve tarama dışı negatifler CTU-13'ten.
3. **Oturumları ayır.** Pozitif ve negatif aynı ham kayıttan (aynı capture hash'i) kesilmez. Her alıntı için şunlar kaydedilir:
   - kaynak URL'si ve indirme tarihi
   - ham dosyanın sha256/MD5 değeri
   - alıntı zaman penceresi ve alıntının sha256 değeri
   - etiketin kaynağı (resmî CSV satırı)
   - lisans metni
4. **Gizliliği koru.** Kural yalnız TCP başlıklarına baktığı için alıntılar yalnız başlık içerecek şekilde kesilir (mevcut `prepare_showcase.header_only` yaklaşımı). Yük verisi tutulmaz.
5. **Mevcut korumalarla çalıştır.** Çalıştırma mevcut onay mekanizmasıyla, yalnız Suricata ile, 512 MiB ve 120 s sınırları içinde yapılır. Sonuç PASS, FAIL ya da NOT VERIFIED olarak raporlanır.
6. **Saklama.** İndirilen ham veri repoya girmez (`/data/` zaten gitignore'da). Yalnız alıntı hash'leri ve sonuç JSON'u kanıt olarak tutulur.

## 2. Kural bütünlüğü — **PASS (yalnız satır sonu normalizasyonu)**

| Dosya | Çalışma kopyası | HEAD blob'u | Fark |
|---|---|---|---|
| `docs/evidence/phase4d-suricata-candidate/agnobet-scan-candidate.rev2.rules` | `9bdb849b…85bd` (24 CRLF) | `29cd3c16…0d4d` (0 CRLF) | Yalnız CRLF → LF |
| `sensors/suricata/rules/candidates/agnobet-scan-candidate.rules` | `9bdb849b…85bd` | `29cd3c16…0d4d` | Yalnız CRLF → LF |
| `agnobet-scan-candidate.rev1.rules` | `1145c47b…` | `1145c47b…` | Yok (LF) |
| `sensors/suricata/rules/agnobet-fixture.rules` (canlı) | `502d69d6…6c82` | `502d69d6…6c82` | Yok (LF; pin `RULES_SHA256` ile aynı) |

**Doğrulamalar:**
- Test edilen bayt dizisinin CRLF'leri LF'ye çevrilince HEAD blob'uyla **birebir** aynı. Tek başına CR yok, BOM yok, satır sonu boşluğu yok.
- Yorum dışındaki kural satırları (2 satır: sid 9000102 ve sid 9000101 rev 2) mantıksal olarak aynı.
- Kanıt kopyası ile aday kural dosyasının HEAD sürümleri aynı.
- Satır sonu dışında fark olmadığı için durum **BLOCKED değil.**

**Kök neden:**
- Repo `.gitattributes` dosyası `* text=auto eol=lf` diyor. Sistem genelinde ayrıca `core.autocrlf=true` var; ama `eol=lf` önce geldiği için checkout LF yapıyor.
- Dosyalar CRLF oldu çünkü Faz 4D'de Windows'ta Python `write_text` ile yeniden yazıldılar.
- Suricata 8.0.8 iki biçimi de hatasız yükledi. Rev 2 CRLF sürümüyle test edildi.

**Dağıtım için önerilen politika:**
1. Kural dosyalarının **kanonik biçimi LF**, kanonik hash'i Git blob'unun hash'i. Rev 2 için bu `29cd3c16eaeb07bee964c83b324add0667f331a832779ec66d8ec86a0e7f0d4d`. Rev 2 ileride canlıya alınırsa `RULES_SHA256` benzeri pin bu değere konmalı.
2. `.gitattributes` dosyasına açık bir satır eklenmeli: `*.rules text eol=lf` (bugün de `*` kuralıyla kapsanıyor, ama açık yazılması niyeti sabitler). Ayrıca kural ve yaml dosyalarında `\r` bulunmasını reddeden küçük bir test eklenmeli.
3. Paketleme kural dosyalarını **çalışma ağacından değil**, pinle karşılaştırılmış baytlardan almalı. `build.py`, `ENGINE_CONFIG_FILES` dosyalarını çalışma ağacından kopyalıyor; kopyalamadan önce pin karşılaştırması yapmalı. Bugün bu kontrol yalnız çalışma zamanında `verify_profile` ile, fail-closed olarak yapılıyor.
4. Kanıt kayıtlarında hem "test edilen bayt" hash'i hem "kanonik LF" hash'i birlikte tutulmalı.
5. Eski kanıtlar değiştirilmedi. Çalışma ağacındaki CRLF kopyalar da yeniden checkout edilmedi; böylece test edilen baytlar yerelde yerinde duruyor.

## 3. Zeek ACL regresyon hazırlığı

**Kod durumu (incelendi):**
- `native_suricata.inherited_staging_dir()`, Zeek çıktısını profilin içinde `.staging-<uuid>` dizininde, ebeveynin miras ACL'iyle hazırlıyor ve çıkışta siliyor.
- Kullanıldığı yerler: `ids_engines.analyze_offline`, `ids_engines._complete_zeek_locked` ve `wsl_zeek.analyze`. `wsl_zeek`'te profil yoksa eski `TemporaryDirectory` yoluna düşülüyor; bu yalnız profilsiz test yolu.
- Hiçbir yerde ACE eklenmiyor, `Everyone` yok.
- Birim ve entegrasyon testleri (`test_staging_acl.py`, 4 test) geçiyor. Ancak bu testler normal kullanıcı oturumunda koştu; yükseltilmiş süreç senaryosu henüz gerçek olarak doğrulanmadı.

**Hedefli doğrulama senaryosu (hazır, başlatılmadı):**

| Adım | Oturum | Ne yapılır | Beklenen |
|---|---|---|---|
| A1 | Yükseltilmiş | `pytest test_staging_acl.py` (motor yok, yakalama yok) | 4/4 PASS. `mkdtemp` kök neden testi korumalı DACL'i yeniden üretir. |
| A2 | Yükseltilmiş | Sahte motorlarla `analyze_offline` (A1'deki dördüncü test) geçici bir profile yazar. Profil, normal kullanıcının `%LOCALAPPDATA%` altında, test için açılmış yeni bir klasörde olur. | `zeek\conn.log` oluşur. |
| A3 | Normal | `icacls <test-profil>\...\zeek` ve `Get-Content ...\zeek\conn.log` | ACE'ler `(I)` (miras) olarak görünür; kullanıcının ACE'si var; `Everyone` yok; okuma başarılı. |
| A4 | Normal | `.staging-*` dizini aranır | Hiç yok. |
| A5 | Normal | Test profili silinir | Yalnız test klasörü gider; gerçek kabul profiline dokunulmaz. |
| B1 | Sonraki onaylı lab kabulünde | Gerçek `lab_live` çalıştırmasından sonra normal oturumdan aynı A3/A4 kontrolleri | Yeni `zeek\` okunabilir; kanıt hash'leri değişmez. |

- **Gerçek Faz 4C kabul profili değiştirilmedi.** O dizin için Faz 4D raporundaki yedekli `icacls /grant "%USERNAME%:(OI)(CI)RX"` önerisi hâlâ geçerli ve kişinin ayrı onayına bağlı.
- A1–A5 için gereken: yükseltilmiş bir PowerShell'de yalnız birim testlerinin çalıştırılması. Motor, ağ ya da yakalama yok.

## 4. USB Demo Kit kontrolü (kit oluşturulmadı, değiştirilmedi)

**Katalog:** `demo_studio.RECORDINGS` içinde 5 kayıt var. Yerel hash'lerin hepsi pinlerle eşleşiyor.

| Kayıt | sha256 | Boyut | Lisans | Gerçek motor sonucu kayıtlı mı? | Kite PCAP olarak uygun mu? |
|---|---|---|---|---|---|
| `lab-fixture` | `4ee8ebdd…` | 3 KB | Proje (deterministik üreteç) | **Evet.** Run `596049a4…`, manifest `28cd570d…` (pin eşleşti), Suricata+Zeek | **Evet** |
| `detection-scenarios` | `30fd99cb…` | 26,4 MB | Proje (sentetik) | **Evet.** Run `ed147e2d…`, manifest `9c36f3ef…` (pin eşleşti), Suricata+Zeek | **Evet** (boyutu dikkate alınmalı) |
| `cicids2017-portscan` | `6c529ee4…` | 143 KB | UNB CIC, atıfla yeniden dağıtım | Yalnız `live_ids_replay` (davranış dedektörü). Suricata/Zeek ürün sonucu **yok**. | **Evet, atıfla.** Yalnız replay sonucu gösterilmeli. |
| `cicids2017-dos` | `8fa08805…` | 27 KB | UNB CIC | Yalnız replay bağlamı. Tespit iddiası yok. | Evet, atıfla, "bağlam" etiketiyle |
| `cicids2017-ddos` | `c9890ffa…` | 1,2 MB | UNB CIC | Yalnız Shadow Mode. Canlı alarm yok. | Evet, atıfla, "Shadow" etiketiyle |

**Kurallar ve uyarılar:**
- `demo/recorded-results.json` pinli (`a3b03083…`) ve yalnız iki sentetik kaydın gerçek motor sonuçlarını içeriyor. Bu doğru: CICIDS alıntıları için Suricata/Zeek "doğrulanmış analiz" gösterilmemeli.
- **sid 9000101/9000102 Rev 2 sonuçları kitte ürün tespiti olarak gösterilmemeli.** Bunlar aday kuralın test kanıtı, canlı kural değil.
- `ddos_friday_extended` (`92d8453a…`, 207.738 paket) yerelde yok. Kite eklenemez; ancak yeniden hazırlanıp hash'i doğrulanırsa değerlendirilebilir.
- UNSW-NB15 ve ileride indirilecek, lisansı doğrulanmamış hiçbir veri kite konmamalı.
- Senaryo 10 ("canlı portscan") için PCAP yok. 4C kabul yakalaması retention gereği silindi. Kitte yalnız rapor ve kanıt JSON'u olarak yer alabilir.
- `build_demo_kit.py` mevcut korumaları doğru uyguluyor:
  - PCAP'ler yalnız `--include-pcap` ile kopyalanıyor.
  - Pin eşleşmeyen kayıt "missing" sayılıyor.
  - Kit uygulama, motor, token ve profil taşımıyor.

## 5. Windows sürüm hazırlığı (EXE/ZIP üretilmedi)

### 5.1 Başlatıcı ve dağıtım

- **Başlatıcı:** `Agnobet-Professional-SOC.cmd`, paketteki `app\python\python.exe -B app\launch.py` komutunu çağırıyor. `build.py` satır sonlarını CRLF'ye normalleştiriyor.
- **Modüller:** `build.py` modülleri açık bir allowlist (`RUNTIME_MODULES`) ile kopyalıyor; Faz 4C/4D modülleri listede. `virtual_lab.py` bilinçli olarak paket dışı. `test_build_runtime_modules.py` geçiyor.
- **Motor yapılandırması:** `ENGINE_CONFIG_FILES` yalnız canlı `agnobet-fixture.rules` dosyasını içeriyor. Aday kural pakete girmiyor.
- **Motorların kendileri pakete girmiyor:**
  - Suricata 8.0.8 imzalı MSI'dan kuruluyor; exe sha `5afc463e…`.
  - Zeek 9.0.2 onaylı WSL içe aktarımından geliyor; imaj `sha256:72ce114e…`.
- **Npcap:** `capture.py` yalnız servisin `Running` olduğunu kontrol ediyor. AdminOnly=1 ve LoopbackSupport=1 gereksinimi kod tarafından denetlenmiyor; yalnız belgelerde var. Hazırlık ekranına salt okunur bir kontrol eklenmesi önerilir (Npcap 1.89 değerleri `WOW6432Node` altında).
- **ids_runs:** Paket, iki sentetik çalıştırmanın manifest ve `.json`/`.log` dosyalarını içeriyor. Bu dosyalarda kullanıcı yolu taraması temiz.

### 5.2 Paket içerik kontrol listesi (kişisel kanıt, token, PCAP ve profil sızıntısına karşı)

**Allowlist (yalnız bunlar):**
- [ ] `RUNTIME_MODULES`, `ENGINE_CONFIG_FILES` (pinle doğrulanmış), web standalone çıktısı, gömülü Python/Node ve lisansları, pinli modeller, `demo/recorded-results.json` (pin `a3b03083…`), iki sentetik ids_runs manifest ve logu.
- [ ] PCAP olarak yalnız şunlar: `fixtures/agnobet-lab-fixture.pcap` (`4ee8ebdd…`) ve isteğe bağlı showcase `portscan`/`dos`/`ddos` (index.json pinleriyle). **Hash'i allowlist'te olmayan hiçbir `.pcap`, `.pcapng` ya da `.cap` olmamalı.**

**Denylist (paketlemeden önce taranacak; biri bulunursa paketleme durur):**
- [ ] `*.key`, `*.pem`, `.env*`, `live-ids-replay.key`
- [ ] `*consent*.json`, `capture-consents.json`, `pcap-spool-consents.json`, `pcap-spool-ledger.jsonl`
- [ ] `*attestation*.json`: disk şifreleme, izolasyon ve kaynak testi attestasyonları
- [ ] `soc-state*.json`, `audit-log.json`, `live-alerts.json`, `users*.json`
- [ ] `pcap-spool/`, `lab_live_runs/`, `.staging-*`, `Phase4C-LiveAcceptance-*`, `%LOCALAPPDATA%\AgNobet` içeriği
- [ ] `docs/evidence/**` (kabul kanıtları pakete girmez), `attempt1-results.json`, `.claude/`
- [ ] `sensors/suricata/rules/candidates/**`, `docs/evidence/phase4d-suricata-candidate/**`
- [ ] Docker/WSL imajları (`*.tar`, `*.vhdx`) ve `*.zip`

**İçerik taraması (metin dosyaları):**
- [ ] Kullanıcı yolları (`C:\Users\<ad>`), e-posta, NPF GUID, BitLocker kurtarma anahtarı biçimi, `token`/`password` değerleri, lab dışı IP'ler. Showcase'teki CIC adresleri belgelenmiş istisna.
- [ ] Mevcut tarayıcı (`scripts/phase5c_secret_scan.py`) hem git hem staging dizini üzerinde çalıştırılmalı.

**Önerilen kod iyileştirmesi:** `build.archive()` bugün reparse point ve yol çakışması kontrolü yapıyor, ama yukarıdaki allowlist/denylist ve hash kontrolünü yapmıyor. Kontrol bugün ayrı bir tarama adımına bağlı (önceki kabulde "Gizli bilgi taraması (git + paket) PASS"). Bu kontrolün manifest yazılmadan önce `build.py` içinde fail-closed çalışması önerilir. Bu fazda uygulanmadı.

### 5.3 Mevcut test sonuçları (Faz 4D, `84a30b3`)

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`) | 451 geçti, 17 atlandı (gerçek motor ve platform kapıları) |
| Vitest | 658 geçti (43 dosya) |
| `tsc --noEmit`, ESLint | 0 hata |
| Suricata aday, gerçek motor (onaylı) | Rev 1: 3 PASS / 1 FAIL. Rev 2: 4/4 PASS. Bağımsız veri: NOT VERIFIED. |

Bu fazda yeni test koşulmadı; kod değişmedi.

### 5.4 Sürüm engelleri

| # | Engel | Tür | Çözüm |
|---|---|---|---|
| R1 | Son paket kabulü v1.2.3'te (`a2b6f73`) yapılmış. Faz 4C/4D kodu (capture_service, spool, staging ACL değişikliği) paketlenmiş ve temiz çıkarma ile doğrulanmamış. | **Engel** | Yeni paket oluşturma ve temiz çıkarma kabulü (onay gerekir) |
| R2 | `build.py` içinde fail-closed içerik allowlist/denylist taraması yok (5.2). | **Engel** (önerilen) | Kod değişikliği ve testi (onay gerekir) |
| R3 | Zeek ACL düzeltmesi yükseltilmiş senaryoda gerçek olarak doğrulanmadı (3. bölüm, A1–A5). | **Engel** (lab özelliği için) | Yükseltilmiş birim testi; sonra B1 |
| R4 | Npcap AdminOnly/LoopbackSupport gereksinimi yalnız belgelerde, kodda kontrol yok. | Uyarı | Salt okunur hazırlık kontrolü |
| R5 | Rev 2 aday imza bağımsız veriyle doğrulanmadı. | Engel değil (aday canlı değil) | Bölüm 1.4 protokolü |
| R6 | Kural kanonik LF politikası paketlemede zorunlu tutulmuyor (2. bölüm). | Uyarı | Paketlemede pin karşılaştırması ve `\r` reddi testi |
| R7 | Kabul profilindeki erişilemeyen `zeek\` dizini. | Uyarı (paket dışı) | Onaylı `icacls` ya da retention ile kontrollü silme |
| R8 | `lab_live` anahtarları kaynakta `False`; DDoS, Botnet ve Shadow dedektörleri canlı alarma kapalı. | Korunuyor | Paket testinde yeniden doğrulanmalı |

## 6. Sonraki aşamalar için gereken izinler

Her biri **ayrı** ve açık kullanıcı onayı gerektirir. Hiçbiri bu fazda başlatılmadı.

| # | İşlem | Kapsam ve sınırlar |
|---|---|---|
| P1 | **Bağımsız veri indirme** | Veri seti adı, URL, tahmini boyut ve lisans onaydan önce belirtilir. İndirme `/data/` altına (gitignore'da) yapılır. Önerilen ilk aday: CSE-CIC-IDS2018'den yalnız ilgili gün ve host dosyaları; ya da CTU-13'ten bir senaryonun yalnız başlık PCAP'i. |
| P2 | **Başlık-alıntısı üretimi** | İndirilen ham kayıttan, etiketli pencereler için `header_only` alıntılar. Yeni PCAP dosyası oluşturur; bu yüzden ayrı onay gerekir. |
| P3 | **Gerçek motor: bağımsız doğrulama** | Yalnız Suricata 8.0.8, dondurulmuş Rev 2 (`29cd3c16…`), 512 MiB, 120 s; WSL/Zeek yok. |
| P4 | **Yükseltilmiş staging ACL testi** (3. bölüm A1–A5) | Yalnız birim testleri; motor, ağ ve yakalama yok. |
| P5 | **Kabul profilindeki `zeek\` dizini** | Yedekli `icacls` ile kendi hesabına RX, ya da retention ile silme. |
| P6 | **Kod değişiklikleri** | `build.py` içerik taraması (R2), `.gitattributes` `*.rules` satırı ve `\r` reddi testi (R6), Npcap salt okunur kontrolü (R4). |
| P7 | **Paket oluşturma ve temiz çıkarma kabulü** | ZIP ve EXE üretimi. Yalnız P6 ve kontrol listesinden sonra. |
| P8 | **USB Demo Kit oluşturma** | `--include-pcap` ayrıca onaylanmalı. |
| P9 | **Commit** | Bu rapor ve sonraki değişiklikler için. |

Bu rapor commit edilmedi.
