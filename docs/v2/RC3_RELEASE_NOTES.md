# AğNöbet 2.0.0-rc.3 · Windows Sürüm Notları

23 Aralık 2026. **Sürüm adayı; üretim kullanımına hazır değil.** Normal loopback kabulü [geçti](RC3_ACCEPTANCE_REPORT.md); görsel kabul bekliyor.

## Paket

`%USERPROFILE%\Documents\AgNobet-kits\RC3\delivery\Agnobet-2.0.0-rc.3-Windows.zip` · 3.525 dosya · kaynak `b8579af`

- ZIP SHA-256: `cacd03fe4ba0a2a88dfb67599d81319c3640c082141793c09a23892e8693cf6c`
- Manifest SHA-256: `79fe7ea97e63c5af944791d9eb0f85d1e7a61a880ee12e653158ab2c7ed308b6`

## İlk açılış

Paket açılmış durumda. Yönetici PowerShell'de:

```powershell
& "$env:USERPROFILE\Documents\AgNobet-kits\RC3\extracted\Agnobet-Professional-SOC.cmd" --profile "$env:USERPROFILE\Documents\AgNobet-kits\RC3\user-profile"
```

1. `user-profile` bu komutla ilk kez oluşur. `admin` ve `analyst` parolaları pencerede **bir kez** yazılır; kaydedin.
2. `http://127.0.0.1:47631/login` adresinden girin. Dört adımlık tanıtım açılır; "Sonra" ile geçilebilir.
3. İzleme ve gölge analiz kapalı gelir. Ayrıntı: [başlangıç rehberi](KULLANICI_BASLANGIC_REHBERI.md).

## Yenilikler

- **Giriş ve tanıtım:** yeni giriş ekranı, dört adımlık tanıtım, V2 hata sayfaları. Eski arayüz kalıntıları temizlendi ([denetim](UI_03_AUDIT.md)).
- **Yanıt gözlemi:** yoğun trafik alarmlarının yanında karşı tarafın yanıt verip vermediği görünür. Kararı değiştirmez ([rapor](DETECT_03B_REPORT.md)).
- **Gölge analiz:** AI Analisti sayfasında, yönetici açarsa V1'in yanında çalışır. Alarm üretemez. Pakette onaylı model yok ([rapor](AI_03_SHADOW_REPORT.md)).
- **LIVE-04A düzeltmeleri** (B9–B13) ilk kez pakette ([rapor](LIVE_04A_REPORT.md)).

## Geri dönüş

Uygulamayı kapatın ve rc.2'yi kendi klasöründen açın; rc.2 paketi değişmedi. rc.3'ün kullandığı bir test profili rc.2'de, sonra yeniden rc.3'te açıldı: alarm ve hesap sayıları aynı kaldı. Yine de profili değiştirmeden önce kopyasını alın.

## Bilinen sınırlamalar

- Fiziksel ağ rc.3 ile denenmedi. LIVE-03 fiziksel kabulü rc.2'ye aittir.
- B13 düzeltmesi gerçek ağda doğrulanmadı. B14 alarmı çözülmedi.
- AI Analisti'nde bir ham kod görünüyor (B15); tablette canlı trafik sayfası uzun (B16).
- Tespit başarısı ve çekirdek paket kaybı ölçülmedi.
- Suricata, Zeek canlı motorları ve makine öğrenmesi alarmları kapalı.
- Gölge analiz sonucu arayüzde 5–6 saniye gecikmeyle görünür.
