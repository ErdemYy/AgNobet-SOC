# AğNöbet 2.0.0-rc.1 · Windows Sürüm Notları

**Sürüm adayı; üretim kullanımına hazır değil.**

## Çalıştırma

Adım adım: [başlangıç rehberi](KULLANICI_BASLANGIC_REHBERI.md). Paket açılmış durumda. Yönetici PowerShell'de:

```powershell
& "$env:USERPROFILE\Documents\AgNobet-kits\RC1\extracted\Agnobet-Professional-SOC.cmd" --profile "$env:USERPROFILE\Documents\AgNobet-kits\RC1\user-profile"
```

- Adres: `http://127.0.0.1:47631/login`. Parolalar ilk açılışta bir kez yazılır.
- `--profile` verilmezse mevcut ProfessionalLive profili kullanılır. Denemek için ayrı profil önerilir.
- Yönetici yetkisi yalnız Npcap yakalaması için gerekir.
- İzleme kendiliğinden başlamaz; fiziksel izleme kapalı gelir.

Bütünlük: `Get-FileHash` sonucu `bd980fc1c27fcb6c1935482d9e1997e34b07b69dddf31e615fda6dbdf31e0755` olmalı.

## Yenilikler

- Oturumun neden bittiği açık yazılır.
- Aynı cihaz her sayfada aynı kodla görünür, "bu bilgisayar" belirtilir.
- Dedektörün kayıt tutması ile geçerli değerlendirme yapması ayrı gösterilir.
- Beacon tablosunun doluluğu görünür.
- Telefonda sayfalar kısaldı, ayrıntılar açılır bölümlerde.
- Sürüm her yerde `2.0.0-rc.1`.

## Uyumluluk

Profil biçimi değişmedi; eski alarm kayıtları okunur. Önceki sürümün laboratuvar oturumlarında "nedeni kaydedilmemiş" yazar. API'ye yalnız `ownTable` alanı eklendi.

## Bilinen sınırlamalar

- Normal loopback kabulü [geçti](RC1_ACCEPTANCE_REPORT.md). Fiziksel yakalama yapılmadı.
- Tarayıcı E2E ve veritabanı testleri bu sürümde koşmadı.
- Tespit başarısı ölçülmedi. Çekirdek ve arayüz paket kaybı ölçülmüyor.
- Suricata, Zeek ve makine öğrenmesi alarmları kapalı.
