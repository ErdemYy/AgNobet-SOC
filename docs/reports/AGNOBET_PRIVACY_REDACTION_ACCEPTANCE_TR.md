# AğNöbet — Eski kanıtlarda gizlilik maskeleme kabulü

10 Aralık 2026 · Dal `checkpoint/final-completion-phase1` · Başlangıç HEAD'i `55058de625cb7117fd84b93d16305d44094df9f7`

Bu checkpoint, daha önce commit edilmiş kabul kanıtlarındaki Windows makine adını ve yerel kullanıcı dizinini maskeler. Git geçmişi yeniden yazılmadı, push yapılmadı, ZIP üretilmedi. Docker/WSL başlatılmadı, yakalama veya ağ taraması yapılmadı. Hiçbir test sonucu yeniden üretilmedi ya da değiştirilmedi. Maskelenen değerler bu rapora ve konsol çıktılarına yazılmadı; tüm taramalar yalnız sayı ve maskeli bağlam döndürdü.

## 1. Maskelenen dosyalar

Toplam **61 dosya** değişti; 227 satır yerinde değişti (227 ekleme / 227 silme, satır sayıları aynı).

| Grup | Dosya | Değişiklik |
|---|---|---|
| JUnit XML (`docs/evidence/test-stability/{baseline 8, final 10, stress 10}`) | 28 | `hostname="<makine adı>"` → `hostname="redacted-host"`, dosya başına 1 kez, toplam 28 |
| Markdown rapor (`docs/reports/*`, `docs/PROFESSOR_TRAINED_AI_DEMO_TR.md`) | 28 | `C:\Users\<kullanıcı>` / `C:/Users/<kullanıcı>` / `C:\\Users\\<kullanıcı>` → `%USERPROFILE%` |
| JSON kanıt (`docs/evidence/windows-package-phase2/*`) | 4 | aynı yol maskelemesi, JSON kaçışları korunarak |
| Çalıştırılabilir kanıt betiği (`docs/evidence/ddos-false-positive/cases.py`) | 1 | mutlak `sys.path` satırı, aynı dizine çözülen depo-göreli `Path(__file__).resolve().parents[3] / "deploy" / "professional-live"` ifadesiyle değiştirildi |

Yol maskelemesinde toplam 238 eşleşme değişti. Yolların geri kalanı (`\Documents\AgNobet\…`, `\AppData\Local\AgNobet\…`) aynen kaldı, böylece teknik anlam korunuyor. Ürün kaynak kodu, testler, yapılandırma ve paketleme betikleri değişmedi; uygulamanın gerçek çalışma yolları `%LOCALAPPDATA%`/`Path.home()` üzerinden zaten göreli çözülüyor.

## 2. Korunan kanıtlar ve hash'ler

SHA-256 ile sabitlenen dosyalar, her hedef dosyanın hem `HEAD` içeriğinin hem de çalışma kopyasının (CRLF) tam SHA-256 değeri ve 12 karakterlik öneki depodaki tüm izlenen dosyalarda aranarak belirlendi.

- **22 dosya** `docs/reports/V1_92_FILE_OVERLAY_DECISION_MATRIX.md` içindeki karar matrisinde tam SHA-256 ile kayıtlı. Bunlar **değiştirilmedi**; kayıtlı hash'leri geçerliliğini koruyor. İçlerinde kullanıcı dizini hâlâ geçiyor (bkz. bölüm 6).
- Başka hiçbir dosya, hedef dosyalardan birinin hash'ini veya önekini içermiyor. 28 XML hiçbir yerde hash ile sabitli değil; raporlar yalnız dizine atıf yapıyor.
- Matrisin kendisi maskelendi, ama yalnız yol metni değişti; içindeki hash değerleri, durumlar ve öneriler aynı. Matrisin kendi hash'i başka bir yerde kayıtlı değil.

**Sabitli ve maskelenmeden bırakılan 22 dosya için gizlilik notu:** Aşağıdaki raporlar Faz 4Q overlay kararının parçası olarak hash ile kayıtlıdır. İçlerindeki `C:\Users\<kullanıcı>\…` yolları, yerel Windows profilinin ev dizinini (`%USERPROFILE%`) gösterir; başka kişisel veri içermez. Kabul zincirini bozmamak için içerikleri değiştirilmedi. Push öncesinde bölüm 7'deki yollardan biriyle ele alınmalıdır.

`V1_DOCKER_ENGINE_ADAPTER_ACCEPTANCE_MATRIX.md`, `V1_DOCKER_INVENTORY_RECONCILIATION.md`, `V1_FINAL_CANDIDATE_MANIFEST_PROPOSAL.md`, `V1_LOW_MEMORY_PYTHON_TEST_MATRIX.md`, `V1_LOW_MEMORY_RESOURCE_EVIDENCE.md`, `V1_PHASE_4F_CHECKPOINT_REPORT.md`, `V1_PHASE_4MA2_SECURE_ENGINE_ADAPTER.md`, `V1_PHASE_4MA31_PLATFORM_PROVIDER.md`, `V1_PHASE_4MA32P_RUNTIME_PREPARATION.md`, `V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md`, `V1_PHASE_4MA_SEQUENTIAL_PIPELINE_REPORT.md`, `V1_PHASE_4MB_LOW_MEMORY_PILOT_REPORT.md`, `V1_PHASE_4MQ_GOLDEN_PCAP_RESTORATION.md`, `V1_PHASE_4P1_CANDIDATE_IDENTITY_AUDIT.md`, `V1_PHASE_4P4_CONSOLIDATED_CLOSURE_REVIEW.md`, `V1_PHASE_4P_RELEASE_COMPLETION_AUDIT.md`, `V1_PLATFORM_PROVIDER_ACCEPTANCE_MATRIX.md`, `V1_RELEASE_CANDIDATE_PROVENANCE_MATRIX.md`, `V1_RUNTIME_BRIDGE_QUOTA_LEASE_ACCEPTANCE.md`, `V1_RUNTIME_PREPARATION_SECURITY_REVIEW.md`, `V1_SEQUENTIAL_ENGINE_ACCEPTANCE_MATRIX.md`, `V1_SEQUENTIAL_PIPELINE_SECURITY_REVIEW.md` (hepsi `docs/reports/` altında).

IDS motor pinleri bu checkpoint'te değişmedi: `sensors/` altında değişiklik yok. Suricata profili, kuralları (`502d69d6…`), kurulu `suricata.exe` (`5afc463e…`), Zeek WSL `sandbox.sh` (`6296ed20…`), `wsl.conf` (`073ea61a…`), `agnobet.zeek` (`1ea7a1f5…`) ve lab fikstürü (`4ee8ebdd…`) Faz 4B'de doğrulandığı gibi kalıyor.

## 3. Gitleaks sonucu

**Gitleaks çalıştırılmadı.** Makinede gitleaks ikilisi bulunamadı (PATH, WinGet, kullanıcı araç dizinleri tarandı). İndirip kurmak ayrı izin gerektirdiği için yapılmadı. Daha önceki `gitleaks-package-v1.2.4-redacted.json` kanıtı eski paket taramasına aittir ve bu checkpoint için sonuç olarak sayılmaz.

Yerine özel tarama çalıştırıldı (değerler yazdırılmadan, yalnız sayılarla):

| Denetim | Sonuç |
|---|---|
| Makine adı, izlenen tüm dosyalar | 0 dosya |
| Kullanıcı dizini, izlenen tüm dosyalar | 22 dosya; hepsi bölüm 2'deki sabitli dosyalar |
| Commit yazarı e-postası, izlenen tüm dosyalar | 0 dosya |
| Değişen 61 dosyada özel anahtar, AWS/GitHub/OpenAI/Slack/Google anahtar desenleri | 0 eşleşme |
| Kullanıcı adının yol dışı geçişi | 1: `POST_FORMAT_RECOVERY_REPORT.md` içinde GitHub depo sahibinin hesap adı (`<hesap>/AgNobet`). Bu bir yerel tanımlayıcı değil, deponun yayınlanacağı GitHub hesabıdır; bilerek bırakıldı. |

## 4. XML ve rapor doğrulaması

Her değişen dosya, `HEAD` sürümüne yalnız maskeleme kuralları uygulanarak yeniden üretildi ve çalışma kopyasıyla karşılaştırıldı (satır sonları hariç): **60/60 dosya birebir eşleşti**, yani maskeleme dışında hiçbir bayt değişmedi. `cases.py` ayrıca denetlendi.

| Denetim | Sonuç |
|---|---|
| XML parse (`ElementTree`) | 28/28 |
| Her testsuite için `tests`, `failures`, `errors`, `skipped`, `time`, `timestamp` önce/sonra aynı | 28/28 |
| Her testcase için `classname`, `name`, `time` ve alt öğeler (`failure`/`skipped` vb.) aynı | 28/28 |
| Tüm testsuite'lerde `hostname="redacted-host"` | 28/28 |
| JSON parse | 4/4 |
| Markdown: satır sayısı, her satırdaki tablo ayırıcısı `|` ve kod işareti sayısı aynı | 28/28 |
| `cases.py` derleniyor, Ruff E9/F temiz, yeni yol eski mutlak yolla aynı dizine çözülüyor | geçti |
| Hedefli regresyon: `test_ids_engines.py`, `test_portscan_readiness_contract.py` (docs atıfları içeren testler) | 30 geçti, 1 atlandı |

## 5. Commit

Mesaj: `docs(security): redact historical evidence identifiers`. Commit hash'i teslim mesajında bildirildi; bu rapor commit'in içinde olduğu için kendi hash'ini taşıyamaz (`git log --grep "redact historical evidence identifiers"` ile bulunur).

## 6. Eski Git geçmişinde kalan kişisel bilgiler

Geçmiş yeniden yazılmadığı için aşağıdakiler eski commit'lerde okunabilir durumda kalır:

| Bilgi | Nerede |
|---|---|
| Makine adı | `a2b6f73` (28 XML'in ilk sürümü) |
| Yerel kullanıcı dizini | `a2b6f73`, `105f5c8`, `591e707` ve onları içeren tüm sonraki ağaçlar; ayrıca güncel ağaçta 22 sabitli rapor |
| Commit yazarı e-postası | 24 commit'in tamamında yazar meta verisi olarak; GitHub `noreply` adresi değil |
| Yazar adı | Tüm commit'lerde GitHub hesap adı |

Depoda tanımlı bir remote yok; bu commit'ler hiç push edilmedi.

## 7. İlk GitHub push öncesinde gerekli işlemler

1. **Gitleaks'i kurup tam geçmiş taraması yapın** (`gitleaks git --redact` ve `gitleaks dir --redact`). Kurulum ayrı onay ister.
2. **Geçmişte kalan kimlik bilgileri için karar verin:**
   - *Önerilen:* ilk push'tan önce, açık onayla `git filter-repo` ile
     - eski blob'lardaki makine adını ve kullanıcı dizinini `--replace-text` ile maskeleyin,
     - yazar e-postasını `--mailmap` ile GitHub `noreply` adresine çevirin.
     Bu işlem `a2b6f73` ve sonrasındaki tüm commit hash'lerini (`76f5fe0`, `55058de` ve bu commit dahil) değiştirir. Raporlardaki commit atıfları yeni hash'lerle güncellenmeli, 22 sabitli raporun maskelenmiş hash'leri de V1_92 matrisine yeni bir revizyon notuyla işlenmelidir.
   - *Alternatif:* geçmişi koruyup yalnız güncel ağacı yeni bir tek-commit'lik depo olarak yayınlamak.
   - Geçmiş hiç yeniden yazılmayacaksa bölüm 6'daki bilgiler kabul edilmiş risk olarak yayına girer.
3. **Gelecek commit'ler için** `git config user.email` değerini yalnız bu depoda GitHub `noreply` adresine ayarlamayı ve `.github` ya da pre-commit seviyesinde bir gitleaks kancası eklemeyi değerlendirin.
4. Push'tan hemen önce bu rapordaki özel taramayı yeniden çalıştırın; yeni test XML'leri `hostname` özniteliği üretiyorsa `run_stability.sh` çıktısını commit etmeden önce maskeleyin.

## Faz 4C durumu

Bu checkpoint yalnız `docs/` altındaki eski kanıtlara dokundu. Faz 4B kodu, `capture_pipeline.py`, spool API'si, SOC panelleri, motor pinleri ve bellek kapıları aynı kaldı. Faz 4C bu durumdan devam edebilir.
