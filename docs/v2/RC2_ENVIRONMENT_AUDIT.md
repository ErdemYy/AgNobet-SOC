# RC2 Python Ortamı Denetimi

23 Aralık 2026 · **Bağımsız ortam kuruldu ve doğrulandı. İndirme yapılmadı.**

## Neden AFET360'a bağlıydı

`uv`, uygun Python'u Windows kayıt defterinden buluyor. Bilgisayardaki tek 3.12 kaydı (`Astral\CPython3.12.16`) `AFET360\.tools\python` klasörünü gösteriyor. AğNöbet'in `.venv` ortamı bu yüzden o Python'la oluştu. Depoda AFET360'a bilerek verilmiş bir bağlantı yok. Teslim edilen Windows paketi kendi Python'unu taşır, etkilenmez.

## Yeni ortam

| | Eski `.venv` | Yeni `.venv-agnobet` |
|---|---|---|
| Python | 3.12.16, AFET360 klasöründe | 3.12.16, `.tools\python` içinde |
| Paketler | `uv.lock` | Aynı liste, aynı sürümler |
| AFET360 bağlantısı | Var | Yok |

- Python, AFET360'taki kurulumdan **yalnız okunarak kopyalandı**; 2.820 dosyanın özeti eşleşti.
- Paketler yereldeki uv önbelleğinden, internet kapalı kipte kuruldu.
- Bütün Python testleri ve RC2 paketinin derlenmesi yeni ortamla yapıldı.
- Yer: 72 MB Python, 352 MB ortam. İkisi de Git dışında.

## Değişmeyenler

AFET360'taki Python dosyaları (özetler işlem sonrası aynı), eski `.venv`, genel Python 3.14, PATH ve kayıt defteri.

## Kullanım

```powershell
powershell -File scripts\setup_python.ps1 -Source <CPython 3.12.16 klasörü>
```

Python zaten `.tools` içindeyse `-Source` gerekmez. Başka bilgisayarda `-Download`, uv'nin resmî kaynağından (python-build-standalone) indirir. **Bu yol denenmedi**; indirme gerekmediğinden boyutu da ölçülmedi.

`uv run` hâlâ eski `.venv` ortamını seçer. Yenisi için:

```powershell
$env:UV_PROJECT_ENVIRONMENT = ".venv-agnobet"
```

Eski ortam bilerek yerinde bırakıldı. Kaldırılması kullanıcı kararıdır.
