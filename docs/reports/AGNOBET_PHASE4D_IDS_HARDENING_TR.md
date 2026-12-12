# AğNöbet — Faz 4D: Canlı Lab Kabul Kapanışı ve IDS Kanıt Sertleştirme

Tarih: 2026-12-12 · Dal: `checkpoint/final-completion-phase1` · Push: **yapılmadı**

Bu fazda gerçek yakalama yapılmadı. PortScan tekrarlanmadı, yeni ham PCAP oluşmadı. Suricata, Zeek, WSL ve Docker çalıştırılmadı. `lab_live` anahtarları kaynakta kapalı (`False`). BitLocker ve Npcap ayarlarına, AFET360'a ve S'ye dokunulmadı. Windows ZIP üretilmedi.

---

## 1. Faz 4C kabul kapanışı

| Kanıt | Durum | sha256 |
|---|---|---|
| `results.json` (deneme 2, PASS, 24/24 kapı) | Değiştirilmedi, commit edildi | `186d9959…2f28` |
| `progress.jsonl` (deneme 2) | Değiştirilmedi, commit edildi | `1f545651…667e` |
| `attempt1-progress.jsonl` (deneme 1) | Değiştirilmedi, commit edildi | `d1db62dd…fa91` |
| `attempt1-results.json` (deneme 1, ham) | Değiştirilmedi. Yerel kullanıcı yolu içerdiği için **gitignore'da** | `6d04a6d2…9274` (özgün kayıtla aynı) |
| `attempt1-results.redacted.json` | Commit edildi. Yalnız 3 yol `<repo>` yapıldı | `76c4d001…a250` |
| `REDACTION.md` | Her iki hash'i ve neyin değiştiğini kaydediyor | — |
| `run_phase4c_acceptance.py` | Kabul sürücüsü, değiştirilmedi | `f01c006c…60f1` |

- **Deneme 1 ile deneme 2 ayrı tutuldu.** Deneme 1, `service_connections` aralığı 0,3 s olduğu için `LabSafetyError: rate_limit` ile fail-closed durdu (alt sınır 0,5 s). O ana kadar 15 kapı geçmişti. Temizlik çalıştı, PCAP kalmadı ve kaynak attestasyonu yazılmadı. Deneme 2 tüm kapılardan geçti.
- **Gizli bilgi taraması (commit öncesi, staged diff).**
  - Kurtarma anahtarı, token, parola, özel anahtar, e-posta ve NPF GUID'i yok. Lab dışı IP yok (yalnız 127.77.0.0/24, fikstürdeki 192.168.10.50 ve test ağı 10.20.0.x var).
  - `C:\Users\…` eşleşmelerinin hepsi `<user>`/`<repo>` yer tutucusu ya da maskeleme kodu.
  - PCAP, ZIP, WSL imajı, `.key`, profil verisi ve `__pycache__` commit'e girmedi. `.claude/launch.json` da dışarıda bırakıldı.
- Rapor düzeltmeleri (önceki oturumda yapıldı):
  - 4C raporundaki audit sayısı 16 olarak düzeltildi.
  - Hazırlık raporundaki komut yolu `<repo>` yapıldı.
  - WSL VM'nin kabul sonunda kendiliğinden kapandığı not edildi (vmmemWSL yok, 47632 serbest).

## 2. Suricata imza değerlendirmesi — Sonuç: rev 1 **FAIL**, rev 2 **PASS** (gerçek motor, 2026-12-12)

> Güncelleme: Kişi 2026-12-12'de sohbette, mevcut hash'i doğrulanmış offline fikstürlerle sınırlı gerçek motor testini onayladı. Sonuçlar bu bölümün sonundaki "Gerçek motor sonuçları" alt başlığında. Aşağıdaki ilk değerlendirme o çalıştırmadan önce yazıldı.

**Canlı çalıştırmada neden alert=0 çıktı:**
- Canlı kural seti `sensors/suricata/rules/agnobet-fixture.rules` yalnız `sid:9000001` içeriyor: `/agnobet-fixture-canary` HTTP URI kanaryası. Bu kural `RULES_SHA256=502d69d6…` ile pinli.
- Program Files altındaki OISF kuralları yalnız decoder, stream ve app-layer olay kuralları. Hiçbiri tarama imzası değil.
- Bu yüzden 106 kaydın (flow 102, http 2, anomaly 2) hiçbiri bir imzayla eşleşmedi. Yani alert=0 doğru bir sonuç; motor hatası değil.

**Aday seçimi:**
- ET Open çevrimdışı mevcut değil. Binlerce kural etkinleştirmek de istenmediği için yerel sid aralığında (9000000–9099999) tek bir aday kural yazıldı.
- Suricata kuralları **farklı hedef portları sayamaz**. Kaynak başına SYN sayan bir eşik kuralı DoS/DDoS fikstürlerinde yanlış pozitif verir. Statik fikstür ölçümleri:

  | Fikstür | En çok SYN / 10 s | Farklı hedef portu | Hedeften RST+ACK |
  |---|---|---|---|
  | portscan (CICIDS2017) | 1004 | 999 | 994 |
  | dos | 24 | 1 | 0 |
  | ddos | 864 | 1 | 0 (1244 RST hedefe doğru) |
  | lab-fixture | 3 | 3 | 0 |

- Ayırt edici işaret şu: dikey taramada korunan host, kapalı portlardan **tek bir eşe çok sayıda RST+ACK** döner (`flow:to_client`). DDoS istemcilerinin sunucuya gönderdiği RST'ler `to_server` yönünde gider ve sayılmaz.

**Aday kural** (`sensors/suricata/rules/candidates/agnobet-scan-candidate.rules`, **canlı değil, pinli değil**):
```
alert tcp any any -> any any (msg:"AGNOBET CANDIDATE SCAN many closed-port TCP rejections to one peer (vertical scan)"; flow:to_client; flags:RA,CE; threshold:type both, track by_dst, count 20, seconds 10; classtype:attempted-recon; sid:9000101; rev:1; ...)
```

**Sınırlar:**
- Filtrelenmiş (sessizce düşürülen) portlara yapılan tarama RST üretmez ve görülmez.
- 10 saniyede çok sayıda kapalı porta giden hatalı bir istemci de eşleşebilir.
- Birincil PortScan sinyali yine `portscan_behavior` (farklı port sayımı). Bu kural destekleyici motor kanıtıdır.

**Kanıt durumu** (`test_suricata_scan_candidate.py`):
- Motorsuz testler: 3 test **geçti**.
  1. Aday canlı kural setinde değil; pin `502d69d6…` korunuyor.
  2. Kural tek bir ayrılmış sid kullanıyor ve `candidate_not_live` olarak işaretli.
  3. Fikstür öncülü doğrulandı: portscan hedefi ≥20 RST+ACK dönüyor; dos ve ddos hedefi 0 dönüyor.
- Gerçek motor testleri: 4 test **atlandı (sahte sonuç üretilmedi)**.
  - Pozitif: `portscan.pcap` için sid 9000101 en az 1 alert vermeli.
  - Negatifler: `dos.pcap`, `ddos.pcap` ve benign lab fikstürü 0 alert vermeli.
  - Her çalıştırmada aynı koşullar sağlanmalı: 512 MiB Windows job sınırı, pinli binary ve profil doğrulaması, fikstür hash'inin değişmemesi, `E:` hatasının olmaması.
- Bu testler `run_real_engine_tests.py` listesine eklendi. Mevcut onay mekanizması değişmedi: kişinin onay ifadesini kendisinin yazması gerekiyor.
- Canlı kural seti otomatik değiştirilmedi. Adayın canlıya alınması ayrı ve gözden geçirilmiş bir değişiklik olacak (yeni pin, yeni kabul).

### Gerçek motor sonuçları (onaylı çalıştırma, 2026-12-12)

**Kapsam ve korumalar:**
- Mevcut onay mekanizması aynen kullanıldı: onay ifadesi, 30 dakikalık kapsamlı onay dosyası, token hash'i, Docker ve bellek kapıları, kök conftest guard'ı. Bunlara ek olarak kapsam daraltıldı:
  - yalnız `engines=suricata`; WSL/Zeek conftest tarafından engelli
  - yalnız `test_suricata_scan_candidate.py`
  - tam liste çalıştırıcısı `run_real_engine_tests.py`, Zeek testlerini de topladığı için kullanılmadı
- Benign test, yeni PCAP yazmak yerine mevcut `data/fixtures/agnobet-lab-fixture.pcap` dosyasını okuyacak şekilde değiştirildi (sha `4ee8ebdd…`).
- Dört fikstürün hash'i çalıştırmadan önce pinlerle eşleşti; çalıştırmadan sonra değişmedi.
- Her çalıştırmada pinli Suricata 8.0.8 ve pinli profil kullanıldı (`verify` / `verify_profile`). Canlı kural pini `502d69d6…` değişmedi.
- Her çalıştırma 512 MiB Windows job içinde ve 120 s zaman aşımıyla yapıldı.

**Rev 1 — FAIL** (`agnobet-scan-candidate.rev1.rules`, sha `1145c47b…`):

| Fikstür | Beklenen | eve kaydı | sid 9000101 | Tepe bellek (job) | Sonuç |
|---|---|---|---|---|---|
| portscan | alert | 1010 | 1 | 45,3 MiB | PASS |
| dos | yok | 91 | 0 | 45,0 MiB | PASS |
| ddos | yok | 1765 | **1** | 45,7 MiB | **FAIL** |
| lab fikstürü | yok | 12 | 0 | 45,1 MiB | PASS |

**Kök neden (ölçüldü):**
- DDoS alıntısı akışları ortadan kesiyor. 69 akışta yakalanan ilk paket hedeften (192.168.10.50) çıkmış: ACK, PSH-ACK veya SYN-ACK.
- Suricata akışı ilk görülen pakete göre yönlendirdiği için hedefi istemci sanıyor. Saldırganların hedefe gönderdiği RST+ACK'ler `to_client` sayılıyor ve tek alıcı için 69 ≥ 20 eşiği aşılıyor.
- Portscan tarafında 990 RST'nin hepsi SYN ile açılmış akışlardan geliyor.

**Rev 2 — PASS** (`agnobet-scan-candidate.rev2.rules`, sha `9bdb849b…`):
- Değişiklik ilkesel; eşik değiştirilmedi.
  - `sid:9000102` yalnız açılış SYN'ini işaretliyor (`flowbits:set`, `noalert`).
  - `sid:9000101 rev:2` RST+ACK'yi yalnız açılış SYN'i görülmüş (`flowbits:isset`) ve el sıkışması tamamlanmamış (`flow:to_client,not_established`) akışlarda sayıyor. Bir tarama sondası tam olarak böyle görünür: SYN, ardından RST+ACK.

| Fikstür | Beklenen | eve kaydı | sid 9000101 | Tepe bellek (job) | Motor uyarısı | Sonuç |
|---|---|---|---|---|---|---|
| portscan (CICIDS2017) | alert | 1010 | 1 | 45,5 MiB | yalnız `setrlimit unavailable` | **PASS** |
| dos | yok | 91 | 0 | 45,2 MiB | aynı | **PASS** |
| ddos | yok | 1764 | 0 | 45,8 MiB | aynı | **PASS** |
| lab fikstürü (benign) | yok | 12 | 0 | 45,1 MiB | aynı | **PASS** |

- Exit kodu her çalıştırmada 0, `E:` hatası yok.
- Tek uyarı Windows sürümüne özgü ve zararsız (`BENIGN_WARNINGS` içinde). Test artık başka bir uyarıyı reddediyor.
- Kanıtlar: `docs/evidence/phase4d-suricata-candidate/`
  - `rev1-results.jsonl`, `rev2-results.jsonl`
  - kural kopyaları `rev1.rules` / `rev2.rules`

**Dürüstlük notu:**
- Rev 2, rev 1'in DDoS negatifinde başarısız olduğu görüldükten sonra tasarlandı. Bu nedenle DDoS negatifi rev 2 için tamamen bağımsız bir kanıt değil.
- Düzeltme eşik ayarı değil; akışın ortadan yakalanmasından doğan bir yön hatasını gideriyor. Yine de rev 2'yi daha önce görülmemiş bir negatif ve pozitif veriyle (ör. ayrı onaylı lab oturumu) doğrulamak önerilir.
- Aday hâlâ **canlı değil**. Kural seti otomatik etkinleştirilmedi ve canlı pin değişmedi.

**Durum özeti:**

| Doğrulama | Durum |
|---|---|
| Rev 1, mevcut offline fikstürler | **FAIL** (ddos yanlış pozitif) |
| Rev 2, mevcut offline fikstürler | **PASS** (4/4) |
| Rev 2, bağımsız (tuning'de görülmemiş) veri | **NOT VERIFIED** |
| Canlı kullanım | Yok: sid 9000101 ve yardımcı sid 9000102 yalnız candidate |

**Hash notu (satır sonu):**
- Rev 2 testinde kullanılan çalışma kopyası CRLF satır sonluydu. `rev2-results.jsonl` dosyasındaki `9bdb849b…` değeri test edilen bu bayt dizisine ait.
- Git, metin dosyalarını LF'ye normalleştirerek saklar; commit'teki rev 2 kural dosyalarının sha256 değeri `29cd3c16eaeb07bee964c83b324add0667f331a832779ec66d8ec86a0e7f0d4d`. Tek fark satır sonları.
- Rev 1 kopyası zaten LF ve her iki yerde `1145c47b…`.
- Tarihsel kanıt dosyaları değiştirilmedi.

## 3. Zeek ACL çözümü

**Kök neden (ölçüldü):**
- Çalıştırma dizini ve `suricata\` alt dizininin ACL'i profilden miras geliyor: `SYSTEM:F`, `<kullanıcı>:F` (inherited).
- `zeek\` dizini ise normal oturuma "Erişim engellendi" veriyor. Sahibi `BUILTIN\Administrators`.
- `ids_engines.analyze_offline` / `_complete_zeek_locked` ve `wsl_zeek.analyze`, Zeek çıktısını `tempfile.TemporaryDirectory()` içinde hazırlayıp çalıştırma dizinine `shutil.move` ediyordu.
- Python 3.12.4 ve sonrası (CVE-2024-4030 düzeltmesi; venv: 3.12.16), `mkdtemp`'in `0o700` modunu Windows'ta **korumalı (protected) DACL** olarak uyguluyor: yalnız SYSTEM, Administrators ve sahip. Yükseltilmiş oturumda sahip Administrators grubu oluyor.
- Taşınan dizin bu korumalı ACL'i yanında götürüyor. Filtrelenmiş token'da Administrators grubu yalnız deny-only olduğu için aynı kişinin normal oturumu bu dizine erişemiyor.
- Suricata etkilenmedi, çünkü çıktısını doğrudan çalıştırma dizininde oluşturuyor.

**Düzeltme (en az yetki):**
- `native_suricata.inherited_staging_dir(parent)` eklendi: geçici dizini zaten özel olan profilin içinde `.staging-<uuid>` adıyla ve **ebeveynin miras ACL'iyle** oluşturuyor, çıkışta siliyor.
- Üç hazırlama noktası bunu kullanıyor: `ids_engines` (2 yer) ve `wsl_zeek`.
- Hiçbir yerde `Everyone` ya da Full Control eklenmiyor; başka kullanıcıya erişim açılmıyor. Yeni dizinler yalnız profilin zaten verdiği izinleri alıyor.
- Testler (`test_staging_acl.py`, 4 test, geçti):
  1. Kök neden yeniden üretildi: `mkdtemp` korumalı DACL veriyor.
  2. Hazırlama dizini miras ACL'li ve çıkışta siliniyor.
  3. Motor hatasında hazırlama dizini kalmıyor.
  4. `analyze_offline` ile yayımlanan `zeek\` dizini korumasız (miras ACL'li) oluyor.

**Mevcut kabul profili DEĞİŞTİRİLMEDİ.** Hash ve içerik korundu. Normal kullanıcının o tek dizini okuyabilmesi gerekirse önerilen işlem aşağıda. Bu işlem kişinin **yükseltilmiş PowerShell'de** kendisinin çalıştırması ve onay vermesi koşuluna bağlı.
1. Yedek: `icacls "<profil>\lab_live_runs\48dd9702…\zeek" /save "%TEMP%\zeek-acl-backup.txt" /T`
2. Yalnız kendi hesabına okuma: `icacls "<profil>\lab_live_runs\48dd9702…\zeek" /grant "%USERNAME%:(OI)(CI)RX" /T`

- **Etki:** Yalnız o dizin ve altı, yalnız o hesap, yalnız okuma ve çalıştırma. Sahip ve diğer ACE'ler değişmez. Dosya içerikleri ve hash'leri değişmez.
- **Geri dönüş:** `icacls "<profil>\lab_live_runs\48dd9702…" /restore "%TEMP%\zeek-acl-backup.txt"`

## 4. SOC korelasyon sonucu — Tasarıma uygun; birleştirme yapılmadı

Aynı taramadan iki olay doğdu:
- `b6cebb00`: high, `portscan_behavior`, canlı alarm hattı, kural `LIVE_INCIDENT_RULE`.
- `fcfa070e`: medium, `port_scan`, motor çalıştırma hattı, `_correlate_incidents`.

Bu iki olay **ayrı kanıt türlerini** temsil ediyor ve birleştirilmemeleri doğru:
- **Kimlik alanı farklı.** Canlı hat uç noktaları anahtarlı takma adla tutuyor ("IPv4 peer · a3df258f"). Motor hattı kayıtlı gerçek lab IP'siyle çalışıyor. Bu ikisini eşleştirmek için ya takma ad anahtarını geri çözmek ya da gerçek IP'yi takma adlı olaya kopyalamak gerekirdi; ikisi de gizlilik tasarımını bozar.
- **Kaynak ve şiddet bağımsız.** Biri RAM'de çalışan canlı dedektör, diğeri sonradan yapılan Suricata/Zeek analizi. Her birinin kendi şiddeti, sinyal kimliği ve analist durumu var.
- **Yanlış birleştirme mümkün değil.** Canlı hat yalnız `rule_id == LIVE_INCIDENT_RULE` olan açık olaylara ekleme yapıyor. Motor hattı yalnız türetilmiş sinyalleri deterministik kimlikle korele ediyor ve var olan olayın üstüne yazmıyor.

Regresyon testleri (`test_soc_scan_correlation.py`, 2 test, geçti):
- Aynı aktör, aynı hedef ve aynı pencere verilse bile (maskesiz IP) iki olay ayrı kalıyor. Şiddet (high/medium), dedektör, sinyal kimlikleri ve `lab_live` kaynağı korunuyor.
- Aynı aktörden gelen sonraki canlı alarm yalnız canlı olayı büyütüyor.
- Analist notu korunuyor. Kapalı motor olayı, sonraki canlı aktivitede ve aynı çalıştırma yeniden türetildiğinde değişmeden kalıyor.

Kod değişikliği gerekmedi. İsteğe bağlı iyileştirme önerisi (uygulanmadı): iki olayı birleştirmeden, yakalama oturumu kimliği (`captureSession`) üzerinden "ilgili kanıt" bağlantısı göstermek. Bu, IP eşleştirmesi gerektirmediği için gizliliği bozmaz.

## 5. Test sonuçları

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`, tamamı) | **451 geçti**, 17 atlandı |
| Yeni: `test_suricata_scan_candidate.py` | Motorsuz 3 geçti. Gerçek motor (onaylı, yalnız Suricata): rev 1'de 3 PASS / 1 FAIL, rev 2'de **4/4 PASS** |
| Yeni: `test_staging_acl.py` | 4 geçti |
| Yeni: `test_soc_scan_correlation.py` | 2 geçti |
| Vitest (`apps/web`) | **658 geçti** (43 dosya) |
| `tsc --noEmit` | 0 hata |
| ESLint | 0 hata |

- Atlanan testlerin hepsi gerçek motor kapısı (`real_engines_not_requested`) ya da platform koşulu. Hiçbiri sahte PASS olarak sayılmadı.
- Mevcut regresyon testleri değişikliklerle birlikte yeşil kaldı: audit, kaynak ayrımı, kanıt hash bütünlüğü, kapalı olay bütünlüğü ve Faz 4C capture service.
- Güvenli süreç kapanışı doğrulandı: dumpcap, suricata, vmmem ve docker süreci yok. 47632 portunda dinleyen yok. Listede yalnız `wslservice.exe` Windows hizmeti var; dağıtım çalışmıyor.
- Kod değişikliğinden sonra `graphify update .` çalıştırıldı.

## 6. Güvenli commit hash'i

- **`a397e6e96ef01ad580d4231d1fc1ca206c6d5ded`**: `chore(ids): phase 4C acceptance evidence and phase 4D IDS hardening`
  - Kapsam: 4 rapor, 3 kanıt dizini, `.gitignore`, Zeek ACL düzeltmesi, Suricata adayı, 3 yeni test dosyası ve `run_real_engine_tests.py` liste güncellemesi.
- Bu rapor ayrı bir commit'te eklendi.
- Gerçek motor çalıştırmasından sonraki değişiklikler **commit edilmedi** (kişinin talimatı): rev 2 kuralı, test güncellemesi, bu rapor güncellemesi ve `docs/evidence/phase4d-suricata-candidate/`.
- Push yapılmadı.
- Not: Git kullanıcı kimliği yapılandırılmamıştı. Kalıcı ayar değiştirilmeden, yalnız bu commit için depo geçmişindeki yazar kimliği komut satırında verildi.

## 7. Kalan canlı doğrulamalar

1. **Suricata adayı.** Mevcut fikstürlerle gerçek motor kanıtı tamam (rev 2: 4/4 PASS; rev 1 DDoS'ta FAIL ve nedeni kayıtlı). Kalan iş: rev 2'yi tuning sırasında görülmemiş veriyle bağımsız olarak doğrulamak. Bu doğrulama **NOT VERIFIED**.
2. **Zeek ACL düzeltmesinin canlı kanıtı.** Bir sonraki onaylı yükseltilmiş lab kabulünde yeni `zeek\` dizininin normal oturumdan okunabildiği doğrulanmalı. Bu fazda yeni yakalama yapılmadığı için yalnız birim ve entegrasyon testi düzeyinde doğrulandı.
3. **Adayın canlı loopback taramasındaki davranışı.** 4C lab taramasında 99 kapalı port vardı ve 127.77.0.20'den RST bekleniyor. Bu, ancak ayrı ve onaylı bir lab oturumunda ölçülebilir.
4. **Attestasyon süreleri.** BitLocker kaydı 2026-12-13 09:33 UTC'ye kadar geçerli; izolasyon ve kaynak testi attestasyonları 24 saatlik. Her yeni lab oturumundan önce yeniden ölçülmeli.

## 8. Windows final paket ön koşulları

- [x] Suricata aday imzası için gerçek motor pozitif ve negatif kanıtı (rev 2, offline fikstürler).
- [ ] Rev 2'nin bağımsız veriyle doğrulanması. Canlıya alınacaksa yeni kural pini ve kabulü gerekir.
- [ ] Zeek ACL düzeltmesinin bir sonraki onaylı lab kabulünde canlı doğrulanması.
- [ ] Mevcut kabul profilindeki `zeek\` dizini: ya kişinin onaylı `icacls` işlemi (Bölüm 3) ya da retention ile kontrollü silinmesi.
- [ ] `LAB_LIVE_PUBLISH_ENABLED` ve `LAB_LIVE_RUNS_ENABLED` pakette `False` kalmalı. Ürün yalnız onaylı oturum içinde açmalı.
- [ ] DDoS, Botnet ve Shadow dedektörleri canlı alarma kapalı kalmalı.
- [ ] Npcap 1.89 AdminOnly=1 ve LoopbackSupport=1 kurulum gereksinimi paket belgelerinde yer almalı. WinPcap uyumluluğu kapalı.
- [ ] BitLocker gereksinimi ve `accept_manage_bde_output` prosedürü kurulum kılavuzunda yer almalı.
- [ ] Paket içeriği taranmalı: PCAP, `.key`, profil verisi, kullanıcı yolu ve `attempt1-results.json` (gitignore'da) dışarıda kalmalı.
- [ ] `.claude/launch.json` paket ve commit dışında kalmalı.
- [ ] Windows ZIP yalnız açık onayla üretilmeli. Bu fazda üretilmedi.
