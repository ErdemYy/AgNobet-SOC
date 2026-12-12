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

## 2. Suricata imza değerlendirmesi — Sonuç: **NOT VERIFIED** (gerçek motor çalıştırması onay bekliyor)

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
| Yeni: `test_suricata_scan_candidate.py` | 3 geçti, 4 atlandı (gerçek motor: onay yok) |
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
- Push yapılmadı.
- Not: Git kullanıcı kimliği yapılandırılmamıştı. Kalıcı ayar değiştirilmeden, yalnız bu commit için depo geçmişindeki yazar kimliği komut satırında verildi.

## 7. Kalan canlı doğrulamalar

1. **Suricata adayı için gerçek motor kanıtı.** Kişi şu komutu çalıştırıp onay ifadesini kendisi yazmalı: `cd <repo>\deploy\professional-live; ..\..\.venv\Scripts\python.exe run_real_engine_tests.py`
   - Sonuç PASS olursa durum NOT VERIFIED'dan VERIFIED'a geçer.
   - FAIL olursa kural düzeltilir ya da bırakılır; sahte alarm üretilmez.
2. **Zeek ACL düzeltmesinin canlı kanıtı.** Bir sonraki onaylı yükseltilmiş lab kabulünde yeni `zeek\` dizininin normal oturumdan okunabildiği doğrulanmalı. Bu fazda yeni yakalama yapılmadığı için yalnız birim ve entegrasyon testi düzeyinde doğrulandı.
3. **Adayın canlı loopback taramasındaki davranışı.** 4C lab taramasında 99 kapalı port vardı ve 127.77.0.20'den RST bekleniyor. Bu, ancak ayrı ve onaylı bir lab oturumunda ölçülebilir.
4. **Attestasyon süreleri.** BitLocker kaydı 2026-12-13 09:33 UTC'ye kadar geçerli; izolasyon ve kaynak testi attestasyonları 24 saatlik. Her yeni lab oturumundan önce yeniden ölçülmeli.

## 8. Windows final paket ön koşulları

- [ ] Suricata aday imzası için gerçek motor pozitif ve negatif kanıtı (Bölüm 7.1). Canlıya alınacaksa yeni kural pini ve kabulü gerekir.
- [ ] Zeek ACL düzeltmesinin bir sonraki onaylı lab kabulünde canlı doğrulanması.
- [ ] Mevcut kabul profilindeki `zeek\` dizini: ya kişinin onaylı `icacls` işlemi (Bölüm 3) ya da retention ile kontrollü silinmesi.
- [ ] `LAB_LIVE_PUBLISH_ENABLED` ve `LAB_LIVE_RUNS_ENABLED` pakette `False` kalmalı. Ürün yalnız onaylı oturum içinde açmalı.
- [ ] DDoS, Botnet ve Shadow dedektörleri canlı alarma kapalı kalmalı.
- [ ] Npcap 1.89 AdminOnly=1 ve LoopbackSupport=1 kurulum gereksinimi paket belgelerinde yer almalı. WinPcap uyumluluğu kapalı.
- [ ] BitLocker gereksinimi ve `accept_manage_bde_output` prosedürü kurulum kılavuzunda yer almalı.
- [ ] Paket içeriği taranmalı: PCAP, `.key`, profil verisi, kullanıcı yolu ve `attempt1-results.json` (gitignore'da) dışarıda kalmalı.
- [ ] `.claude/launch.json` paket ve commit dışında kalmalı.
- [ ] Windows ZIP yalnız açık onayla üretilmeli. Bu fazda üretilmedi.
