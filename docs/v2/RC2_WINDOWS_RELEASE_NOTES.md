# AğNöbet 2.0.0-rc.2 · Windows Sürüm Notları

**Sürüm adayı; üretim kullanımına hazır değil.**

## Çalıştırma

Paket açılmış durumda. Yönetici PowerShell'de:

```powershell
& "$env:USERPROFILE\Documents\AgNobet-kits\RC2\extracted\Agnobet-Professional-SOC.cmd" --profile "$env:USERPROFILE\Documents\AgNobet-kits\RC2\user-profile"
```

- Adres: `http://127.0.0.1:47631/login`. `user-profile` ilk açılışta oluşur, parolalar bir kez yazılır. Ayrıntı: [başlangıç rehberi](KULLANICI_BASLANGIC_REHBERI.md).
- `--profile` verilmezse mevcut ProfessionalLive profili kullanılır.
- İzleme kendiliğinden başlamaz; fiziksel izleme kapalı gelir.

Bütünlük: `Get-FileHash` sonucu `6f7188c6c3faadfa7360d4b74365b8a6c59946bd2af7dd48fbf78a6d53910d7f` olmalı.

## Yenilikler

- Komuta Merkezi ve canlı sayfa aynı dedektör ölçümünü ve okuma saatini gösterir.
- Çok küçük doluluk "<%0,1"; ölçülmeyen "Ölçülmüyor", okunamayan "Bilinmiyor".
- Telefon ve tablette, oturum sürerken altta sabit bir çubuk: durum, hız, paket, sensör, alarm ve Durdur.
- Durdurma hemen "Durduruluyor…" yazar. "Durduruldu" yalnız sunucu doğrulayınca çıkar.

## Uyumluluk

Profil biçimi, API, dedektörler ve eşikler rc.1 ile aynı. rc.1 profili açılır; önce kopyasını alın.

## Bilinen sınırlamalar

- Normal loopback kabulü [geçti](RC2_ACCEPTANCE_REPORT.md). Fiziksel yakalama yapılmadı.
- Telefonda, testi başlatmak için açılan Senaryolar bölümü açık kalır ve sayfayı uzatır.
- Tespit başarısı ve çekirdek paket kaybı ölçülmedi.
- Suricata, Zeek ve makine öğrenmesi alarmları kapalı.
