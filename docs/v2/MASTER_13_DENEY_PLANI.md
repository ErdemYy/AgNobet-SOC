# MASTER-13 · Üç model adayının deney planı

26 Aralık 2026. Bu plan ve deneyin kodu, sonuçlara bakılmadan **önce** aynı yerel commit ile sabitlendi. Makinenin okuduğu hali: [`three-plan.json`](../evidence/master-13/three-plan.json). Kod plana uymuyorsa veya plan commit edilmemişse ofis deneyi çalışmaz; sonucu varsa ikinci kez çalışmaz.

**Önceki sonuçlar biliniyordu.** Isolation Forest'ın 11 ofis bilgisayarındaki ve kişisel iki gündeki sonuçları (K5 2/12; kişisel 1/5 yarım saat, 23/40 karışım) bu plan yazılırken belliydi. Autoencoder, doğrusal yeniden kurma ve bu biçimde eğitilmiş LightGBM için sonuç yoktu; yalnız A bilgisayarının **eğitim** gününde kodun çalıştığı denendi. Bütün ofis verisi daha önce görüldüğünden en iyi olası karar "geliştirme adayı"dır.

## Birincil soru

Aynı temiz sürede her model, sekiz kurala göre **kaç yeni yanlış olay** ekliyor; aynı kurgulanmış karışımlarda kuralların kaçırdığı **kaç durumu** görüyor?

## Adaylar ve referanslar

| Yöntem | Görevi | Ne öğrenir |
|---|---|---|
| Isolation Forest | Aday A | Bir bilgisayarın kendi olağan trafiği |
| Autoencoder (22→12→4→12→22, tanh) | Aday C | Aynı; puan, yeniden kurma hatası |
| LightGBM (ikili) | Aday B | Etiketli pencereler, bütün bilgisayarlar için tek model |
| Medyan/sapma | Referans | Aday sayılmaz |
| Doğrusal yeniden kurma (4 bileşen) | Autoencoder'ın referansı | Aday sayılmaz |
| Lojistik regresyon, son bir dakikadaki hedef sayısı | LightGBM'in referansları | Aday sayılmaz |
| Sekiz V1 kuralı | Ana motor | Değişmez, aday sayılmaz |

Hepsi aynı 22 girdiyi (`agnobet-deviation-input-v2`), 10 saniyelik pencereleri ve ürünün kendi çıkarıcısını kullanır. Adres, port numarası, ad, saat, gün, cihaz veya veri kümesi adı girdi değildir. Eksik değer sıfırla doldurulmaz: LightGBM ve orman "eksik" olarak görür, yeniden kurma yöntemleri eksik girdiyi hatanın dışında tutar.

Her yöntem için **tek ayar** vardır, arama yapılmaz. Isolation Forest, autoencoder ve LightGBM üç sabit tohumla (20261224, 20261225, 20261226) koşulur ve üçü de raporlanır.

## Veri

| Kimlik | Kaynak | Kullanım | Daha önce görüldü mü |
|---|---|---|---|
| Ofis A–K, çarşamba ve cuma | CICIDS2017 ham paketleri, 2017 | Eğitim çarşamba, ölçüm cuma | Evet |
| Beş zararlı yazılım kaydı | IoT-23, 2018–2019 (hakai, hide_and_seek, mirai, muhstik, torii) | Temiz trafiğin üzerine bindirilir | Evet |
| Kişisel 1. gün, 2. gün | Bu bilgisayar, 25 ve 26 Aralık 2026 | Yalnız yerel; Git'e girmez | Evet |

Açılmayanlar: Final-2, IoT-23 21-1, 42-1, 7-1 ve ayrılmış kör ölçüm malzemesi.

### Protokol 1 — olağan davranış (Isolation Forest, autoencoder, medyan/sapma, doğrusal)

| Ayrım | Veri |
|---|---|
| Eğitim | Aynı bilgisayarın çarşambası |
| Doğrulama (yalnız autoencoder) | Eğitim satırlarının son %15'i, arada 61 pencere (610 sn) boşluk; yalnız ne zaman durulacağını söyler |
| Eşik | Çarşamba 6 parçaya bölünür; her parçayı onu ve 610 sn çevresini görmemiş bir model puanlar; puanların %1'i eşiğin üstünde kalır |
| Ölçüm | Aynı bilgisayarın cuması |

Gruplar ikinci deneydeki gibi: geliştirme A, C, E, G, I; sonraki B, D, F, H, J, K. İkisi ayrı raporlanır.

### Protokol 2 — etiketli pencereler (LightGBM, lojistik, hedef sayısı)

| Ayrım | Veri |
|---|---|
| Eğitim | A, C, E, G, I'nın temiz çarşambası + aynı günün iki 45 dakikalık parçasına bindirilmiş **dört** aile |
| Erken durdurma | Eğitilen bilgisayarlardan olmayan başka bir geliştirme bilgisayarı |
| Eşik | Her geliştirme bilgisayarını görmemiş modelin o bilgisayarın temiz çarşambasındaki puanları; %1 |
| Ölçüm | B, D, F, H, J, K'nin cuması, temiz ve **dışarıda bırakılan beşinci aile** ile karışık |

Beş ailenin her biri bir kez dışarıda kalır; altıncı koşu hepsini kullanır ve yalnız temiz yük için okunur. Cihaz, gün ve zararlı yazılım kaydı iki tarafta aynı anda bulunmaz.

**Etiket:** IoT-23 yayıncısının kötü amaçlı dediği bir akışın en az bir paketinin düştüğü pencere olumludur. Karışımda böyle paketi olmayan pencere ne temiz ne kötü sayılır, eğitimden çıkarılır ve sayısı yazılır. Etiketi kurallar üretmez. İki sınıfın ve ailelerin ağırlığı eşitlenir; bu yalnız eğitim tarafında yapılır.

**Çok sınıflı model yok:** her aileden tek kayıt var, bağımsız sınıf desteği yok.

## Pencere, boşluk, olay

- Kullanılabilirlik: çıkarıcının kalite işareti olmayan ve en az girdi sayısını tutan pencere. Boşluk pencere sayılmaz.
- Isınma: puan, son 60 saniyedeki en az 3 pencerenin ortalamasıdır; daha azsa puan yoktur.
- İşaretler arası en çok 60 saniye ise tek dönem sayılır. "Saatte olay" sayısı ikinci deneydeki `episodes` ile aynıdır.
- Fark edildi: bulaşmadan sonra en az **3** pencere eşiğin üstünde. 1 ve 6 pencere yalnız duyarlılık olarak yazılır.
- Temiz süre: B, C, D, F, G için yayıncının bot saati (10.02–11.02) ve her bilgisayarda yayıncının bot dediği her akışın pencereleri, iki yandan 610 saniye boşlukla çıkarılır (E ve I'da birer akış var). Kuralların uyarıları da aynı sürede sayılır.
- Temiz yarım saat: 180 pencereden en az 150'si puanlı olmalı.
- Temiz ikizi zaten işaretlenen karışım ayrı sayılır.

## Karar kapıları

K1–K7 ikinci deneyin kapılarıdır, sınırları değişmedi. K5b, A1 ve A2 yenidir ve kararı yalnız zorlaştırır.

**K5b neden var:** plan yazılırken yayıncının etiketleri pencerelere eşlendi ve 11.30–12.00 kontrol yarım saatinin B, C, D, F, G'de (B'de 14.30'unkinin de) bot akışı içerdiği görüldü. İkinci deneyde bunlar "temiz" sayılmıştı. O deneyde işaretlenen iki kontrol (H 14.30, J 11.30) bot akışı içermez; yani önceki ret kararı değişmez, bu kontroller çıkarılınca oran 2/12 yerine 2/8 olur.

| Kapı | Sınır |
|---|---|
| K1 | En az 6 bilgisayar |
| K2 | İşaretlenen pay ortanca ≤ %2, en kötü ≤ %5; saatte ortanca ≤ 2 olay |
| K3 | Tohumlar arası sıra uyumu ≥ 0,90 |
| K4 | Medyan/sapmaya göre bilgisayarların ≥ 2/3'ünde daha iyi, ortanca kazanç ≥ 0,02 (yalnız Protokol 1) |
| K5 | Temiz kontrol yarım saatlerinin ≤ %10'unda işaret |
| K5b | Aynı sınır, yalnız yayıncının bot dediği akış **bulunmayan** kontrol yarım saatlerinde |
| K6 | Kuralların ≤ %20 gördüğü en az bir grupta ≥ %80 |
| K7 | Toplamda referanstan çok durum (Protokol 1: medyan/sapma; Protokol 2: hedef sayısı) |
| A1 | Autoencoder her tohumda doğrusaldan çok, ormandan az olmayan durum görür |
| A2 | Autoencoder hiçbir tohumda ormandan çok temiz yarım saat işaretlemez |

**K2'nin saatlik sınırı gruba uygulanır.** Kod (`deviation.decide`) ve MASTER-07/09 planları "saatte ortanca ≤ 2 olay" der; yani bilgisayarların ortancasıdır. D bilgisayarının 2,87'si bu yüzden önceki kararı değiştirmemişti. Cihaz başına okunsaydı D sınırı aşardı. İki sayı da yazılır, karar eski tanımla verilir.

A1 veya A2 tutmazsa autoencoder araştırmada kalır. Hiçbir kapı canlı kullanım izni vermez.

## Ayrı ölçümler (karara girmez)

- **Bütün temiz cuma:** her model ve sekiz kural için saatte yeni olay, en kötü bilgisayar, işaretli yarım saat; ikisinin birlikte ve yalnız başına konuştuğu dönemler. "Kurallar + model" bunun birleşimidir, puanlar toplanmaz.
- **Bot akışları:** yayıncının işaretlediği bilgisayarların gerçek (bindirilmemiş) trafiğinde yayıncının bot dediği akışların pencereleri. Görülmüş veri olduğundan sayılar geliştirme sonucudur.
- **Bağımsız precision, recall, F1, PR-AUC, ROC-AUC: `null`.** Bağımsız etiketli kayıt yok; karışımda saldırının doğal sıklığı yok.

## Kişisel bölüm (yalnız bu bilgisayarda)

`python -m research.ai.own_three …`; ofis K5'inden ayrıdır. Dört kişisel sınır `own_training.LIMITS` ile aynıdır: işaretli temiz dilim ≤ %2; saatte ≤ 2 olay; işaretli temiz yarım saat ≤ %10; `hide_and_seek` veya `mirai`nin ilk yarım saatinden en az birinde ≥ %80.

1. **Yeniden üretim:** 1. gün eğitim, 2. gün ölçüm; eski orman sonucunun aynısı çıkmalı. 2. gün artık bağımsız değildir.
2. **Aynı ayrımda** autoencoder, doğrusal ve medyan/sapma.
3. **Sekiz kural**, 2. günün aynı paketlerinde ve aynı 40 karışımda. Bunun için o günün ham kaydı bir kez okunur, yalnız sayılar kalır.
4. **138. dakika:** hangi girdiler olağandan uzak, eşiğe ne kadar yakın, çevresi ne kadar puanlı, işaretler nasıl birleşti. Değerler yerel dosyada kalır. O süre veriden çıkarılmaz, nedeni varsayılmaz.
5. **Ofiste eğitilen LightGBM**, hiç görmediği bu ağda ne kadar boş yere işaretliyor. Karara girmez.
6. **İki günlük aday** dondurulur. Yeni bir günde en az **10** tam, çakışmayan temiz yarım saat olunca **bir kez** ölçülür. Süre yetmezse yalnız geçerli süre söylenir, sonuç söylenmez; böylece kayıt sonuca bakarak uzatılamaz. Tam 10 yarım saatte 1 yanlış işaret %10'dur ve sınırda geçer; bu kadar az örnek genel güvenilirlik kanıtlamaz.

## Kaynak bütçesi ve deneme sayısı

- Ofis deneyi bir kez koşar: 44 + 30 iş, en çok 5 süreç; başlarken en az 3 GB boş bellek ve 20 GB disk ister.
- Kişisel karşılaştırma tek ayarla koşar.
- Kod hatası yüzünden yarıda kalan koşu, nedeni ve düzeltmesiyle rapora yazılır.

## Bilinen sınırlar

Karışımlar kurgudur: küçük Linux cihazlarının trafiği ofis bilgisayarının adresine bindirilir. Kayıtlar 2017–2019 tarihlidir. Beş aileden birer kayıt vardır. Kişisel ölçüm tek bilgisayar ve iki gündür.
