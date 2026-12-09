# AğNöbet v1.0 — Son checkpoint onay planı

29 Kasım 2026 · **Teknik hazırlık PASS · Git checkpoint için kullanıcı onayı bekleniyor**

## Donmuş kapsam

- Taban `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7`. Git index’i boş.
- **115 benzersiz yol**. 90 izlenen değişiklik, 25 izlenmeyen dosya. Her yolun çalışma ağacı SHA-256 değeri Faz 4D ile eşleşti. En büyük checkpoint dosyası 626.134 bayt. Tüm yollar metin. Model ve PCAP dosyaları checkpoint dışında.
- RC2 ZIP’i `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Paket içindeki 951 kaynak dosyası çalışma ağacıyla ve çıkarılan test kopyasıyla SHA-256 üzerinden karşılaştırıldı. Onaylı sekiz model artefaktının hash’i ayrıca eşleşti.
- Dosya yolları, SHA-256, boyut, Git durumu, grup, ortak yollar ve Faz 4E raporlarının hash’leri `%LOCALAPPDATA%/AgNobet/v1-phase4e-20261129/checkpoint-final.json` içinde. Üç Faz 4E raporu 115 yolun dışındaki onay belgeleridir. [Faz 4D grupları](V1_RC2_TEST_MATRIX.md#git-checkpoint)
- `git diff --check`, yeni onaylı metin dosyalarının satır sonu boşluk denetimi ve sır taraması geçti. Bilinen yerel değerler, SHA-256 doğrulayıcıları, ACL/parola hash’leri, özel anahtarlar ve seçili token biçimleri tarandı. Bilinmeyen keyfî parolalar ve Git geçmişi ölçüm kapsamı dışındadır. [Önceki güvenlik sözleşmesi](V1_SAFE_CHECKPOINT_PLAN.md)

## Sıra ve commit mesajı

| Sıra | İnceleme grubu | Yol |
| --- | --- | ---: |
| 1 | Faz 1C performans, UTC ve başlatıcı | 26 |
| 2 | Faz 2A sensör operasyonları | 19 |
| 3 | Faz 2B araştırma ML | 16 |
| 4 | Faz 3A Orbital ve kanıt geçişleri | 15 |
| 5 | Faz 3B ürün UX | 11 |
| 6 | Faz 4A kurulum ve kurtarma | 7 |
| 7 | Faz 4B RC1 temeli ve sürüm metadata’sı | 13 |
| 8 | Faz 4C Redis AOF/R9C | 4 |
| 9 | Faz 4D vaka testi ve RC2 raporları | 4 |

Ortak yollar ilk gruplarına yerleştirildi ve son kabul edilmiş içerikleriyle hash’lendi. Tek bütünleşik checkpoint önerilir. Tam regresyon bütünleşik RC2 içeriğini kapsar. Önerilen mesaj `build(v1): checkpoint validated RC2 source and rehearsal evidence`. Önceki mantıksal grup mesajları manifestte kayıtlı.

## Onaydan sonra uygulanacak kontroller

Repo kökünde HEAD ve boş index’i doğrulayın. Faz 4E envanterini yeniden üretmeden önce donmuş manifesti koruyun. Repo kökünden aşağıdaki hazırlık bloğunu çalıştırın. Hash veya dosya kapsamı saparsa durun ve yeni kapsamı inceleyin.

```powershell
$proof = Join-Path $env:LOCALAPPDATA 'AgNobet/v1-phase4e-20261129'
$prev = Join-Path $env:LOCALAPPDATA 'AgNobet/v1-phase4d-20261129'
$plan = Get-Content -Raw -LiteralPath (Join-Path $proof 'checkpoint-final.json') | ConvertFrom-Json
if ((git rev-parse HEAD) -ne $plan.head -or @(git diff --cached --name-only).Count) { throw 'HEAD veya index farklı' }
$approved = @($plan.files.path | Sort-Object -Unique)
$expected = @($approved + $plan.phase4e_reports_outside_115 | Sort-Object -Unique)
$actual = @(git -c core.quotepath=false diff --name-only HEAD) + @(git -c core.quotepath=false ls-files --others --exclude-standard)
if ($approved.Count -ne 115 -or (Compare-Object $expected @($actual | Sort-Object -Unique))) { throw 'Kapsam farklı' }
$expectedBlob = @{}
foreach ($entry in $plan.files) {
    $path = $entry.path
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant() -ne $entry.sha256) { throw "Dosya farklı $path" }
    $expectedBlob[$path] = git hash-object ("--path=" + $path) -- $path
    if ($LASTEXITCODE -ne 0) { throw "Git blob okunamadı $path" }
}
$env:PYTHONPATH = (Get-Location).Path
.venv/Scripts/python.exe (Join-Path $proof 'checkpoint.py') $prev $proof final
if ($LASTEXITCODE -ne 0) { throw 'Kaynak, arşiv veya sır taraması başarısız' }
```

Yalnız ayrı checkpoint onayıyla, aynı PowerShell oturumunda dokuz grubu sırayla index’e ekleyin. Git’in satır sonu filtrelerinden geçirilmiş blob’unu hazırlıkta hesaplanan blob ile karşılaştırın ve staged diff’i inceleyin.

```powershell
foreach ($group in $plan.groups) {
    $paths = @($group.paths)
    git --literal-pathspecs add -- $paths
    if ($LASTEXITCODE -ne 0) { throw $group.message }
}
$staged = @(git -c core.quotepath=false diff --cached --name-only | Sort-Object -Unique)
if (Compare-Object $approved $staged) { throw 'Staged kapsam farklı' }
foreach ($path in $staged) {
    if ((git rev-parse (':' + $path)) -ne $expectedBlob[$path]) { throw "Staged blob farklı $path" }
}
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Staged whitespace denetimi başarısız' }
git diff --cached --stat
git diff --cached
```

İnceleme başarılıysa onaylanan checkpoint komutu `git commit -m "build(v1): checkpoint validated RC2 source and rehearsal evidence"`. Commit kimliğini ve staged yol özetini kanıta ekleyin. Gerçek Redis ve PostgreSQL bakım kararları ayrı kalır. [Faz 4E raporu](V1_PHASE_4E_REPORT.md)
