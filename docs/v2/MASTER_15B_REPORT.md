# AğNöbet 2.0 · MASTER-15B raporu

28 Aralık 2026 · Dal `master-15/experimental-live` · Aday paket `2.0.0-rc.14`

## Kısa sonuç

- **Isolation Forest, LightGBM ve Autoencoder artık canlı puan verebiliyor.** Yer: Yapay zekâ → **Deneysel canlı analiz**. Üçü aynı anda çalışır.
- **Gerçek ağda henüz denenmedi.** Aşağıdaki her şey hazır kayıtlarla veya kurgulanmış trafikle ölçüldü. Gerçek ağ izlemesini siz başlatacaksınız: [adımlar](MASTER_15B_PROVA.md), yaklaşık 17 dakika.
- **İzin 7 Ocak 2027 23.59'da kendiliğinden biter** ([karar](MASTER_15B_KARAR.md)).
- Modeller hâlâ **kabul edilmiş değildir**. Uyarıları yalnız sekiz kural üretir.

## Modeller tek tek

| | Isolation Forest | LightGBM | Autoencoder |
|---|---|---|---|
| Canlı puan izni | Var, 7 Ocak sonuna kadar | Var, 7 Ocak sonuna kadar | Var, 7 Ocak sonuna kadar |
| Paketten, kurgulanmış trafikte, 7 dakika | 31 puan, 8'i eşiğin üstünde | 31 puan, hepsi altında | 31 puan, hepsi altında |
| Canlı yolun puanı kayıtlı analizle aynı mı? | Evet, 5 kayıt | Evet, 5 kayıt | Evet, 5 kayıt |
| Gerçek ağda gözlenen puan | **Henüz yok** | **Henüz yok** | **Henüz yok** |
| Bu ağın normalini biliyor mu? | Hayır | Hayır | Hayır |
| Kabul durumu | Kabul edilmedi | Kabul edilmedi | Kabul edilmedi |

**Olağan trafikte de eşik geçilebilir.** Kurgulanmış, saldırısız trafikte Isolation Forest 31 ölçümün 8'inde eşiğini kıl payı geçti (örneğin 0,5515; eşik 0,5501). Bu bir arıza değil: model başka bir bilgisayarda öğrendi. Gerçek ağınızda da benzerini görebilirsiniz. Eşiğin geçilmesi saldırı kanıtı değildir.

## Ekrana eklenenler

| İstek | Ekrandaki karşılığı |
|---|---|
| Puan, eşik, zaman | Her modelin kendi çizgisi, kesikli eşiği ve aynı zaman ekseni. **Tablo** düğmesi sayıları gösterir |
| Ölçülen özellikler | Sekiz ölçüm, son 10 saniye ve bu gösterimdeki olağan değer; belirgin farklı olan işaretli |
| Modellerin karşılaştırması | Kaç puan, kaç kez eşiğin üstünde, kaç kez yalnız o model; hepsinin birleştiği ve ayrıldığı ölçümler |
| Sekiz kuralla karşılaştırma | Kural başına uyarı sayısı ve o sırada her modelin eşiğinin üstünde olup olmadığı. Puan yoksa "puan yoktu" yazar |
| Gerçek ağ doğrulaması | **Kısa doğrulama:** dokuz denetim; Tamam, Bekleniyor, Tutmadı, Ölçülemedi |
| Deneysel kullanım | Başlıkta sürekli "Modeller alarm üretmez"; altta izin tarihi ve "kabul edilmiş değildir" |

Karşılaştırma yalnız **aynı anda ne olduğunu sayar**. Kimin haklı olduğunu söylemez, başarı veya saldırı yakalama oranı değildir.

**Paket kaybı iki ayrı sayıdır.** Analize alınamayan paket gösterim sürerken görünür. Yakalama sürücüsünün kaybettiği paket yalnız izleme **kendi süresiyle** bitince öğrenilir; elle durdurulursa "Ölçülemedi" yazar, sıfır yazmaz. Önceki sürümde bu sayının Trafik sayfasında çıkacağı yazıyordu ama çıkmıyordu; düzeltildi.

## Performans, bellek, işlemci ve kayıp

**Hazır kayıtla** (55.487 paket, üç tekrar; [kanıt](../evidence/master-15b/lesson-cost.json)):

| | Kapalı | Üç model |
|---|---|---|
| Yakalama tarafında paket başına süre | 78 µs | 84 µs |
| Bir ölçümün puanlanması, orta / en yavaş %5 | – | 0,36 / 0,68 ms |
| Ayrı sürecin en yüksek belleği (sınır 384 MB) | – | 25 MB |
| 44 dakikalık kayıt için işlemci süresi | – | 0,6–0,8 sn |
| Kaybolan paket / atlanan gözlem | 0 / – | 0 / 0 |

Çok sayıda sahte adresli yoğun girdide bellek 129 MB'a çıktı; kayıp yine 0.

**Pakette, gerçek hızda 6,8 dakika** (kurgulanmış trafik, üç model birlikte):

| Kısa doğrulama | Ölçülen | Sonuç |
|---|---|---|
| Kaynak gerçek ağ | Hayır, test trafiği | **Tutmadı** (doğrusu bu) |
| Her modelde yeterli puan | 31 / 30, üçünde de | Tamam |
| Sonuç gecikmesi, en yavaş %5 | 4,1 sn (en çok 5) | Tamam |
| Analize alınamayan paket | 0 | Tamam |
| En yüksek bellek | 24 MB (en çok 384) | Tamam |
| İşlemci | 0,003 çekirdek (en çok 1,5) | Tamam |
| Yakalamada kaybolan paket | 0, test trafiğinin kurgulanmış bildirimi | Tamam |

`dumpcap`'in kayıp bildirimi ayrıca gerçek programla okundu: hazır bir kayıt standart girdiden verildi, 30.754 paket alındı, 0 kayıp. Gerçek ağ kartındaki kaybı ancak sizin doğrulamanız gösterir.

## Yol boyunca bulunan ve düzeltilenler

- **Sakin trafikte puan gecikiyordu.** Bir ölçüm ancak sonraki paket gelince kapanıyordu; ilk uzun denemede gecikme 5,08 saniyeyle sınırı aştı. Sınır gevşetilmedi. Artık paket gelmezse ölçümü saat kapatıyor. Beş kayıtta 757 yerde denendi: ölçülen değerler ve puanlar aynı ([kanıt](../evidence/master-15b/lesson-clock.json)).
- Telefon genişliğinde "Sonuç" sütunu kesiliyordu.
- Çok küçük işlemci kullanımı "0" görünüyordu; artık "0,003" yazıyor.
- Sürücü kaybının nerede görüneceğini söyleyen cümle yanlıştı (yukarıda).

## Değişmeyenler

- **Sekiz kural:** 34 girdide üç model açık ve kapalıyken 0 fark (2.119 işaret, 207 uyarı); [kanıt](../evidence/master-15b/lesson-parity.json). Bu denemede kayıtlar gerçek hızın çok üstünde oynatılır. Gösterimin kuyruğu iki girdide yetişemedi (`torii` 23.500, `hakai` 39 gözlem atladı); kurallar hiçbir şey kaybetmedi.
- Üretim kabul ölçütleri, geçmiş araştırma sonuçları ve 11 koşullu araştırma gösterimi.
- Kişisel modeller ve saklama süreleri. Bu izin listesine giremezler.
- Yeni eğitim, eşik ayarı veya trafik kaydı yapılmadı. Yakalama başlatılmadı.
- rc.13, rc.12, profiller ve masaüstü kısayolu. MASTER-12 ile birleştirilmedi; push veya yayın yok.

## Testler

Hazır veya kurgulanmış trafikle yapıldı. Windows arka ucu, Windows tarayıcı, puan karşılaştırması ve paket denemeleri son düzeltmeden sonra baştan çalıştırıldı. Öteki satırlar ondan öncedir; düzeltme web ve servis koduna dokunmadı.

| Denetim | Sonuç |
|---|---|
| Windows arka ucu | 1.496 geçti, 24 atlandı |
| Python araştırma | 968 geçti |
| Web birim testleri | 1.230 geçti; tür, yazım ve karşıtlık denetimi 0 hata |
| Servisler, veritabanı ve Redis dahil | 734 + 269 geçti, 1 atlandı |
| Tarayıcı, Windows sürümü | 63 / 63 |
| Tarayıcı, sunucu sürümü | 190 / 190 |
| Canlı yolun puanı kayıtlı analizle aynı mı? | 5 kayıt, tek tek ve birlikte: aynı |
| Saatin ölçümü kapatması puanı değiştiriyor mu? | 757 yerde: hayır |

Yinelenen iki deneme oldu:

- Bir arka uç testi ilk seferde bağlantı kopması yüzünden kaldı, sonraki 7 çalıştırmada geçti. Sunucu yetkisiz isteği gövdesini okumadan reddediyor; Windows bağlantıyı bazen cevap okunmadan kesiyor. İstek her durumda reddedildi.
- Bir paket denemesini bellek koruması durdurdu, çünkü yanında başka bir test çalışıyordu. Tek başına yinelendi ve geçti.

## Paket

`%USERPROFILE%\Documents\AgNobet-kits\MASTER-15B\` · Açılış: `AGNOBETI_AC.cmd`

| | |
|---|---|
| ZIP | `2.0.0-rc.14\delivery\Agnobet-2.0.0-rc.14-Windows.zip`, 108 MB |
| SHA-256 | `be8d705fa9da052cdeafa0ffa926807ffc7746a99db52a8f45a515ae5b57e8b0` |
| Bütünlük | 3.626 dosya, listeyle fark yok |
| Pakette model, kayıt veya kişisel veri | Yok. Modeller bilgisayarınızdaki yerlerinden, özetleri denetlenerek okunur |
| Paket denemeleri | Açılış, giriş, kurallar, tablet, dokunma, araştırma gösterimi, kayıtlı analiz, yeniden başlatma, 7 dakikalık üç model: hepsi geçti |
| Model dosyaları yokken | Puan yerine "dosya yok" der; trafik ölçümü ve izleme sürer |
| Ekran genişlikleri | 360, 390, 820, 1440; Türkçe ve İngilizce; taşma yok |
| rc.13 | Aynı: `57d411623f7d…` |
| rc.12 | Aynı: `90c3a2001b5e…` |

Paket yayımlanmadı, masaüstü kısayolu değişmedi.
