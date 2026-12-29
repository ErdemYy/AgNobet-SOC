# V1 Kapasite Yalıtımı

`deploy/professional-live/live_ids.py`. Sınırlar yükseltilmedi: ortak bütçe 120.000, periyodiklik tablosu 4.096, yük belleği 65.536.

## Kalite artık nasıl belirleniyor?

| Koşul | Kimi etkiler |
|---|---|
| Zaman damgası gerilemesi | Bütün dedektörler |
| Eksik taşıma başlığı (%20 üzeri) | Bütün dedektörler |
| Bir dedektörün kapasite kaybı | Yalnız o dedektör |
| Belirli bir kararın kanıtının eksik olması | Yalnız o karar |

Eski motorda üçüncü satır da bütün dedektörleri etkiliyordu.

## Dedektörler

"Pay": her dedektöre ortak bütçenin 1/32'si (3.750 kayıt) ayrılır. Toplam aynı kaldığı için bir dedektörün tek başına kullanabileceği en yüksek miktar 120.000'den 97.500'e indi.

| Dedektör | Durum tabloları | Sınır | Sınır aşılınca |
|---|---|---|---|
| Port tarama, 10 sn + 5 sn bekleme | Hedef ve port kümeleri | Ortak bütçe; küme başına 4.096 | Bütçe: pencere çekimser. Küme sınırı: yalnız sayılır, eşik zaten aşılmıştır |
| Giriş denemesi, 60 sn | İstemci portları, FTP yanıtları | Ortak bütçe; 4.096 | Eşiğin altındaki istemci sayılamazsa pencere çekimser |
| Periyodiklik, 60 sn | Bağlantı geçmişi | 4.096 | Pencere çekimser; 2 saatten uzun süredir boşta olan kayıt kayıp sayılmaz |
| DNS, 60 sn | İstemci, sonek, NXDOMAIN adı | Ortak bütçe; istemci başına 512 ad | Bütçe: pencere çekimser |
| Giden hacim, 60 sn | Uç çifti | Ortak bütçe | Pencere çekimser |
| Tek kaynaklı sel, 10 sn | Uç çifti | Ortak bütçe | Pencere çekimser |
| UDP/ICMP seli, 10 sn | Hedef; konuşma geçmişi | Ortak bütçe; 50.000 konuşma | Son 30 sn'de kullanılan konuşma silinirse çekimser, 30 sn sonra düzelir |
| Dağıtık sel, 10 sn | Hedef; konuşma geçmişi | Ortak bütçe; 50.000 konuşma | Yalnız konuşması unutulan hedefin UDP'ye dayalı kararı çekimser |

UDP ve dağıtık sel dedektörlerinde kaynak ve uç ayrıntıları pencere başına 131.072 kayıtla ayrıca sınırlandı. Bu yeni bir sınırdır; önceden toplam sınır yoktu.

**Gerçek ortak bağımlılık:** Port tarama, paylaşılan yük belleğini okur. Bir bağlantı bellekten silinirse yalnız o bağlantıyı açık pencerede yoklamış tarama etkilenir.

## Neden 2 saat?

Periyodiklik kuralı en çok 15 aralığa bakar, ortalama en çok 3.600 sn, değişim katsayısı en çok 0,1 olabilir. Bu koşullarda tek bir aralık 5.000 saniyeyi geçemez; test bunu tarayarak doğruluyor. 7.200 saniye boşta kalan kayıt silinince kuralın bulabileceği bir dizi kaybolmaz.

Hide and Seek kaydındaki 193.430 olayın 193.136'sı bu türdendi. Kalan 294 olay gerçek kayıp sayılıyor ve 48 periyodiklik penceresini düşürüyor.

## Sayaçlar

`liveIds.detectors` altında her dedektör için kapasite olayı, kayıp türü, ayrıntı sınırı, pencere, çekimser pencere ve sinyal sayısı var. Adres içermez. Ortak bütçeyi kullanmayan dedektörde `stateItems` `null` döner, sıfır değil.

Toplam `capacityEvents` alanı korundu, ama anlamı biraz değişti: boşta kalmış periyodiklik kayıtları artık girmiyor, UDP konuşma kayıpları giriyor.
