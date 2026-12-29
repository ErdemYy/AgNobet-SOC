# AğNöbet 2.0.0-rc.4 · Windows Sürüm Notları

23 Aralık 2026. **Sürüm adayı; üretim kullanımına hazır değil.** Kabul durumu: [rapor](RC4_ACCEPTANCE_REPORT.md).

## Paket

`%USERPROFILE%\Documents\AgNobet-kits\RC4\delivery\Agnobet-2.0.0-rc.4-Windows.zip` · 3.526 dosya ve manifest · kaynak `1963c24`

- ZIP SHA-256: `7489fe905da9784848110a7c1c6771e96a1e35ebd82d41217639d0c1227cc3b0`
- Manifest SHA-256: `6244576bc301ab33359ef7bf61973bc1549fa65e872c08f2504cfd57e275bb96`

## İlk açılış

Paket `RC4\from-zip` klasöründe açılmış durumda. Yönetici PowerShell'de:

```powershell
& "$env:USERPROFILE\Documents\AgNobet-kits\RC4\from-zip\Agnobet-Professional-SOC.cmd" --profile "$env:USERPROFILE\Documents\AgNobet-kits\RC4\user-profile"
```

1. `user-profile` bu komutla ilk kez oluşur. `admin` ve `analyst` parolaları pencerede **bir kez** yazılır; kaydedin.
2. `http://127.0.0.1:47631/login` adresinden girin. Dört adımlık tanıtım açılır; "Sonra" ile geçilebilir.
3. İzleme ve gölge analiz kapalı gelir. Ayrıntı: [başlangıç rehberi](KULLANICI_BASLANGIC_REHBERI.md).

## Yenilikler

- **Ham kodlar sözcüğe çevrildi (B15).** AI Analisti, vakalar, dedektör ve alarm ayrıntıları iki dilde sözcükle yazıyor. Teknik kimlikler (kural kodu, özet, sürüm) bilerek kod biçiminde duruyor.
- **Tablette kısa canlı sayfa (B16).** Grafikler ve uç tabloları yan yana, dedektör değerleri tek satırda. 820×1180'de sayfa Türkçede %22, İngilizcede %21 kısaldı; hiçbir bölüm kaldırılmadı.
- **Alarm ayrıntısı:** alarmın veri kalitesi ve ölçülemeyen değerler açıkça yazılıyor.
- **Kaynak araçları (pakette değil):** etiketli olaylar için çevrimdışı doğrulama, motor denetimi, karar eşliği karşılaştırması.

Alarm kararı, eşik ve önem düzeyi değişmedi: rc.3 kaynağıyla 34 girdide bütün sinyal ve alarmlar aynı ([kanıt](../evidence/master-04-05/release-parity.json)).

## Geri dönüş

Uygulamayı kapatın ve rc.3'ü kendi klasöründen açın; rc.3 paketi değişmedi. Profili değiştirmeden önce kopyasını alın.

## Bilinen sınırlamalar

- Tespit başarısı bağımsız veriyle ölçülmedi.
- Fiziksel ağ rc.4 ile denenmedi. B13 düzeltmesi gerçek ağda doğrulanmadı ([kart](B13_PHYSICAL_OBSERVATION_CARD.md)). B14 alarmı çözülmedi.
- Çekirdek paket kaybı ölçülemiyor; "bilinmiyor" görünür.
- Gölge analiz açıkken V1, hız sınırı olmayan rc.3 denemesinde %5–19 yavaşladı. Açık risk; rc.4'te yeniden ölçülmedi, gölge kapalı gelir.
- Suricata ve Zeek pakette yok, canlı motorları kapalı. Makine öğrenmesi alarmı kapalı.
- Zeek'in `conn.log` dosyası kaybolursa ana sistemin normalleştiricisi bunu bildirmiyor.
