# AğNöbet RC2 — Bağımsız Windows kurulum ve QA

## Hedef ve aktarım

Yalnız yetkilendirilmiş ikinci bir Windows 11 bilgisayarında veya ayrı Windows 11 VM’de uygulayın. Hedefin kendi Windows kurulumu, Docker Desktop Linux amd64 engine ve data root’u, uygulama dizini ve boş test volume’leri olmalı. Üretim ağı, gerçek sensör, mevcut geliştirme data root’u, `.env`, veri yedeği ve credential aktarımı kapsam dışındadır.

Aktarım paketinde orijinal RC2 ZIP’i ve `.zip.sha256`, bu kılavuz, kabul matrisi ve salt okunur doğrulama kanıtı bulunur. Kabul edilen Git checkpoint `899eb486c876b1bef73df699e1fc4a7079c294c5`. İç manifestin tabanı `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7`. Paketle Git arasındaki satır sonu farkı `immutable-rc2-proof.json` içinde kayıtlıdır. Çalıştırılacak kaynak iç ZIP’ten çıkarılır.

## 1. Hash, araçlar ve temiz kurulum

Bağımsız hedefte PowerShell açın ve aktarım paketinin çıkarıldığı kökten çalıştırın. Python 3.12+, uv 0.12+, Node 24+, pnpm 12.6.0, Docker Desktop ve Edge gerekir. Soğuk kurulumda izinli paket/OCI registry ve derleme yazı tipi erişimi gerekebilir. Erişim ve yetki engellerini kaydedin.

```powershell
$zip = (Resolve-Path -LiteralPath './Agnobet-1.0.0-rc.2-rc-review.zip').Path
$expected = '3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277'
$sidecar = (Get-Content -Raw -LiteralPath "$zip.sha256").Trim() -split '\s+'
if ($sidecar.Count -ne 2 -or $sidecar[0] -ne $expected -or $sidecar[1] -ne (Split-Path -Leaf $zip)) { throw 'Checksum dosyası farklı' }
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'ZIP hash farklı' }

$run = Join-Path $env:LOCALAPPDATA ('AgNobet-QA-' + [guid]::NewGuid().ToString('N'))
$src = Join-Path $run 'rc2'
New-Item -ItemType Directory -Path $run -ErrorAction Stop | Out-Null
Expand-Archive -LiteralPath $zip -DestinationPath $src -ErrorAction Stop
Set-Location -LiteralPath $src

python -m scripts.v1_local_release verify $zip | Set-Content "$run/zip-verify.json" -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Manifest doğrulanamadı' }
$proof = Get-Content -Raw -LiteralPath "$run/zip-verify.json" | ConvertFrom-Json
if ($proof.files -ne 951 -or $proof.zip_sha256 -ne $expected) { throw 'Arşiv sonucu farklı' }

python -c 'import hashlib,json,sys; from pathlib import Path; m=json.loads(Path("V1_LOCAL_MANIFEST.json").read_bytes()); bad=[p for p,x in m["files"].items() if not Path(p).is_file() or Path(p).stat().st_size!=x["bytes"] or hashlib.sha256(Path(p).read_bytes()).hexdigest()!=x["sha256"]]; print("Extracted payload",len(m["files"]),"mismatches",len(bad)); sys.exit(bool(bad))'
if ($LASTEXITCODE -ne 0) { throw 'Çıkarılan dosyalar farklı' }
python --version
uv --version
node --version
pnpm --version
docker desktop version
docker context show
docker context inspect --format '{{.Endpoints.docker.Host}}'
docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
docker compose version --short
```

Etkin Docker endpoint’inin yerel ve platformun Linux amd64 olduğunu doğrulayın. `DOCKER_HOST` veya `DOCKER_CONTEXT` override’ı varsa etkin endpoint’i ayrıca inceleyin. Hedefte mevcut bir AğNöbet kurulumu bulunuyorsa izolasyon doğrulanana kadar durun. Hedef OS, donanım takma adı, araçlar, ayrı Docker data root, yetkilendirme, başlangıç/bitiş ve süreyi `target-environment.json` dosyasına kaydedin.

```powershell
uv sync --locked --all-packages --python 3.12
if ($LASTEXITCODE -ne 0) { throw 'Python bağımlılık kurulumu başarısız' }
pnpm install --frozen-lockfile
if ($LASTEXITCODE -ne 0) { throw 'Web bağımlılık kurulumu başarısız' }
uv run --locked python -m scripts.v1_local_acceptance --prepare-images --preflight
if ($LASTEXITCODE -ne 0) { throw 'Sabit imaj veya yapılandırma doğrulanamadı' }
uv run --locked python -m scripts.v1_local_release preflight | Set-Content "$run/preflight.json" -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Tanılama başarısız' }
```

`preflight.json` içindeki tools, Docker, images, models ve templates alanlarını inceleyin. Dört imajın `state=ok` olması beklenir. Araç, imaj, model veya şablon farkında durun. Temiz hedefte varsayılan geliştirme container’ları bulunmadığından `runtime` hazır görünmeyebilir. İzole uygulamanın readiness bilgisi bir sonraki adımdadır.

| Bileşen | Sabit OCI referansı |
| --- | --- |
| PostgreSQL 17.6 | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Redis 8.4.8 | `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` |
| Suricata 8.0.8 | `jasonish/suricata@sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` |
| Zeek 9.0.1 | `zeek/zeek@sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |

## 2. Otomatik kurulum, altın PCAP ve restart

```powershell
uv run --locked python -m scripts.v1_local_rehearsal --browser --result "$run/install-rehearsal.json"
if ($LASTEXITCODE -ne 0) { throw 'Bağımsız kurulum provası başarısız' }
```

Paketli prova benzersiz Compose adı, yeni PostgreSQL/Redis ve credential volume’leri, loopback portları ve rastgele sentetik hesaplar oluşturur. Kapsamı kendi geçici laboratuvar kaynaklarıyla sınırlıdır ve tamamlandığında bunları temizler. Çıktı yeni bir dosya ve kaynak dizini dışında olmalı.

Sonuçta `status=passed`, 7 Edge smoke, API/BFF readiness, bağımlılıkların 503 → 200 toparlanması, analist oturum sürekliliği, Redis restart/AOF/RDB ve PostgreSQL restore sonuçlarını kontrol edin. `postgres_recovery` alanında 0011 rollback hedefi, 0012, 40 tablo, FK ve GIN kanıtını kaydedin. `redis_restart_comparison` ve `redis_recovery` ile stream özeti, cursor/lag/pending ve restore eşliğini doğrulayın. R9C named API/worker/health ve default erişim reddi kanıtını kaydedin. Bağlantı dizelerini ve ACL içeriğini kanıta taşımayın.

`pcap.observed` ve `pcap.dashboard_and_orbital` ile 19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka ve 1.330 Orbital gözlemini çapraz doğrulayın. `pcap.duplicate.persisted`, `pcap.detector_replay.inserted`, `pcap.correlation_replay.new_memberships`, iki grupta pending/lag ve iki dead-letter sayısı sıfır olmalıdır. SQL, HTTP ve UI kanıtında aynı izole run ve vaka/kanıt ID’lerini ilişkilendirin.

Dolu PEL, incremental AOF ve ayrı rollback kanıtı için yalnız hedef laboratuvarında aşağıdaki paketli kurtarmayı çalıştırın. 8.2.11 ayrı sentetik kaynak içindir.

```powershell
docker pull --platform linux/amd64 'redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95'
if ($LASTEXITCODE -ne 0) { throw 'Eski prova imajı hazırlanamadı' }
uv run --locked python -m scripts.v1_redis_recovery --upgrade-rehearsal --result "$run/redis-upgrade.json"
if ($LASTEXITCODE -ne 0) { throw 'İzole Redis kurtarma provası başarısız' }
```

## 3. Manuel SOC turu ve kalıcılık

Tüm ürün yüzeylerini ve restart sonrasını görmek için aynı bağımsız hedefte **yeni sentetik lab** açın. Bu blok paketli provanın yaşam döngüsüne iki operatör duraklaması ekler. Geçici hesap dosyasını yalnız hedefte özel bir pencerede açın. Paylaşılacak kanıta parolaları, cookie’leri veya kullanıcı tanımlayıcılarını dahil etmeyin.

```powershell
$manual = @'
import json
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import scripts.v1_local_rehearsal as qa

result = Path(sys.argv[1]).resolve()
if result.exists() or result.is_relative_to(qa.ROOT):
    raise SystemExit("Use a fresh evidence path outside the source tree.")
original = qa.services
visits = []
evidence = {"scope": "isolated_loopback_manual", "status": "failed"}

@contextmanager
def inspect_ui(env, api, web):
    with original(env, api, web) as processes:
        yield processes
        visit = len(visits) + 1
        if visit == 1:
            intel_env = env | {"AGNOBET_INTEL_LAB_FIXTURE": "true"}
            qa.a.cli(intel_env, "intel", "refresh", "--provider", "lab-fixture")
            qa.a.cli(intel_env, "intel", "match")
        print("QA", visit, f"http://127.0.0.1:{web}", flush=True)
        print("Sentetik oturum dosyası:", env["PW_ACCOUNTS_FILE"], flush=True)
        if input("Kontrollerden sonra DEVAM yazın: ").strip() != "DEVAM":
            raise qa.a.AcceptanceError("Operator stopped manual QA.")
        visits.append(visit)

try:
    with (
        tempfile.TemporaryDirectory(prefix="v1g-manual-", dir=qa.ROOT / "data") as temporary,
        ExitStack() as stack,
        patch.object(qa, "services", inspect_ui),
    ):
        work = Path(temporary)
        qa.a.private_directory(work)
        lab = qa.Lab(work, stack, evidence, False)
        qa.rehearse(lab, False)
    if visits != [1, 2]:
        raise qa.a.AcceptanceError("Both operator checkpoints are required.")
    evidence["status"] = "passed"
except (Exception, KeyboardInterrupt) as exc:
    evidence["error_type"] = type(exc).__name__
with result.open("x", encoding="utf-8") as output:
    json.dump(evidence, output, ensure_ascii=False, indent=2)
raise SystemExit(evidence["status"] != "passed")
'@
$manual | Set-Content -LiteralPath "$run/manual-qa.py" -Encoding utf8
$oldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = (Get-Location).Path
    uv run --locked python "$run/manual-qa.py" "$run/manual-rehearsal.json"
    if ($LASTEXITCODE -ne 0) { throw 'Manuel lab yaşam döngüsü tamamlanmadı' }
} finally {
    $env:PYTHONPATH = $oldPythonPath
}
```

İlk duraklamada ayrı profillerde sentetik analist ve admin ile giriş yapın. Kanıt kimliklerini matrise ekleyin. İkinci duraklamaya kadar bir oturumu ve aynı sekmeyi açık bırakın.

| Yüzey | Kontrol |
| --- | --- |
| Giriş/çıkış ve yetkiler | Başka oturumda çıkış ve anonim ret. Analist admin isteği 403. Admin yönetim sayfası erişimi. |
| Overview → Telemetry | 1.330 gözlem, Suricata/Zeek sayaçları, kaynak etiketleri ve gözlem ayrıntısı. |
| Detections → Incidents → Incident Detail | 16 tespit, 3 vaka ve aynı gözlemden delil zinciri. Açık vaka durumunu ve bir sentetik notu kaydedin. Vaka ve açık vaka sayısını koruyun. |
| Orbital → Incident Management | Aynı vaka ID’si, kanıt, 3B/statik alternatif ve vaka yönetimine geri dönüş. |
| Intelligence, Sensors, Sensor Detail | Yerel Intel fixture kaynağı, filtre ve sentetik indikator ayrıntısı. Sentetik sensör listesi, durum ve ayrıntı. |
| ML Research | İki deneysel model ve sentetik inference ayrıntısı. |
| Audit, User Management | Admin olarak bir sentetik kullanıcı oluşturun. Audit satırını ve kullanıcı durumunu kaydedin. |

İlk tur bitince `DEVAM` girin. Prova API/web ve PostgreSQL/Redis’i kontrollü yeniden başlatır ve veri imzalarını karşılaştırır. İkinci duraklamada açık kalan oturumu yenileyin. Aynı vaka durumu/notu, audit olayı ve sentetik kullanıcıyı bulun. Durumları matrise elle işleyin. JSON’daki `status` yaşam döngüsünü, matristeki ayrı sonuçlar manuel kontrolleri gösterir.

Gerçek ekran okuyucu varsa giriş, ana menü, Telemetry, vaka, dialog ve Orbital statik alternatifinde odağın sırasını, duyurulan ad/rol/durumu ve dialog odağının geri dönmesini kaydedin. Fiziksel mobil cihaz varsa yalnız yetkilendirilmiş izole erişimle Orbital 3B, dokunma, statik fallback, uzun oturum ve bellek/performansı kaydedin. Yüzeyleri internete açmayın. Erişim veya donanım yoksa ilgili satır `NOT TESTED` kalır. Kontrollü proses restart’ı gerçek güç kesintisi kanıtı kapsamına girmez.

## 4. Hata senaryoları

Yalnız bağımsız hedefte ve geçici kopyalar üzerinde uygulayın. Asıl arşiv ve çalışma kopyasını koruyun. Beklenen ret ve kontrollü toparlanmayı ayrı kaydedin.

| Senaryo | Güvenli uygulama ve beklenen sonuç |
| --- | --- |
| Docker kapalı | Boş bağımsız engine’de uygulamalar açılmadan önce Desktop’u kapatın. Preflight `docker_unready` bildirmeli. Engine’i açıp yeniden kontrol edin. |
| Port dolu | Boş olduğu doğrulanan hedef 3000 veya 8000 portuna test loopback dinleyicisi bağlayın. Preflight `port_occupied` bildirmeli. Mevcut süreçlere müdahale etmeyin. |
| PostgreSQL hazır değil | Paketli provada ayrı pause senaryosu BFF 503 ve sonra 200 vermeli. |
| Redis hazır değil | Paketli provada ayrı pause senaryosu BFF 503 ve sonra 200 vermeli. |
| Yanlış Redis imajı | Salt okunur `docker image inspect` ile farklı adayın digest/platformunu pin’le kıyaslayın. Aday gate’te durmalı. Tanılama kodları ayrıca `scripts/test_v1_local_release.py` içindeki runtime ve digest fixture’larıyla sınanabilir. |
| Eksik model | Ayrı geçici çıkarılmış kopyada bir model üyesini yeniden adlandırın. Preflight `model_artifact_missing_or_invalid` bildirmeli. |
| Yanlış ZIP hash’i | Yanlış aday veya ayrı değiştirilmiş ZIP kopyasına Bölüm 1 hash kapısını uygulayın. Çıkarma başlamadan ret vermeli. |
| Eksik bağımlılık | Henüz kurulum yapılmamış bağımsız hedefte veya test kabuğunun PATH’i ile preflight `missing` veya `unavailable` bildirmeli. |
| Şema uyumsuzluğu | Paketli provanın geçici 0011 bakım hedefinde 0012 önkoşulu. Kontrollü indeks çakışmasında migration durmalı, 0011 ve satır imzaları korunmalı. Başarılı hedefte 0012 ve API tekrar doğrulanmalı. |

Hedefi, süreyi, ZIP SHA-256 değerini ve her satırın redakte kanıtını matrise ekleyin. Ölçülmeyenleri `NOT TESTED` olarak bırakın. Resmî sürüm ve canlı bakım kararları ayrı onay kapılarıdır. [Kabul matrisi](../reports/V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md)
