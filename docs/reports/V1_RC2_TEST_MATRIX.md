# AğNöbet v1.0.0-rc.2 — Test matrisi ve checkpoint

## İzole kabul

| Denetim | Sonuç | Kanıt |
| --- | --- | --- |
| Redis OCI ve binary | PASS | Resmî amd64 OCI manifesti ve `redis-server v=8.4.8` doğrulandı. |
| 8.2.11 AOF → 8.4.8 | PASS | Donmuş arşivden 5 payload hash’i, TTL, iki cursor, `entries-read`, lag, PEL sahipleri ve teslim sayıları eşleşti. |
| 8.4.8 yeni AOF ve restart | PASS | Altı kayıt, grup durumları, PostgreSQL özeti, ACL ve API readiness eşleşti. |
| 8.2.11 ayrı rollback | PASS | Değişmez 8.2.11 RDB snapshot’ı ayrı volume’de 5 kayıt ve aynı grup durumunu verdi. 8.4.8’deki yeni `6-0` kaydı uzlaştırmayı zorunlu kıldı. |
| R9C Compose ve yetkiler | PASS | Paket Compose dosyası tek servis olarak çalıştı. Sağlık rolü PING, API stream okuma, worker yetkili stream yazma yaptı. Default erişimi ve kapsam dışı işlemler reddedildi. |
| PCAP altın referans | PASS | 19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka. |
| PCAP sonrası crash ve replay | PASS | 1.331 tekrar teslim, 0 yeni gözlem/tespit/vaka üyeliği. İki grubun lag/pending’i ve iki dead-letter sayısı 0. |
| Replay engelleri | PASS | Eksik/değişmiş payload, PostgreSQL’de karşılığı bulunmayan ACK ve beklenmeyen consumer/PEL farkı ayrı nedenlerle durduruldu. |
| PostgreSQL 17.6 `0011` → `0012` | PASS | AES-256-GCM mühürlü `0011` logical backup, ayrı restore hedefi, FK, 40 tablo imzası, GIN ve yeniden başlatma. |
| PostgreSQL gözlem → tespit sorgusu | PASS | Küçük fixture doğal `Seq Scan` seçti. `enable_seqscan=off` ile GIN `Bitmap Index Scan` uygunluğu doğrulandı. |
| Incident ve Orbital API | PASS | `0012` bakım kopyasında üç vaka ve 1.330 Orbital gözlemi, vaka ayrıntıları ve kanıt bağlantıları doğrulandı. |
| Analist zinciri, sensör ve ML | PASS | Temiz dizinde 390 ve 1.440 px Edge ile 7 smoke. Analist zinciri, sensör ve deneysel ML akışları, Orbital context-loss geri dönüşü. |
| Başlangıç ve kesinti readiness | PASS | API/BFF hazır, PostgreSQL ve Redis duraklatmalarında 503 → 200, ikinci başlangıçta mevcut analist oturumu sürüyor. |
| Hedefli Python | PASS | 191 geçti. İlk paket sonrasında paketleme izin listesi güncellendi ve 11 release testi tekrar geçti. |
| Tam Python | PASS | 756 test, 753 geçti, 0 hata, 3 skip. Bir Windows symlink ve iki opt-in dış istihbarat testi skip. |
| Vitest | PASS | İlk koşu 567 geçti, 1 başarısız. Vaka timeline isteğinin başlaması beklendi. Son ZIP’ten 33 dosyada 568 geçti. |
| Tam Playwright | PASS | Edge, 13 spec, 187 geçti, 0 hata, 0 skip. Vaka/analist grubu 13, diğer senaryolar 174. |
| Statik denetimler ve derleme | PASS | TypeScript, ESLint, Next.js production derlemesi, mypy (167 dosya), Ruff ve Ruff format (313 dosya). |
| Arşiv | PASS | 951 payload dosyası, dosya başına SHA-256, deterministik ZIP, kilitli kurulum ve sır taraması. |
| Bağımsız Windows, fiziksel mobil GPU, manuel ekran okuyucu, gerçek güç kaybı | KANITLANMADI | [D–G yayın kapıları](V1_RC2_OPEN_ISSUES.md) |

## Git checkpoint

Başlangıçtaki 111 yol önceki sekiz grubun tam birleşimidir. Faz 4B’nin beş ve Faz 4C’nin beş ortak yolu ilk sahiplerinde kaldı. Faz 4D dokuz mevcut yolu güncelledi. Vaka testindeki zamanlama düzeltmesi ile üç Faz 4D raporu dört yeni checkpoint yolu oluşturdu. Toplam **115 benzersiz yol**. Tam yol listesi, her yolun SHA-256 değeri, ortak yollar ve doğrulanmış HEAD `%LOCALAPPDATA%/AgNobet/v1-phase4d-20261129/checkpoint-plan.json` dosyasında.

| Grup | Kapsam | Yol |
| --- | --- | ---: |
| 1 | Faz 1C performans, UTC ve başlatıcı | 26 |
| 2 | Faz 2A sensör operasyonları | 19 |
| 3 | Faz 2B araştırma ML | 16 |
| 4 | Faz 3A Orbital ve kanıt geçişleri | 15 |
| 5 | Faz 3B ürün UX ve inceleme kanıtı | 11 |
| 6 | Faz 4A yerel kurulum ve kurtarma | 7 |
| 7 | Faz 4B RC1 temeli ve sürüm metadata’sı | 13 |
| 8 | Faz 4C Redis kurtarma düzeltmesi | 4 |
| 9 | Faz 4D zamanlama testi ve RC2 raporları | 4 |

Kullanıcının ayrı checkpoint onayından sonra aşağıdaki komutları repo kökünde çalıştırın. Gruplar sırayla index’e eklenir ve doğrulanmış bütünleşik ağaç tek commit’e alınır. Ara faz kombinasyonları için kabul kanıtı yoktur. Index’e yazmadan önce tam yol kümesi, içerik ve sır taraması yeniden doğrulanır.

```powershell
$evidence = Join-Path $env:LOCALAPPDATA 'AgNobet/v1-phase4d-20261129'
$plan = Get-Content -Raw -LiteralPath (Join-Path $evidence 'checkpoint-plan.json') | ConvertFrom-Json -AsHashtable
$approved = @($plan.groups | ForEach-Object { $_.paths } | Sort-Object -Unique)
$actual = @(git -c core.quotepath=false diff --name-only HEAD) + @(git -c core.quotepath=false ls-files --others --exclude-standard)
if ((git rev-parse HEAD) -ne $plan.head -or @(git diff --cached --name-only).Count) { throw 'HEAD veya index değişti' }
if ($approved.Count -ne 115 -or (Compare-Object $approved @($actual | Sort-Object -Unique))) { throw 'Yol izin listesi farklı' }
foreach ($path in $approved) {
    $sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    if ($sha -ne $plan.file_sha256[$path]) { throw "Dosya değişti $path" }
}
$env:PYTHONPATH = (Get-Location).Path
$zip = Join-Path $evidence 'Agnobet-1.0.0-rc.2-rc-review.zip'
.venv/Scripts/python.exe (Join-Path $evidence 'verify-candidate.py') $evidence $zip
if ($LASTEXITCODE -ne 0) { throw 'Kaynak veya sır taraması başarısız' }
foreach ($group in $plan.groups) {
    $paths = @($group.paths)
    git --literal-pathspecs add -- $paths
    if ($LASTEXITCODE -ne 0) { throw $group.message }
}
$staged = @(git -c core.quotepath=false diff --cached --name-only | Sort-Object -Unique)
if (Compare-Object $approved $staged) { throw 'Staged yol izin listesi farklı' }
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Staged diff kontrolü başarısız' }
git diff --cached --stat
git commit -m 'build(v1): checkpoint RC2 source and rehearsal evidence'
```

[Faz 4D raporu](V1_PHASE_4D_REPORT.md) · [Açık yayın kapıları](V1_RC2_OPEN_ISSUES.md)
