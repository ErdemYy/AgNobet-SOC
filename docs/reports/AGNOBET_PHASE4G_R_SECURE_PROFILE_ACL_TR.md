# AğNöbet — Faz 4G-R: Güvenli Profil ACL Sertleştirmesi ve Kabulün Kurtarılması

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **HEAD:** `a14b86f` (doğrulandı; commit yapılmadı)
- **Karar:** Seçenek (a). AğNöbet profil kökü için açık ve korumalı DACL.
- **Durum:** **ACCEPTED / CLOSED.** Güvenli profil kodu ve testleri tamam. Faz 4G yeniden kabulü gerçek yönetici ve normal kullanıcı bağlamlarında **A1, A2, A3, A4 ve N1 PASS** (`accepted=true`, test `1d83eb3f06c2`). Yükseltilmiş temizlik doğrulandı.

**Bu fazda dokunulmayanlar:**
- `CodexSandboxUsers` ve üyeleri; Windows, `%LOCALAPPDATA%` ve `Documents` ACL'leri.
- Mevcut AğNöbet profilleri ve Faz 4C kanıtları.
- Suricata, Zeek, WSL, Docker, dumpcap; yakalama yapılmadı, PCAP oluşturulmadı.
- BitLocker ve `lab_live` anahtarları.
- EXE, ZIP ve USB kiti üretilmedi; commit ve push yapılmadı.

## 0. Ön doğrulama

| Kontrol | Sonuç |
|---|---|
| HEAD | `a14b86fbbb4b71fec437cbba7bdce7691522fabe` |
| Faz 4G temizlik kanıtı | `cleanup-evidence.json`: `removed=[AgNobet-Phase4G-ACL-cfc652810904]`, `errors=[]`, `remaining=[]`. Yükseltilmiş ve high bağlamda yapılmış. |
| Test profili | `%LOCALAPPDATA%\AgNobet-Phase4G-ACL-*` sayısı **0** (salt okunur doğrulama). Cleanup yeniden çalıştırılmadı. |
| Çalışma ağacı | Faz 4G dosyaları (betik, denetleyici testi, rapor, kanıt) ve `.claude/launch.json` izlenmeyen dosya olarak duruyor, korundu. |

## 1. Gerçek kök neden

Faz 4G'deki ek ACE'nin kaynağı salt okunur ACL incelemesiyle izlendi. SID ve hesap adları maskelendi.

| Dizin | Yabancı ACE | Tür |
|---|---|---|
| `C:\Users\<user>` | Yok (korumalı DACL) | — |
| `C:\Users\<user>\Documents` | `CodexSandboxUsers`: `(A;OICI;0x1200a9)` | **Açık** (miras değil), okuma ve yürütme |
| `<repo>` (`Documents\AgNobet`) | `CodexSandboxUsers` + 2 çözülemeyen SID: `(A;OICI;0x1301bf)` | **Açık**, Modify; ayrıca `Documents`'tan miras RX |
| `%LOCALAPPDATA%\Temp` | `CodexSandboxUsers` + 1 çözülemeyen SID: Modify | **Açık**, ayrıca miras RX |
| `%LOCALAPPDATA%\Programs` | `CodexSandboxUsers` RX | **Miras** |
| `%LOCALAPPDATA%` altındaki 73 klasörün 53'ü | `CodexSandboxUsers` RX | Miras |

- **Kök neden:** Profil `mkdir` ile, ACL verilmeden oluşturuluyordu. Bu yüzden üst klasörün verdiği her izni miras alıyordu. Bu makinede başka bir ürünün kum havuzu grubu (`CodexSandboxUsers`, 2 yerel hesap) kullanıcı klasörlerine okuma izni eklemiş; bu izin AğNöbet profiline ve Zeek kanıtına kadar iniyordu.
- **Sanallaştırma:** Claude masaüstü uygulamasının içinden okunan `%LOCALAPPDATA%` ACL'inde bu ACE görünmüyor; onun yerine bir paket yetenek SID'i (`S-1-15-3-…`) görünüyor. Bu, uygulamanın `%LOCALAPPDATA%` görünümünün sanallaştırıldığını gösteriyor. Gerçek ebeveyn ACE'si bir alt kademede, `Programs` gibi klasörlerde açıkça miras olarak görülüyor. Gerçek ebeveyn yalnız uygulama dışındaki bir kabukta `icacls $env:LOCALAPPDATA` ile görülebilir.
- **Sonuç:** Çözüm ebeveynden bağımsız olmalı. Profil kökü mirası keser ve izinleri kendisi tanımlar.

## 2. Güvenli profil ACL tasarımı (`agnobet-secure-profile-v1`)

**Yeni profil kökünün SDDL'i:**
```
O:<user-SID>D:P(A;OICI;0x1301bf;;;<user-SID>)(A;OICI;FA;;;S-1-5-18)(A;OICI;FA;;;S-1-5-32-544)
```

| Kimlik (SID ile) | Hak | Gerekçe |
|---|---|---|
| Token'daki kullanıcı SID'i | **Modify** (`0x1301bf`): okuma, yazma, oluşturma, silme. `WRITE_DAC` ve `WRITE_OWNER` ACE'si yok. | Uygulamanın ihtiyacı. Sahip olduğu için DACL'i okuma ve onarma hakkı örtük olarak korunuyor. |
| SYSTEM (`S-1-5-18`) | Full Control | İşletim sistemi işlemleri, yedekleme ve indeksleme |
| BUILTIN\Administrators (`S-1-5-32-544`) | Full Control | Yönetim ve kurtarma. Normal oturumda bu grup deny-only olduğu için ek erişim vermez. |

**Tasarım koşulları:**
- **Mirasın kesilmesi.** `D:P` korumalı DACL üst klasörden hiçbir şey almaz. Böylece Everyone, Users, Authenticated Users, `CodexSandboxUsers`, diğer hesaplar ve AppContainer yetenekleri kökte bulunmaz.
- **Alt dizinler.** Kökteki her ACE `OICI`. Alt dizin ve dosyalar yalnız bu üç kimliği miras alır (`ID`). Bu gerçek API ile test edildi.
- **Yarış ve null DACL yok.** Dizin tek bir `CreateDirectoryW(path, SECURITY_ATTRIBUTES)` çağrısıyla, güvenlik tanımlayıcısıyla birlikte oluşturuluyor. Dizinin miras ya da boş ACL ile var olduğu bir an yok; sonradan `SetSecurityInfo` uygulanmıyor.
- **Fail-closed.** Oluşturmadan sonra DACL geri okunuyor ve politikayla birebir karşılaştırılıyor. Uyuşmazlık, okunamama, oluşturma hatası, reparse point ya da farklı kullanıcı SID'i durumunda boş dizin kaldırılıyor ve `ProfileSecurityError` yükseliyor. Sunucu dosya yazmadan duruyor.
- **SID'ler.** Kullanıcı SID'i işlem token'ından (`TokenUser`) okunuyor; kullanıcı adı kullanılmıyor. Kullanıcı SID'i biçimi doğrulanıyor. Token dışı bir SID verilirse `user_sid_mismatch` hatası veriliyor; ayrıca Windows'un kendisi de yabancı sahibi reddediyor (test edildi).
- **Yükseltilmiş ve normal token.** Aynı kişinin iki token'ında kullanıcı SID'i aynı. Sahip her durumda kullanıcı SID'i; yükseltilmiş oluşturmada da öyle. Böylece kişinin normal oturumu profilin sahibi olur ve erişimi korunur.
- **Kalıcı yönetici gerekmez.** Uygulama normal kullanıcıyla açılır; profil oluşturmak yetki gerektirmez.
- **Kapsam.** Yalnız yeni AğNöbet profil kökü. Üstteki kapsayıcılar (ör. `%LOCALAPPDATA%\AgNobet`) kendi ACL'leriyle `mkdir` ile oluşuyor; sistem, kullanıcı profili ve Codex klasörlerinin ACL'lerine dokunulmuyor.

## 3. Kod değişiklikleri

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/secure_profile.py` (yeni) | `ensure_profile`, `assess`, `judge_root`, `current_user_sid`, `read_sddl`, atomik `_create_with_dacl` |
| `deploy/professional-live/launch.py` | `profile_lock`: `profile.mkdir(...)` yerine `secure_profile.ensure_profile(profile)`. Merkezi oluşturma noktası. |
| `deploy/professional-live/server.py` | `LabServer.__init__` profili oluşturuyor ya da salt okunur değerlendiriyor (`self.profile_security`). Bu, ikinci giriş noktası; testler ve doğrudan sunucu kullanımı için. Eski, mirasçı profilde `/health/ready` yanıtına `warnings: ["profile_acl_not_hardened"]` ekleniyor; yanıt 200 kalıyor. |
| `deploy/professional-live/wsl_zeek.py` | `TemporaryDirectory` geri dönüş yolu kaldırıldı. Zeek çıktısı her zaman profil içinde, `inherited_staging_dir` ile hazırlanıyor (Faz 4G kalan riski 2). |
| `deploy/professional-live/build.py` | `secure_profile.py` pakete eklendi (`RUNTIME_MODULES`). |
| `apps/web/src/i18n/dictionaries/tr.ts`, `en.ts` | `profile_acl_not_hardened` uyarı metni |
| `scripts/phase4g_acl_acceptance.py` | Test profili kökü ürünün `ensure_profile` fonksiyonuyla oluşturuluyor ve `judge_root` politikasıyla denetleniyor. A1 artık yükseltilmiş oturumda `test_secure_profile.py` testlerini de koşuyor. A4'e `CodexSandboxUsers` için Windows'un `GetEffectiveRightsFromAcl` değerlendirmesi eklendi (0 olmalı). AppContainer istisnası **kaldırıldı**; ölçüt gevşemedi, sıkılaştı. |
| Testler | `test_secure_profile.py` (yeni, 35), `test_phase4g_acl_judge.py` (yetenek SID'i artık FAIL), `test_npcap_preflight.py` (yeni profil yolu), `status-restricted.test.tsx` (profil uyarısı TR/EN) |

## 4. Test sonuçları

**Test türleri:**
- **Gerçek:** Windows API ile bu token'da oluşturulan dizinler ve okunan gerçek DACL'ler.
- **ACL değerlendirmesi:** Windows'un `GetEffectiveRightsFromAcl` ile bir SID'e ne vereceğini hesaplaması. Bu, gerçek bir oturum açma değil.
- **Enjeksiyon:** Hata yolunu zorlamak için bir Windows çağrısının yerine konan sahte fonksiyon.

**Mock ve tek token'lı testler kullanıcılar arası kabul kanıtı sayılmaz.**

| Senaryo | Test | Tür | Sonuç |
|---|---|---|---|
| Yeni güvenli profil oluşturma | `test_real_new_profile_gets_exactly_the_policy_dacl` | Gerçek | PASS |
| Doğru kullanıcı SID'i ve sahiplik | `test_real_user_sid_is_the_token_user_and_owns_the_profile` | Gerçek | PASS |
| SYSTEM ve Administrators erişimi | `test_acl_eval_user_system_administrators_have_their_rights` | ACL değerlendirmesi | PASS |
| İstenmeyen miras izinlerinin engellenmesi (ortam ACE'si + Users/Everyone ebeveyni) | `test_real_unwanted_parent_aces_do_not_reach_the_profile` | Gerçek | PASS |
| `CodexSandboxUsers` profil ACL'inde yok, etkin hakkı 0 | `test_real_codex_sandbox_group_is_not_in_the_profile` | Gerçek + ACL değerlendirmesi | PASS |
| Alt dizinlere güvenli miras | `test_real_children_inherit_only_the_profile_aces` | Gerçek | PASS |
| Normal kullanıcı erişimi (aynı token: yaz, oku, atomik değiştir, sil) | `test_real_the_application_can_work_in_its_profile` | Gerçek | PASS |
| Zeek hazırlama çıktısı güvenli profilde | `test_real_zeek_staging_inside_a_secure_profile_keeps_the_profile_aces` | Gerçek (tek token) | PASS. **Yükseltilmiş → normal okuma: Faz 4G A2/A3 bekleniyor.** |
| ACL uygulanamazsa güvenli durdurma | `test_injected_acl_not_applied_…`, `…unreadable_acl…`, `…create_failure…` | Enjeksiyon | PASS |
| Yanlış kullanıcı SID'i | `test_real_wrong_user_sid_fails_closed…`, `test_real_windows_refuses_a_foreign_owner_too`, `test_real_secure_profile_is_not_secure_for_another_user_sid` | Gerçek | PASS |
| Mevcut profilin korunması | `test_real_existing_profile_is_never_modified` | Gerçek | PASS (SDDL öncesi ve sonrası aynı) |
| Eşzamanlı oluşturucu | `test_injected_concurrent_creator_is_assessed_not_modified` | Enjeksiyon | PASS |
| Yetkisiz başka kullanıcı ve geniş grupların reddi | `test_acl_eval_no_access_for_broad_groups_or_another_user` (Everyone, Authenticated Users, Users, Interactive, başka hesap) | ACL değerlendirmesi | PASS (hak 0) |
| Reparse point profili | `test_reparse_point_profile_is_refused` | Gerçek (junction) | PASS |
| Politika denetleyicisi yanlış kökü geçirmiyor (12 durum) | `test_policy_checker_…` | Saf | PASS |

**Regresyon (normal oturum, medium bütünlük):**

| Paket | Sonuç |
|---|---|
| `test_secure_profile.py` | **PASS:** 35/35 |
| `test_staging_acl.py` | **PASS:** 4/4 |
| `test_phase4g_acl_judge.py` | **PASS:** 17/17 |
| Hedefli: IDS, WSL Zeek, Npcap, paket politikası, runtime modülleri, ACL | **PASS:** 182 geçti, 4 atlandı |
| Tüm backend pytest | **PASS:** 586 geçti, 18 atlandı. Atlananlar gerçek motor kapısı, platform ve yetki gerektiren symlink testi. |
| Vitest (tamamı) | **PASS:** 667/667 |
| `tsc --noEmit` / ESLint | **PASS:** 0 / 0 |
| Ruff (F, B, S, PL; yeni modüller) | **PASS** |
| **Uygulama açılışı (normal oturum)** | **PASS.** `launch.profile_lock` ve `LabServer` geçici yeni bir profille açıldı; profil `secure`, `/health/ready` 200 ve uyarısız. Geçici dizin silindi. Gerçek profil kullanılmadı. |
| Faz 4G betiği kendi kendine testi (normal oturum, scratchpad) | Altta yatan ölçümler temiz. Kök politikaya uygun; `conn.log` yalnız `<user>`, SY ve BA; `CodexSandboxUsers` etkin hakkı 0. Sonuç satırları doğru olarak **NOT VERIFIED** (yükseltilmiş bağlam yok). Dizin silindi. |
| A1, A2, A3, A4, N1 (yetki sınırı kabulü, gerçek yükseltilmiş ve normal token) | **PASS:** `accepted=true`; ayrıntı Faz 4G raporunun "Yeniden kabul sonucu" bölümünde |

## 5. Eski profillerin korunması

- Mevcut profillerin hiçbirinin ACL'i değiştirilmedi. `ensure_profile` var olan bir dizinde yalnız `assess` çalıştırıyor.
- **Salt okunur değerlendirme:** `%LOCALAPPDATA%\AgNobet\ProfessionalLive` ve `professional-soc-live` altındaki 49 oturum klasörü, toplam 50 profil, hepsi **`inherited`** (mirasçı, korumasız). Bu uygulamanın görünümünde trustee'ler yalnız `user` ve `system`. Uygulamanın `%LOCALAPPDATA%` görünümü sanallaştırılmış olabileceği için gerçek kabuktaki ACL ayrıca doğrulanmalı.
- Eski profil açıldığında uygulama çalışmaya devam ediyor. Hazırlık ekranı "Güvenlik uyarıları" altında `profile_acl_not_hardened` gösteriyor.
- **Gelecekteki migrasyon planı** (uygulanmadı; açık onay gerektirir):
  1. Profilin seçilmesi; kapatılmış uygulama ve kilit kontrolü.
  2. `icacls <profil> /save <yedek> /T` ile ACL yedeği ve içerik hash listesi.
  3. Yeni güvenli kök oluşturma (`ensure_profile`) ve içeriğin aynı birimde taşınması (`MoveFileEx`). Taşınan nesnelerin miras ACE'leri `icacls /reset /T` ile yalnız yeni kökten yeniden hesaplanır. Bu, sistem ACL'i değil, yalnız AğNöbet profil ağacı.
  4. Hash karşılaştırması, `assess`, yedekten geri dönüş yolu (`icacls /restore`) ve kullanıcı onayıyla eski kökün silinmesi.
  5. Faz 4C kabul profili ve kanıtları migrasyon dışında bırakılır. Kanıt değeri için orijinal ACL'leri korunur.

## 6. Yönetici ve normal kullanıcı kabul planı (Faz 4G yeniden kabulü)

Ölçütler gevşetilmedi. Kök `judge_root` politikasına birebir uymalı. Alt dizinlerde açık ACE bulunmamalı, ACE kümesi ebeveynle aynı olmalı ve yalnız `<user>`, SY ve BA bulunmalı. Hiçbir istisna yok.

| # | Bağlam | Adım | Kabul ölçütü |
|---|---|---|---|
| A1 | Yükseltilmiş | `test_staging_acl.py` + `test_secure_profile.py` | Hata yok; 4 staging testi PASS; güvenli profil testleri PASS |
| A2 | Yükseltilmiş | Güvenli test profili (`ensure_profile`) + sahte motorlu `analyze_offline` | `created=true`, `state=secure`; `zeek\conn.log` oluşur; `.staging-*` yok |
| A3 | Normal | `conn.log` oku ve hash'ini karşılaştır; kök politikası; alt dizinlerde miras ve trustee | Okuma başarılı, `profileRootPolicyProblems=[]`, `problems` boş |
| A4 | Normal | `.staging-*` yok; diğer trustee yok; AppContainer yok; `CodexSandboxUsers` etkin hakkı 0 | Hepsi boş veya 0 |
| N1 | Yükseltilmiş + normal | Eski `mkdtemp` akışı | Normal token'da `access_denied` |
| C | Yükseltilmiş | `cleanup` yalnız işaretli test profilini siler | `removed` 1, `errors=[]`, `remaining=[]` |

Kullanıcıdan yeni hesap açması istenmedi. Gerçek profillerde test yapılmıyor.

## 7. Kalan güvenlik riskleri

1. **Faz 4G yeniden kabulü PASS** (A1–A4, N1) ve temizlik doğrulandı. Bu fazdan kalan açık risk yok; aşağıdakiler ortam ve sonraki işler.
2. **Eski profiller** (50 adet) mirasçı. Ebeveyndeki yabancı izinler onlara da geçebilir. Uygulama bunu uyarıyla gösteriyor; düzeltme ayrı ve onaylı bir migrasyon gerektiriyor.
3. **Repo ve `Temp` üzerinde yabancı Modify izinleri.** `CodexSandboxUsers` ve 2 çözülemeyen SID'in repo (`<repo>`) ve `%LOCALAPPDATA%\Temp` üzerinde açık Modify izni var. Kum havuzu hesapları repo dosyalarını değiştirebilir. Bu, AğNöbet dışı bir ortam yapılandırması; kapsam dışında bırakıldı ve değiştirilmedi. Kullanıcının bilgisine sunuluyor.
4. **Uygulamanın `%LOCALAPPDATA%` görünümünün sanallaştırılması**, bu oturumdan yapılan ACL gözlemlerinin bir kısmını sınırlıyor. Kesin ebeveyn ACL'i gerçek kabukta `icacls` ile görülmeli.
5. **Başka geçici kullanımlar.** `server.engines_analyze` ve `demo_studio` girdi PCAP'ini profil içindeki bir `TemporaryDirectory`'de kısa süre tutuyor. Bunlar korumalı ve 0o700; yayına taşınmıyor; risk yok, bilgi amaçlı.

## 8. Nihai Windows paketine etkisi

- `secure_profile.py` pakete giriyor (`RUNTIME_MODULES`). Paket politikası (Faz 4F) bu dosya için sorun bildirmiyor.
- Paketlenmiş uygulama ilk açılışta profili güvenli DACL ile oluşturur. Ek yetki ya da kurulum adımı gerekmez.
- Var olan bir profil, örneğin önceki sürümden kalan, olduğu gibi kullanılır ve uyarı gösterilir.
- **Sürüm engelleri:**
  - **R3 (Zeek ACL):** Faz 4G yeniden kabulü PASS olursa kapanır.
  - **R1 (paket yeniden kabulü)** ve **R2 (Next standalone denetimi)** açık kalıyor.

## 9. Kullanıcının çalıştıracağı adımlar

1. **Yükseltilmiş PowerShell** (aynı hesap, "Yönetici olarak çalıştır"):
   ```powershell
   cd <repo>; .\.venv\Scripts\python.exe -B scripts\phase4g_acl_acceptance.py prepare
   ```
2. **Normal oturum** (Claude): `verify`. Bu adım A3, A4 ve N1'i ölçer.
3. **Yükseltilmiş PowerShell:**
   ```powershell
   cd <repo>; .\.venv\Scripts\python.exe -B scripts\phase4g_acl_acceptance.py cleanup
   ```
4. **Normal oturum** (Claude): `status` çalıştırılır ve Faz 4G raporu son hâline getirilir.
5. **İsteğe bağlı, salt okunur** (uygulama dışındaki normal PowerShell): `icacls $env:LOCALAPPDATA` ile gerçek ebeveyn ACL'i görülebilir.

## 10. Kapanış (2026-12-12)

| Kontrol | Sonuç |
|---|---|
| Yeniden kabul (test `1d83eb3f06c2`) | A1 PASS (39 test), A2 PASS, A3 PASS, A4 PASS (`CodexSandboxUsers` etkin hakkı 0), N1 PASS; `accepted=true` |
| Yükseltilmiş temizlik | `removed=[AgNobet-Phase4G-ACL-1d83eb3f06c2]`, `errors=[]`, `remaining=[]` |
| Normal oturumda `status` | `remainingTestProfiles=[]` |
| Güvenli profil kodu, gerçek kabul profilleri, sistem ACL'leri | Kapanış adımında değiştirilmedi |
| Kanıt | `docs/evidence/phase4g-zeek-acl/acl-evidence.json` ve `cleanup-evidence.json` (ikinci koşu). İlk denemenin JSON dosyaları üzerine yazılmıştı; ilk denemenin kaydı Faz 4G raporunda metin olarak duruyor. Betik artık koşu başına ayrı dosya yazıyor. |

**Kalan sürüm engelleri:**
- **R1:** Faz 4C–4G-R kodu paketlenmiş olarak temiz çıkarma kabulünden geçmedi (son kabul v1.2.3).
- **R2:** Paket politikası Next.js standalone çıktısı ve `node_modules` üzerinde gerçek veriyle denenmedi.

Kapananlar: R3 (Zeek ACL), R4 (Npcap), R6 (LF).

**Engel olmayan açık konular:**
- 50 eski profil mirasçı; onaylı ve yedekli migrasyon planı Bölüm 5'te.
- Repo ve `Temp` üzerindeki yabancı Modify ACE'leri (ortam).
- B1: gerçek `lab_live` sonrası okunabilirlik kontrolü.
- Rev 2 adayının bağımsız veriyle doğrulanması: NOT VERIFIED.
- R9: fiziksel adaptör yolunda Npcap ön kontrolü yok.

