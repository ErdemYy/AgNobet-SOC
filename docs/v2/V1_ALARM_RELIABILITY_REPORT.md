# V1 Alarm Güvenilirliği

## Bir sinyalin sonucu

| Sonuç | Nerede görünür |
|---|---|
| Sinyal üretildi | Dedektör sayacı `signals` |
| Alarm oluşturuldu, birleştirildi | `decisions.alerted`, `decisions.merged` |
| Dedektör kapasitesi nedeniyle değerlendirilemedi | `abstentionReasons.detector_capacity` |
| Genel veri kalitesi nedeniyle değerlendirilemedi | `abstentionReasons.general_data_quality` |
| Kanıt yetersiz | `abstentionReasons.insufficient_evidence` |
| Mevcut politika durdurdu | `rate_limited`, `suppressed_cooldown`, `suppressed_false_positive` |
| UDP dedektörünün içeride durdurduğu aday | Dedektör sayacı `withheld` |

Alarm oluşturamayan sinyal `abstention` alanı taşır (`agnobet-abstention-v1`: kapsam ve bütün nedenler). Birden çok neden varsa genel veri kusuru önce gelir.

## Değişmeyenler

- Eşikler ve dedektör tanımları `ab8a4ce` ile test içinde karşılaştırılıyor.
- 300 sn birleştirme, dakikada dedektör başına 10 ve toplam 30 alarm, tekrar kuralları.
- Kanıt kimlikleri (`windowSha256`), alarm biçimi, maskeleme ve yetkiler.
- Dedektör sürümleri: karar kuralı değişmediği için artırılmadı.

Yeni alanlar isteğe bağlı. Eski alarm dosyası sorunsuz yükleniyor; gerekçesi kaydedilmemiş eski çekimserlikler `unattributed` olarak görünüyor.

## Kararı değişebilen durumlar

1. **Başka dedektörün kaybı** artık çekimserlik nedeni değil. Alarm sayısındaki artışın kaynağı bu.
2. **UDP kuralı** konuşma tablosu dolduktan sonra 30 saniye içinde düzeliyor. Bu süre, kuralın başlangıçta kullandığı bekleme süresiyle aynı.
3. **UDP kuralı yeni bir durumda çekimser kalıyor:** sığmayan uçlara giden paketler yanıt oranını değiştirebilecekse aday durduruluyor.
4. **Dağıtık sel** unutulan konuşmanın sahibi olan hedefte çekimser kalıyor. Önceden bu kayıp hiç görünmüyordu.
5. **Port tarama** yokladığı bağlantının yük kaydı silinmişse çekimser kalıyor.
6. **FTP** yanıt belleği dolduğunda, eşiğin altındaki istemci için tahmin yürütülmüyor.

Son dört madde korumayı sıkılaştırır.

## Muhstik

34 tarama sinyalinin hepsi aynı cihaz, port ve kurala ait. 32'si yalnız periyodiklik tablosu dolduğu için çekimserdi.

| | Eski | Yeni |
|---|---:|---:|
| Alarm | 1 | 3 |
| Mevcut alarma birleşen | 1 | 31 |
| Çekimser | 32 | 0 |

Sinyaller üç kümede: başta, 3,8 saat sonra ve 14,3 saat sonra. Her küme bir alarm açıyor; küme içindekiler 300 sn kuralıyla birleşiyor. Artık değerlendirilemeyen sinyal yok. Kalan 31'in ayrı alarm olmaması birleştirme politikasının sonucudur.

## Hue

Normal cihazdaki 3 periyodik bağlantı sinyali eski ve yeni motorda aynı: 2 alarm, 1 birleşme. İki hedefe saat başı, neredeyse kusursuz aralıklı 80 portu bağlantıları. Kapasite kaybı yok, yani düzeltmeyle ilgisi yok. Eşik ve politika bu görevde değiştirilmedi; normal periyodik hizmetler için ayrı bir karar gerekiyor.
