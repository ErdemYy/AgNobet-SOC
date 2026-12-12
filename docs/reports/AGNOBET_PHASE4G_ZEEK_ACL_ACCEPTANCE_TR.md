# AğNöbet — Faz 4G: Windows Yetki Sınırı ve Zeek ACL Kabulü

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Durum:** **NOT ACCEPTED (ara sonuç).** `prepare` yükseltilmiş oturumda, `verify` normal oturumda gerçek olarak çalıştı.
  - **PASS:** A1, A2, N1. `conn.log` normal oturumdan okunuyor ve `.staging-*` kalıntısı yok.
  - **FAIL:** A3 ve A4. Test profiline, AğNöbet'in eklemediği, ortamdan miras gelen bir ACE var: yerel `CodexSandboxUsers` grubuna (2 yerel kum havuzu hesabı) okuma ve yürütme izni (`0x1200a9`).
  - Temizlik henüz yapılmadı; kullanıcı kararı bekleniyor (Bölüm 8).

**Bu fazda yapılmayanlar:**
- Gerçek Suricata veya Zeek çalıştırılmadı; WSL, Docker, dumpcap ve tshark başlatılmadı; yakalama yapılmadı.
- PCAP oluşturulmadı.
- BitLocker ve Npcap ayarlarına, Faz 4C kabul profiline ve sistem ACL'lerine dokunulmadı.
- EXE, ZIP veya USB Demo Kit üretilmedi. Commit ve push yapılmadı.

## Kapanış (2026-12-12): **ACCEPTED / CLOSED**

| Adım | Sonuç |
|---|---|
| A1, A2, A3, A4, N1 (ikinci gerçek koşu, test `1d83eb3f06c2`) | **PASS**, `accepted=true` |
| Temizlik (yükseltilmiş, high bütünlük) | `removed=[AgNobet-Phase4G-ACL-1d83eb3f06c2]`, `errors=[]`, `remaining=[]` |
| `status` (normal, medium bütünlük) | `remainingTestProfiles=[]`; `%LOCALAPPDATA%` altında `AgNobet-Phase4G-ACL-*` sayısı 0 |
| İlk deneme (test `cfc652810904`) | A1, A2, N1 PASS; **A3, A4 FAIL** (miras gelen `CodexSandboxUsers` RX). Kayıt bu raporda korunuyor. Temizliği: `removed=[AgNobet-Phase4G-ACL-cfc652810904]`, `errors=[]`, `remaining=[]` |

**Kanıt dosyaları hakkında açıklama:**
- Betik ilk iki koşuda aynı dosya adlarını kullandı. `docs/evidence/phase4g-zeek-acl/acl-evidence.json` ve `cleanup-evidence.json` dosyalarında artık **ikinci** koşunun (PASS) kaydı var.
- İlk denemenin (FAIL) JSON dosyaları ikinci koşuda üzerine yazıldı ve yeniden üretilemez. Bu dosyalar yeniden oluşturulmadı.
- İlk denemenin sonuçları, SDDL'leri ve temizlik kaydı bu raporun Bölüm 2–6'sında ve Faz 4G-R raporunun Bölüm 0'ında metin olarak korunuyor.
- Betik düzeltildi. Artık her koşu `acl-evidence-<testId>.json` ve `cleanup-evidence-<testId>.json` adlarıyla yazılıyor ve var olan bir kanıtın üzerine yazmayı reddediyor.

**Faz 4G sonucu:** Zeek ACL düzeltmesi, Faz 4G-R güvenli profiliyle birlikte gerçek Windows yönetici ve normal kullanıcı bağlamlarında kabul edildi. **Sürüm engeli R3 kapandı.**

## Yeniden kabul sonucu (Faz 4G-R güvenli profil ile, 2026-12-12)

İlk denemedeki A3/A4 FAIL kaydı aşağıda olduğu gibi korunuyor. Faz 4G-R'deki güvenli profil düzeltmesinden sonra yapılan ikinci gerçek koşunun sonuçları:

| # | Bağlam | Sonuç | Kanıt |
|---|---|---|---|
| A1 | Yükseltilmiş (high, Administrators etkin) | **PASS** | `test_staging_acl.py` + `test_secure_profile.py`: 39 geçti, 0 atlandı, 0 başarısız |
| A2 | Yükseltilmiş | **PASS** | Güvenli test profili `created=true, state=secure`, kök `O:<user>D:P(A;OICI;0x1301bf;;;<user>)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)`. Sahte motorlarla run `phase4g-1d83eb3f06c2` (Suricata ve Zeek `succeeded`), `.staging-*` yok. |
| A3 | Normal (medium, Administrators deny-only), aynı kullanıcı SID'i | **PASS** | `zeek\conn.log` normal token ile okundu ve hash'i eşleşti. Kök politika sorunu yok. Çalıştırma dizini, `zeek\` ve `conn.log`: yalnız miras ACE (`ID`); `<user>:Modify`, `SY:FA`, `BA:FA`; açık ACE yok; ebeveynle aynı. Sahip `BA` (yükseltilmiş oluşturma; izinli). |
| A4 | Normal | **PASS** | `.staging-*` yok. Başka trustee yok, AppContainer yok. `CodexSandboxUsers` etkin hakkı (`GetEffectiveRightsFromAcl`): `zeek\` = 0, `conn.log` = 0. |
| N1 | Yükseltilmiş + normal | **PASS** | Eski `mkdtemp` akışı `O:BAD:P(SY,BA,OW)` üretti; normal token ile `conn.log` okuması ve güvenlik tanımlayıcısı **access_denied** verdi. |
| — | Kabul | **accepted=true** | Ölçütler gevşetilmedi. Kanıt: `docs/evidence/phase4g-zeek-acl/acl-evidence.json` (anonimleştirilmiş) |
| C | Temizlik | **PASS** | `removed=[AgNobet-Phase4G-ACL-1d83eb3f06c2]`, `errors=[]`, `remaining=[]`; normal oturumda `status` sonucu `[]` |

**Faz 4G durumu: A1–A4 ve N1 gerçek yönetici ve normal kullanıcı bağlamlarında PASS. Temizlik doğrulandı: ACCEPTED / CLOSED.**

## 1. Ön koşul ve Git durumu

| Kontrol | Sonuç |
|---|---|
| Faz 4E/4F commit'i | **Var:** `a14b86fbbb4b71fec437cbba7bdce7691522fabe` `feat(security): harden Windows release packaging and Npcap checks` (HEAD) |
| Dal | `checkpoint/final-completion-phase1` |
| Çalışma ağacı (başlangıç) | Yalnız `?? .claude/launch.json` (korundu) |
| Bu fazın yeni dosyaları | `scripts/phase4g_acl_acceptance.py`, `deploy/professional-live/test_phase4g_acl_judge.py`, bu rapor. Ürün kodunda değişiklik yok. |

**Kod incelemesi:**
- **`native_suricata.inherited_staging_dir(parent)`:** Hazırlama dizinini `parent\.staging-<uuid>` olarak `Path.mkdir()` ile oluşturuyor. `mode` verilmediği için Windows ebeveynin miras ACL'ini uyguluyor. Dizin çıkışta, hata olsa bile, `rmtree` ile siliniyor.
- **`ids_engines.analyze_offline()` ve `_complete_zeek_locked()`:** İkisi de Zeek çıktısını `inherited_staging_dir` içinde hazırlayıp çalıştırma dizinine taşıyor. Hazırlama ebeveyni sırasıyla `runs_dir.parent` ve `run_dir.parent.parent`, yani profil.
- **`wsl_zeek.analyze()`:** Profil varsa `inherited_staging_dir`, yoksa `tempfile.TemporaryDirectory()` kullanıyor. Ürün yolu bu fonksiyonu çağırmıyor; ürün `ids_engines.analyze_offline` üzerinden `wz.run_zeek` çalıştırıyor. Yalnız eski ve test yolu. Kalan risk olarak Bölüm 8'de.
- **Diğer `TemporaryDirectory` kullanımları:**
  - `server.engines_analyze`: fixture girdisi
  - `demo_studio`: yükleme girdisi
  - `native_suricata.version_check`: `-T` logları

  Hepsi yalnız **girdi** veya geçici log tutuyor ve iş bitince siliniyor. Yayımlanan çıktı bunlara taşınmıyor.
- **`test_staging_acl.py` (4 test):** Kök nedeni yeniden üretiyor (`mkdtemp`, korumalı DACL). Ayrıca miras ACL'li hazırlamayı, hata durumunda silinmeyi ve `analyze_offline` ile yayımlanan `zeek\` dizininin korumasız olmasını doğruluyor.

**Kök neden düzeltmesinin doğrulanması (normal oturumda, kendi kendine test sırasında ölçüldü):**
- `mkdtemp` dizini `D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)` alıyor. Bu, korumalı bir DACL: yalnız SYSTEM, Administrators ve OWNER RIGHTS.
- Taşınan `zeek\` dizini bu DACL'i yanında götürüyor (`D:P…`).
- Yeni yöntemde `zeek\` ve `conn.log` yalnız miras ACE'ler (`ID`) taşıyor ve korumasız.
- Yükseltilmiş oturumda sahip Administrators olacağı için normal token'ın OW yoluyla erişimi kalmıyor. Bu yüzden asıl kanıt N1'in yükseltilmiş oturumda üretilmesi.

## 2. Yönetici oturumu test sonuçları

**Bu oturumun güvenlik bağlamı:**

| Özellik | Değer |
|---|---|
| UAC | Açık (`EnableLUA=1`) |
| Token | Yükseltilmemiş (`TokenElevation=0`), bütünlük **medium** (`S-1-16-8192`) |
| Administrators | `Group used for deny only` |

Gizli veya otomatik yükseltme yapılmadı. Betik her adımda bağlamı kendisi denetliyor: `prepare` ve `cleanup` yalnız yükseltilmiş oturumda, `verify` yalnız normal oturumda çalışıyor. Yanlış bağlamda `BLOCKED` verip çıkıyor.

| # | Adım | Durum |
|---|---|---|
| A1 | Yükseltilmiş oturumda `test_staging_acl.py` | **PASS:** 4/4 geçti, 0 atlandı. Kök neden testi yükseltilmiş oturumda korumalı DACL'i gerçekten üretti. |
| A2 | Yükseltilmiş oturumda sahte motorlu `analyze_offline` ile test profiline `zeek\conn.log` | **PASS.** Run `phase4g-cfc652810904`: Suricata (sahte) ve Zeek (sahte) `succeeded`, `.staging-*` kalıntısı yok. |

**`prepare` bağlamı:** `elevated=true`, bütünlük **high**, Administrators **etkin**.
**`verify` bağlamı:** `elevated=false`, bütünlük **medium**, Administrators **deny-only**.
**Aynı kullanıcı SID'i:** evet. Bu, aynı kişinin UAC'ta bölünmüş iki token'ı arasındaki gerçek senaryo.

**Kullanılacak test profili:**
- `%LOCALAPPDATA%\AgNobet-Phase4G-ACL-<12 hex>`: yeni, benzersiz ve işaret dosyalı.
- Önceden bir test profili varsa `prepare` reddediyor.
- A1'deki pytest geçici dizini (`--basetemp`) de bu profilin içinde. `-B` ve `-p no:cacheprovider` kullanılıyor; böylece repo ve `%TEMP%` içine yönetici sahipli dosya bırakılmıyor.
- A2 girdisi PCAP değil, düz sentetik bir bayt dosyası. Sahte motorlar yalnız onun hash'ini alıyor.
- A2 sırasında `subprocess.Popen` ve `os.system` engelleniyor; gerçek motora ulaşılamaz.

## 3. Normal kullanıcı erişim sonuçları

| # | Adım | Durum |
|---|---|---|
| A3 | Normal token ile `zeek\conn.log` okuma, hash karşılaştırma, ACL mirası ve trustee analizi | **FAIL** (ayrıntı aşağıda) |
| A4 | `.staging-*` kalıntısı yok; başka hesaba veya geniş gruplara izin yok | **FAIL** (ayrıntı aşağıda) |

**A3 alt sonuçları:**

| Alt kontrol | Sonuç |
|---|---|
| `zeek\conn.log` normal token ile okundu, hash yükseltilmiş kayıtla aynı | ✔ |
| `zeek\` listelendi | ✔ |
| Çalıştırma dizini, `zeek\` ve `conn.log` DACL'i korumasız; tüm ACE'ler `ID` (miras); açık ACE yok | ✔ |
| Dizinlerin ACE kümesi ebeveyniyle aynı | ✔ |
| Sahip `BA` (yükseltilmiş oluşturma için beklenen) | ✔ |
| `<user>:FA` miras | ✔ |
| Everyone, Authenticated Users, Users | ✔ yok |
| Yalnız `<user>`, SYSTEM ve Administrators | ✘ Ek olarak `(A;OICIID;0x1200a9;;;<other-account>)` |

**A4 alt sonuçları:**

| Alt kontrol | Sonuç |
|---|---|
| `.staging-*` kalıntısı | ✔ yok |
| Başka hesaba izin | ✘ `<other-account>` (okuma ve yürütme) |

Normal token'ın gezinti sırasında okuyamadığı iki dizin var. İkisi de beklenen durum, çünkü yükseltilmiş oturumda korumalı DACL ile oluşturuldular:
- `a1-pytest`: pytest'in `0o700` geçici dizini
- N1'in eski `zeek\` çıktısı

**Ek ACE'nin kaynağı (salt okunur inceleme):**
- Trustee bu makinenin yerel grubu `CodexSandboxUsers`. Açıklaması "Codex sandbox internal group (managed)", **2 yerel kullanıcı hesabı** üye. Hesap adları kanıta yazılmadı.
- AğNöbet bu ACE'yi eklemiyor: kod ACL değiştirmiyor, ACE `ID` (miras) olarak geliyor.
- Aynı ACE `%LOCALAPPDATA%` altındaki 73 klasörün 53'ünde var. `Temp`, `Programs` ve `Documents` bunlar arasında; `Documents` repo'nun da üst dizini.
- Claude masaüstü uygulamasının içinden okunan `%LOCALAPPDATA%` ACL'inde bu ACE görünmüyor; onun yerine bir paket yetenek SID'i (`S-1-15-3-…`) görünüyor. Bu sürecin `%LOCALAPPDATA%` görünümü sanallaştırılmış olabilir. Gerçek ebeveyn ACL'i yalnız uygulama dışındaki bir PowerShell'de `icacls $env:LOCALAPPDATA` ile kesinleştirilebilir.
- **Sonuç:** Düzeltme tasarlandığı gibi çalışıyor: çıktı tam olarak ebeveynin miras ACL'ini alıyor. Ancak ebeveyn ACL'i başka bir ürünün kum havuzu grubuna okuma izni veriyor. Kabul ölçütü ("yalnız ilgili kullanıcı") karşılanmadığı için sonuç **FAIL**. Denetleyici gevşetilmedi.

**Kabul ölçütleri (`verify` adımı):**
- Yükseltilmiş ve normal adımlar **aynı kullanıcı SID'iyle** çalışmış olmalı. Değilse A3 NOT VERIFIED.
- `conn.log` normal token ile okunabilmeli ve hash'i yükseltilmiş oturumda kaydedilenle aynı olmalı.
- Çalıştırma dizini, `zeek\` ve `conn.log` için:
  - DACL korumasız olmalı; açık (explicit) ACE bulunmamalı, tüm ACE'ler `ID` (miras) olmalı.
  - Dizinlerin etkin ACE kümesi ebeveyniyle aynı olmalı.
  - Sahip `<user>`, SYSTEM veya Administrators olmalı.
  - `<user>` için okuma izni veren bir izin ACE'si bulunmalı.
- İzin ACE'lerinde yalnız `<user>`, SYSTEM ve Administrators bulunabilir.
  - Everyone, Authenticated Users, Users, Guests, Anonymous, Interactive ve başka herhangi bir hesap SID'i **FAIL** sayılır.
  - İstisna: `%LOCALAPPDATA%`'tan miras gelen AppContainer yetenek SID'i (`S-1-15-3-…`). Bu bir hesap değil ve standart kullanıcı token'ı onu taşıyamaz; ayrıca raporlanıyor. Aynı SID açık ACE olarak gelirse FAIL.
- Farklı bir kullanıcı hesabı oluşturulmadı. "Başka standart kullanıcı" kontrolü ACL analiziyle yapılıyor.

## 4. Eski ve yeni ACL davranışı karşılaştırması

**Normal oturumdaki kendi kendine testte ölçülen SDDL (`<user>` ile anonimleştirildi):**

| Nesne | Eski (`mkdtemp` → taşı) | Yeni (`inherited_staging_dir` → taşı) |
|---|---|---|
| Hazırlama dizini | `D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)` (korumalı) | Ebeveynle aynı, tümü `ID` |
| Yayımlanan `zeek\` | `D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)` (korumalı DACL'i taşıyor) | `D:AI(…ID…)`; `<user>:FA` miras |
| `zeek\conn.log` | `D:(A;ID;FA;;;SY)(A;ID;FA;;;BA)(A;ID;FA;;;OW)`; `<user>` yok | `D:AI(A;ID;FA;;;<user>)…` |
| Denetleyici kararı | `dacl_protected`, `explicit_ace`, `user_has_no_read_ace` (**PASS üretmiyor**) | Sorun yok |

**N1 (negatif senaryo, gerçek yükseltilmiş ve normal bağlam): PASS**
- Yükseltilmiş `prepare` eski akışı yeniden üretti:
  - `mkdtemp` dizini: `O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)`
  - taşınan `zeek\`: `O:BAD:P(…aynı…)`
  - `conn.log`: `O:BAD:(A;ID;FA;;;SY)(A;ID;FA;;;BA)(A;ID;FA;;;OW)`
- Normal token ile eski `conn.log` okuması **access_denied** verdi; eski `zeek\` güvenlik tanımlayıcısı da **access_denied**. Faz 4C'deki sorun aynen yeniden üretildi.
- Denetleyici eski ACL'leri reddetti: `dacl_protected`, `explicit_ace`, `user_has_no_read_ace`.
- Yeni yöntemle aynı oturumda üretilen `zeek\conn.log` normal token ile **okundu** (A3). Düzeltme okunabilirliği gerçekten geri getiriyor.

Normal oturumdaki önceki kendi kendine testte eski çıktı okunabilmişti. Bu beklenen sonuçtu: sahip `<user>` olduğunda OW ACE'si erişim veriyor.

## 5. Dosya mirası ve izin analizi

**Gerçek `%LOCALAPPDATA%` ACL'i (salt okunur, anonimleştirildi):**
```
O:<user>D:AI(A;ID;FA;;;S-1-15-3-<paket-yeteneği>)(A;OICIIOID;GA;;;S-1-15-3-<paket-yeteneği>)(A;OICIID;FA;;;<user>)(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)
```
- Test profili ve altındaki her şey bu ACL'den `<user>:FA`, `SY:FA` ve `BA:FA` alacak.
- Ayrıca bir AppContainer yetenek SID'inin `GA` ACE'sini miras alacak. Bu ACE kullanıcının kendi profil yapılandırmasından geliyor, AğNöbet eklemiyor.
- Everyone, Authenticated Users ve başka hesap yok.

**Denetleyici negatif testleri** (`test_phase4g_acl_judge.py`, 17 test, PASS): Aşağıdakilerin her biri PASS **üretmiyor**:
- Everyone, Authenticated Users, Users veya başka bir hesap SID'i
- açık yetenek ACE'si
- korumalı DACL
- açık (miras dışı) kullanıcı ACE'si
- yanlış sahip (başka hesap, Everyone)
- okuma izninin olmaması ve deny ACE
- ebeveynle uyuşmayan ACE kümesi

Aynı testler kanıttaki SID'lerin anonimleştirildiğini ve adımların yanlış güvenlik bağlamında reddedildiğini de doğruluyor.

## 6. Temizlik kanıtı

| Öğe | Durum |
|---|---|
| Kendi kendine test dizini (scratchpad) | Silindi |
| `%LOCALAPPDATA%\AgNobet-Phase4G-ACL-*` | Şu an **0** (henüz oluşturulmadı) |
| Kabul sonrası temizlik | **Henüz yapılmadı.** Kullanıcı talimatıyla bekletiliyor; yükseltilmiş `cleanup` gerekiyor. |
| Test profili | `%LOCALAPPDATA%\AgNobet-Phase4G-ACL-cfc652810904` (1 adet, işaretli) |
| Kanıt | `docs/evidence/phase4g-zeek-acl/acl-evidence.json` yazıldı ve anonimleştirildi (kullanıcı SID'i ve hesap adları yok) |

**`cleanup` adımının kuralları:**
- Yalnız işaret dosyası (`phase4g-test-profile.json`, `phase: 4G`, eşleşen `testId`) olan ve adı `AgNobet-Phase4G-ACL-[0-9a-f]{12}` biçimindeki dizinleri siliyor. Başka hiçbir yola dokunmuyor.
- N1'in eski çıktısını yalnız Administrators okuyabildiği için temizlik yükseltilmiş oturum gerektiriyor.
- Sonuç kişisel bilgi içermeden `docs/evidence/phase4g-zeek-acl/cleanup-evidence.json` dosyasına yazılıyor.
- ACL kanıtı `verify` tarafından `docs/evidence/phase4g-zeek-acl/acl-evidence.json` dosyasına yazılıyor. Bu dosyada kullanıcı SID'i `<user>`, diğer hesaplar `<other-account>`, yollar `<test-profile>/…` olarak geçiyor.

## 7. Regresyon test sonuçları (normal oturum, medium bütünlük)

| Test | Sonuç |
|---|---|
| `test_staging_acl.py` | **PASS** (4/4; normal oturum) |
| `test_ids_engines.py`, `test_wsl_zeek.py`, `test_native_suricata.py`, `test_capture_service.py`, `test_phase4g_acl_judge.py` + staging | **PASS:** 103 geçti, 13 atlandı. Atlananlar gerçek motor kapısı (`real_engines_not_requested`). |
| `test_phase4g_acl_judge.py` (yeni) | **PASS** (17/17) |
| Tüm backend pytest (`deploy/professional-live`) | **PASS:** 551 geçti, 18 atlandı |
| Kaynak ayrımı (`test_evidence_origin.py`, tüm pakette) | **PASS** |
| A1 (yükseltilmiş) | **PASS** |
| A2 (yükseltilmiş) | **PASS** |
| A3 (normal) | **FAIL** (ortamdan miras gelen `CodexSandboxUsers` RX ACE'si) |
| A4 (normal) | **FAIL** (aynı ACE; `.staging-*` yok) |
| N1 (yükseltilmiş + normal) | **PASS** |
| `graphify update .` | Çalıştırıldı |

## 8. Kalan engeller

1. **A3/A4 FAIL: ortam ACE'si.** Kullanıcı profilindeki `CodexSandboxUsers` (2 yerel kum havuzu hesabı) okuma izni AğNöbet profiline de miras geçiyor. Muhtemelen gerçek Faz 4C kabul profiline ve repo'ya da geçiyor; buna dokunulmadı. Seçenekler, hepsi kullanıcı kararı:
   - **(a) Ürün düzeltmesi (önerilen).** AğNöbet profil kökünü açık ve korumalı bir DACL ile oluşturur: yalnız `<user>`, SYSTEM ve Administrators. Bu bir kod değişikliği ve onay gerekiyor. Ardından altındaki her şey bu DACL'i miras alır ve sonuç ebeveyn ortamından bağımsız olur. Düzeltmeden sonra 4G yeniden koşulur.
   - **(b) Ortam düzeltmesi.** Codex kum havuzu ACE'lerinin kaldırılması. Sistem ve başka ürün yapılandırması; bu fazın kapsamı dışında.
   - **(c) Belgelenmiş istisna.** Kullanıcı bu ACE'yi kabul edilebilir sayarsa A3/A4 "istisnalı" olarak kayda geçer. ACCEPTED yine kullanıcı kararıyla verilir.
2. **Temizlik.** Yükseltilmiş `cleanup` bekleniyor.
2. **`wsl_zeek.analyze()` geri dönüş yolu.** Profil ebeveyni yoksa `tempfile.TemporaryDirectory()` kullanıyor; bu, eski korumalı DACL davranışı. Ürün bu fonksiyonu çağırmıyor, ama ileride kullanılırsa sorun geri gelir. Öneri: ebeveyni oluşturup her zaman `inherited_staging_dir` kullanmak. Küçük bir kod değişikliği, onay gerekiyor.
3. **B1.** Gerçek bir `lab_live` kabulünden sonra yeni `zeek\` dizininin normal oturumdan okunabildiği ayrıca doğrulanmalı. Bu, gerçek motor ve yakalama gerektiriyor; bu fazın kapsamında değil.
4. **Eski kabul profili.** Faz 4C kabul profilindeki erişilemeyen `zeek\` dizini değişmedi (Faz 4D'de belgelenen P5 seçeneği).

## 9. Windows sürüm paketine etkisi

- Ürün kodu değişmedi. Paket içeriği ve paket politikası (Faz 4F) etkilenmiyor.
- `scripts/phase4g_acl_acceptance.py` pakete girmiyor (`RUNTIME_MODULES` dışında).
- `docs/evidence` politika gereği paketten reddediliyor.
- A1–A4 kabul edilirse sürüm engeli **R3 (Zeek ACL yükseltilmiş doğrulama)** kapanır. Kalan sürüm engelleri: R1 (paket yeniden kabulü) ve R2 (Next standalone denetimi).

## 10. Kullanıcının çalıştıracağı adımlar

1. **Yükseltilmiş PowerShell** (Yönetici olarak çalıştır, aynı hesap):
   ```powershell
   cd <repo>; .\.venv\Scripts\python.exe -B scripts\phase4g_acl_acceptance.py prepare
   ```
2. **Normal oturum** (Claude çalıştırır): `verify`. Bu adım A3, A4 ve N1'i ölçer.
3. **Yükseltilmiş PowerShell:**
   ```powershell
   cd <repo>; .\.venv\Scripts\python.exe -B scripts\phase4g_acl_acceptance.py cleanup
   ```
4. **Normal oturum** (Claude çalıştırır): `status`, ardından rapor son hâline getirilir.
