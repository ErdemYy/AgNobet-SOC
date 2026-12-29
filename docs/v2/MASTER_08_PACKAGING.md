# MASTER-08 · Windows paketi: durum ve yeniden paketleme adımları

25 Aralık 2026 · Dal `master-08/akis` · [Rapor](MASTER_08_REPORT.md)

## Durum

| Satır | Durum | Kapsam |
|---|---|---|
| **PACKAGE_BUILD** | **PASS** | `Agnobet-2.0.0-rc.7-Windows.zip`: 107.757.752 bayt, SHA-256 `75e7693de3243be2e8904ea52dc6065c60eb1c0763fc761d104cdcfdc18eec64`, kaynak `d8c3ff2` |
| **PACKAGE_SMOKE** | **12 / 12 PASS** | Açılmış paketin geçici profille denenmesi. Laboratuvar koşuları 10 GiB boş alan ister |

Paket yereldir ve yayımlanmadı. Kurulu sürüm ve masaüstü kısayolu rc.6 olarak kaldı.

**Düzeltme:** `MASTER_07_BACKEND_REPORT.md`, gömülü Python arşivinin bu bilgisayarda olmadığını yazıyordu. Yanlıştı: arşiv yerel paketleme önbelleğindeydi. rc.5 onunla derlendi; rc.6 içindeki Python dosyaları da onunla aynı. O rapora düzeltme notu eklendi.

## Girdiler

| Girdi | Durum | Dayanak |
|---|---|---|
| `python-3.12.10-embed-amd64.zip`, 11.133.606 bayt | Var, doğrulandı | SHA-256 `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3`, `build.py` içindeki `PYTHON_SHA` ile aynı. MD5 `fe8ef205f2e9c3ba44d0cf9954e1abd3` ve boyut, python.org sürüm sayfasıyla aynı |
| Node, lisansı ve `evaluation.json` | Var | RC4 kitinden alınır. `node.exe` ve `evaluation.json` özetleri rc.6 manifestiyle aynı |
| LightGBM 4.7.0, NumPy 2.5.4, SciPy 1.18.1, Narwhals 2.28.0 | Var | `.venv/Lib/site-packages` içinden kopyalanır |
| İki model, algılama senaryoları PCAP'ı, motor ayarları, yazı tipi lisansları, çalışma zamanı modülleri | Var | `build.py` denetimleri paket üretmeden tek tek çalıştırıldı, hepsi geçti |
| Web derlemesi | Her paket için yeni | Son commit'ten derlenir. İçinden hiç sunucu çalıştırılmamış olmalı; nedeni 2. adımda |

**Arşivin kaynağı:** python.org sürüm sayfasındaki MD5 ve boyut, yerel dosyayla karşılaştırıldı ve aynı çıktı. SHA-256 değeri sayfayla karşılaştırılmadı; `build.py` onu `PYTHON_SHA` ile denetler. Ek yerel kanıt: arşivdeki 35 dosyanın 34'ü rc.6 paketindekilerle aynı (kalan `python312._pth` dosyasını derleme kendisi yazar). Bunlardan 31 program dosyasının Windows imzası rc.6'nın kurulu kopyasında denetlendi ve geçerli: 29'u Python Software Foundation, 2'si Microsoft. `python312.zip` gibi imzasız dosyalar yalnız özetle doğrulanıyor.

**Python ortamı:** Derlemeyi `.venv-agnobet` çalıştırır. `.venv` içinden yalnız paket dosyaları kopyalanır; o ortamın başka bir projeye bağlı Python'u çalıştırılmaz.

**Gerekmeyenler:** `build.py` Docker, C# derleyicisi, PyInstaller veya imza sertifikası istemez. Kendi boş alan denetimi de yoktur.

## Boş alan

1 GiB = 1.073.741.824 bayt. Paketten sonraki boş alan: 11,9 GB (11,1 GiB).

| Parça | Yaklaşık | Dayanak |
|---|---:|---|
| Yeni web derlemesi | 122 MB | Önceki derleme klasörü |
| `stage` (hazırlık) ve açılmış kit | 2 × 319 MB | İlk rc.7 derlemesi |
| ZIP | 108 MB | İlk rc.7 derlemesi |
| **Toplam** | **0,87 GB** | Deneme profilleri ve kanıtlar hariç |

- **Derleme** için ayrı bir boş alan şartı yoktur.
- **Laboratuvar koşusu** en az 10 GiB ister (`lab_run_archive.py`, `MIN_FREE_BYTES`). Bu şart düşürülmez; yer yetmezse o denemeler **BLOCKED** yazılır.

## Adımlar

PowerShell, depo kökünden. Yanında ağır iş çalışmasın: rc.6 denetiminde boş bellek 2 GB'ın altına inince uygulama kendini kapatmıştı.

**1. Sürüm.** Bu paket `2.0.0-rc.7` (`e5f31b7`). Paket birine verildikten sonra kod değişirse `apps/web/package.json` içinde yeni bir aday numarası verip commit'le; aynı adla ikinci bir ZIP dolaşmasın. `build.py`, web derlemesi, arşiv adı ve kaynak sürümü uyuşmazsa durur.

**2. Temiz kaynak ve web derlemesi.** Klasör adının sonu 12 onaltılık hane olmalı ve daha önce kullanılmamış olmalı. Bu derlemeden sunucu çalıştırma: test için `static` ve `public` içine kopyalanırsa `build.py` `FileExistsError` ile durur. Tarayıcı testleri için ayrı bir derleme yap.

```powershell
git status --short          # izlenen dosyalarda değişiklik olmamalı
git rev-parse HEAD          # kaynak commit'i olarak kaydet
$id = '<12 ONALTILIK HANE>'
$env:AGNOBET_WEB_DIST_DIR = ".next-phase5c-$id"
$env:NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE = '1'
$env:AGNOBET_API_INTERNAL_URL = 'http://127.0.0.1:47632'
$env:NEXT_TELEMETRY_DISABLED = '1'
Push-Location apps\web; npx next build; Pop-Location
```

**3. Paket.** `<PYTHON_ARŞİVİ>` yerel önbellekteki dosyadır. Çıktı deponun dışında, yeni bir klasör olmalı; var olan klasörün üzerine yazılmaz.

```powershell
$v   = (Get-Content apps\web\package.json -Raw | ConvertFrom-Json).version
$rc4 = '..\AgNobet-kits\RC4\extracted\app'
$out = (New-Item -ItemType Directory "..\AgNobet-kits\MASTER-08\$v").FullName
.\.venv-agnobet\Scripts\python.exe deploy\professional-live\build.py `
  "apps\web\.next-phase5c-$id" '<PYTHON_ARŞİVİ>' `
  "$rc4\node\node.exe" "$rc4\node\LICENSE.txt" "$rc4\evaluation.json" `
  "$out\stage" "$out\delivery" "$out\extracted" --archive-name "Agnobet-$v-Windows.zip"
```

Betik paket politikasını denetler, manifesti yazar, ZIP'i `extracted` içine açar ve her dosyanın özetini karşılaştırır. Ekrana yazdığı bayt, dosya sayısı ve SHA-256 değerini kaynak commit'iyle birlikte kaydet.

**4. Deneme.** Her satır yeni bir profil klasörü ister. Kurulu sürüm ve kullanıcı profili kullanılmaz.

```powershell
$py = '.\.venv-agnobet\Scripts\python.exe'; $kit = "$out\extracted"
& $py scripts\lab_session\session.py smoke     $kit "$out\p-smoke" "$out\smoke.json"      # 10 GiB ister
& $py scripts\lab_session\session.py synthetic $kit "$out\p-syn"   "$out\synthetic.json"  # 10 GiB ister
foreach ($m in 'entry','source','codes','touch','shadow','tablet','stops','link') {
  & $py scripts\lab_session\states.py $kit "$out\p-$m" "$out\s-$m" $m }
& $py scripts\lab_session\restart.py $kit "$out\p-restart" '<ESKİ_ALARM_DOSYASI>' "$out\restart.json"
& $py scripts\lab_session\backend_check.py $kit "$out\gecici" "$out\backend.json"         # geçici kit kopyası
```

`session.py stop` kullanılmaz; ayrı kullanıcı onayı ister.

Betikler yeni menüye ve `Host` cevabına (421) uyarlandı. Son paketteki sonuç: **12 / 12 PASS**.

**5. Geri dönüş.** Eski kitlere, kısayola ve profile dokunulmadığı için yapılacak bir şey yok. Yeni paket ancak kullanıcı kabul ederse kısayola bağlanır.

## Doğrulanamayanlar

- Paket dijital olarak imzalı değil; Windows açarken uyarabilir.
- Başka bir bilgisayarda denenmedi.
- Fiziksel ağda yakalama yapılmadı.
