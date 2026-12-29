# Değişiklikler · Changelog

Sürüm numarası [SemVer](https://semver.org/lang/tr/) biçimindedir. `rc` sürüm adayıdır, üretim sürümü değildir.

## 2.0.0-rc.17 · 29 Aralık 2026

GitHub'da ön sürüm olarak yayımlanır. Üretim sürümü değildir.

**Düzeltildi**
- Yoğun trafik uyarılarının açıklaması büyük indirmeyi, hız testini ve görüntülü görüşmeyi olası neden diye gösteriyordu. Kurallar bunlara bakmaz: biri yanıtsız yeni bağlantıları, öteki istenmemiş UDP ve ICMP paketlerini sayar. Metinler kuralların baktığı şeyi anlatıyor.
- Zeek'in kural kaydındaki sürümü 9.0.1 yazıyordu; bu bilgisayarda çalışan motor 9.0.2'dir.

**Değişmedi**
- Sekiz kuralın kararları ve eşikleri, üç model, bellek davranışı, tablet uygulaması (2.0.0-rc.15).

## 2.0.0-rc.16 · 29 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-18 raporu](docs/v2/MASTER_18_REPORT.md).

**Düzeltildi**
- AğNöbet açıkken kendiliğinden kapanma: açtığı tarayıcı uygulamanın 1.152 MB'lık bellek sınırının içinde kalıyordu. Artık sınırın dışında açılıyor; uygulama kapanınca tarayıcı da kapanmıyor.
- Suricata dosyası bellek yetmediği için denetlenemezse uygulama çalışmayı sürdürür ve motoru "Doğrulanamadı" gösterir.
- Web sunucusu beklenmedik biçimde kapanırsa yeniden başlatılır (on dakikada en çok iki kez).
- Aynı profili ikinci kez açmak hata vermek yerine açık olan pencereyi gösterir.

**Eklendi**
- Kaynak durumu: normal, tasarruf, kritik. Tasarrufta ekranlar seyrek yenilenir; kritikte deneysel modeller kapanır, izleme ve sekiz kural sürer.
- Açılış için bellek yetmezse eldeki ve gereken miktar yazılır.

**Değişti**
- Boş bellek 2 GB'ın altına inince uygulama artık hemen kapanmaz; deneysel modeller kapanır. 10 saniye boyunca 1 GB'ın altında kalırsa güvenli biçimde kapanır.
- Gizli sekmeler sunucuya soru sormaz.

**Değişmedi**
- Sekiz kuralın kararları, üç model ve 7 Ocak 2027 sonunda biten izinleri, saklama süreleri, her motor çalışmasından önceki dosya doğrulaması.

## 2.0.0-rc.15 · 29 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-16 ve 17 raporu](docs/v2/MASTER_16_17_REPORT.md).

**Birleşti**
- Farklı ağlarda cihaz tanıma, cihaz hafızası ve tablet düzeltmeleri (MASTER-12, 12B) ile üç modelin canlı analizi (MASTER-15B) artık aynı uygulamada.

**Eklendi**
- Ana ekranda düğmenin altında trafik, uyarılar, son ağ hareketleri, görülen cihazlar ve yapay zekâ durumu.
- Ağ haritasında gruplama, arama, tam ekran ve ölçülen trafiğin yönünü gösteren ışık. Yalnız görülen bağlantılar çizilir.
- Protokol payları, yerel ağ ve internet ayrımı, en çok konuşulan adresler.
- Uyarı ayrıntısı artık sırayla anlatır: ne oldu, hangi trafik, hangi kural ve kanıt, neden şüpheli, ne kontrol edilmeli.
- Yeni giriş ekranı ve tanıtım. Tanıtımı bitirmiş hesaplara yeniden açılmaz.

**Değişti**
- Bütün sayfalar lacivert ve turkuaz ortak görünümde. Yazılar uygulamanın yazı tipinde, kodlar yalnız teknik ayrıntıda.
- Saatler bu bilgisayarın saatidir (önceden UTC).
- **Bilinen tehditler** sekmesi menüden kalktı; Windows sürümünde bu bilgi yoktur. Sayfaya Kayıt özetinden ulaşılır.
- Doğrulama sekmesinin başlığı "Onaylı canlı model yok" oldu.

**Değişmedi**
- Sekiz kuralın eşikleri ve kararları, üç modelin 7 Ocak 2027 sonunda biten izni, saklama süreleri. Model, kayıt ve kişisel veri pakette yoktur.

## 2.0.0-rc.14 · 28 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-15B raporu](docs/v2/MASTER_15B_REPORT.md).

**Eklendi**
- **Deneysel canlı analiz** artık üç modelin canlı puanını da gösterir: Isolation Forest, LightGBM ve Autoencoder, aynı anda. [Proje sahibinin kararı](docs/v2/MASTER_15B_KARAR.md); izin 7 Ocak 2027 sonunda kendiliğinden biter.
- Sakin ağda puan artık sonraki paketi beklemez; ölçümü saat kapatır. Puanlar değişmez.
- Ölçülen sekiz trafik özelliği, bu gösterimdeki olağan değerleriyle.
- Modellerin birbirleriyle ve sekiz kuralla karşılaştırması.
- **Kısa doğrulama:** puan sayısı, gecikme, bellek, işlemci ve paket kaybı. Yakalamada kaybolan paket, izleme kendi süresiyle bitince gösterilir.

**Değişmedi**
- Üç model de kabul edilmiş değildir. Uyarıları yalnız sekiz kural üretir; eşikleri ve kararları aynı. Kişisel modellerin süresi, üretim kabul ölçütleri ve geçmiş sonuçlar aynı. Model, kayıt ve kişisel veri pakette yoktur.

## 2.0.0-rc.13 · 28 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-15 raporu](docs/v2/MASTER_15_REPORT.md).

**Eklendi**
- **Yapay zekâ → Deneysel canlı analiz:** bu bilgisayarın o anki trafiğini 15 veya 30 dakika boyunca 10 saniyelik ölçümlerle gösterir. Yalnız bilgisayardaki yönetici açabilir. Kendiliğinden kapanır, değerleri siler. Bu sürümde hiçbir modelin canlı puan izni yoktur; üç kartta nedeni yazar.
- **Kayıtlı analiz → Üçü birlikte:** Isolation Forest, LightGBM ve Autoencoder aynı zaman ekseninde, her biri kendi ölçeği ve eşiğiyle.

**Değişti**
- Yapay zekâ sayfasındaki **Canlı analiz** sekmesinin adı **Doğrulama durumu** oldu.

**Değişmedi**
- Kabul edilmiş model yok. Sekiz kuralın eşikleri ve uyarı kararları aynı. Model, kayıt ve kişisel veri pakette yoktur.

## 2.0.0-rc.12 · 28 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-14D raporu](docs/v2/MASTER_14D_REPORT.md).

**Eklendi**
- **Yapay zekâ → Kayıtlı analiz:** hazır bir kayıt 1x, 2x, 5x veya 10x hızda oynar. Üç model, basit bir istatistik ve sekiz kural her anı o anda hesaplar. Duraklatma, ileri gitme, baştan başlatma ve model seçimi var.
- Bir an işaretlendiğinde nedeni en çok iki kısa cümleyle yazılır.

**Değişmedi**
- Kabul edilmiş model yok; canlı izlemede kendiliğinden çalışan model yok. Sekiz kuralın eşikleri ve uyarı kararları aynı. Model, kayıt ve kişisel veri pakette yoktur.

## 2.0.0-rc.11 · 27 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [MASTER-14 raporu](docs/v2/MASTER-14_FINAL_REPORT.md).

**Eklendi**
- **Yapay zekâ** sayfasında **Canlı analiz** ve **Kayıtlı analiz** ayrı sekmeler. Canlı bölüm, çalışan bir deneme modeli varsa puanını, zaman grafiğini, olağandan farklı ölçümleri ve sekiz kuralla karşılaştırmayı gösterir.
- **Araştırma gösterimi:** kabul edilmemiş tek bir modelin canlı puanını sınırlı süreyle göstermek için izin. On bir koşulun hepsi tamamsa açılabilir; yalnız yönetici, yalnız bilgisayardan açar. Süresi dolunca, **Durdur**'a basınca, çıkış yapınca ve uygulama yeniden açılınca kapanır.
- Deneme analizi, bellek veya işlemci sınırını aşan ya da art arda hata veren modeli bırakır ve nedenini yazar. İzleme sürer.

**Değişmedi**
- Kabul edilmiş model yok; canlı izlemede kendiliğinden çalışan model yok. Sekiz kuralın eşikleri ve uyarı kararları aynı. Model, kayıt ve kişisel veri pakette yoktur.

## 2.0.0-rc.10 · 26 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [üç model adayı](docs/v2/MASTER_13_REPORT.md).

**Eklendi**
- **Model denemeleri** sayfasında **Kayıt üzerinde dene**: eğitilmiş bir model hazır bir kayıtta bu bilgisayarda çalışır, puanı sekiz kuralın aynı kayıttaki uyarılarıyla yan yana görünür. Durdurulabilir ve yeniden başlatılabilir.
- Aynı deneme komut satırından: `python -m research.ai.trials run <model> <kayıt>`.

**Düzeltildi**
- Canlı yapay zekâ denemesi açıkken çıkış yapmak, nadir bir zamanlamada uygulamayı kilitleyebiliyordu.

**Değişmedi**
- Canlı izlemede çalışan model yok. Sekiz kuralın eşikleri ve uyarı kararları aynı. Model ve kayıt dosyaları pakette yoktur.

## 2.0.0-rc.9 · 26 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [tablet bağlantısı](docs/v2/MASTER_11_TABLET.md).

**Değişti**
- Tablet artık kullanıcının kendi Tailscale ağı üzerinden bağlanır. AğNöbet açılınca bağlantı kendiliğinden açılır; tablette simgeye basmak yeterlidir, parola sorulmaz.
- Tablet bir kez, 16 rakamlık tek kodla eklenir. Bilgisayar kapalıysa bekler ve kendiliğinden bağlanır.
- Tablet, onu ekleyen yönetici adına işlem yapabilir. Kullanıcılar, tablet ekleme ve kaldırma, AğNöbet'i kapatma bilgisayarda kalır.
- Bilgisayarda çıkış yapmak veya yeniden girmek, tabletten başlatılan izlemeyi durdurmaz; tersi de geçerlidir.

**Kaldırıldı**
- Wi-Fi üzerinden çalışan salt okunur tablet köprüsü. Eski tablet uygulaması bu sürüme bağlanmaz; yenisi üzerine kurulur ve tablet yeniden eklenir.

## 2.0.0-rc.8 · 25 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı.

**Değişti**
- **Durum ve kayıtlar**, **Ölçüm ve analiz** ile **Yönetim** üst çubukta. Sayfaları çubuğun altında sekme olarak durur. Dar pencerede ve telefonda bu bölümler Diğer menüsündedir.
- Diğer menüsü kısaldı: trafik ayrıntıları, denemeler, tanıtım, hesap ve görünüm ayarları.

## 2.0.0-rc.7 · 25 Aralık 2026

Yerel aday; GitHub'da yayımlanmadı. Ayrıntı: [rapor](docs/v2/MASTER_08_REPORT.md). rc.6 da yerel kaldı.

**Eklendi**
- Cihazlar sayfası: bu bilgisayarın gördüğü cihazlar, harita ve liste. Ağdaki toplam yalnız doğrulanınca yazılır.
- Canlı trafikte gelen ve giden veri ayrı görünür.
- Animasyonu üst çubuktan durdurma. İzlemeyi etkilemez.
- Yapay zekâ sayfası, bugün canlıda ne çalıştığını ve puan yoksa nedenini söyler.
- Yönetici uygulamayı **Diğer → AğNöbet'i kapat** ile kapatabilir; önce onay istenir.

**Değişti**
- Yeni görünüm ve sade dil. Üç ana yer: İzleme, Cihazlar, Tehditler; kalan sayfalar **Diğer** menüsünde. Eski adresler çalışır.
- Uygulama ve eşleşen tablet İzleme sayfasıyla açılır.
- Uyarılar "ne oldu, neden önemli, ne yapabilirim" sırasıyla anlatılır.
- İzleme ekranı sunucuya dakikada 171 yerine 34 istek gönderir. Animasyon açıkken tarayıcıyı rc.6'dan biraz fazla çalıştırır (%5,7; önce %4,6).

**Düzeltildi**
- Web sunucusu yalnız kendi adresine cevap verir; yabancı `Host` başlığını reddeder.
- Çok sayıda hedef içeren bir pencere gölge analizini artık kapatmaz.

**Değişmedi**
- Sekiz canlı kuralın eşikleri ve önem düzeyleri. Canlıda onaylı model yok.

## 2.0.0-rc.5 · 24 Aralık 2026

2.0 dizisinin GitHub'da yayımlanan ilk adayıdır. Ayrıntı: [sürüm notları](docs/v2/RC5_RELEASE_NOTES.md).

**Eklendi**
- 13 tehdit sınıfının kapsam tablosu: ne görülür, ne görülmez, neden.
- "Canlı model neden yok?" bölümü: denenen adaylar ve elenme nedenleri.
- Masaüstü kısayolu: `--install-shortcut`, `--restore-shortcut`. Uygulama açıksa ikinci pencere açmaz.
- Her tehdit sınıfı için çevrimdışı ikinci denetim (`research/coverage`; pakete girmez).
- Pakette üçüncü taraf lisans metinleri ve bileşen listesi.
- Tablet uygulaması 2.0.0-rc.5: eşleşen tablet Komuta Merkezi ile açılır, sayfalarda "salt okunur" notu görünür. v1.4.0'ın üzerine güncelleme olarak kurulur.

**Değişti**
- Komuta Merkezi, canlı trafik sayfası, kapsam tablosu ve eski sayfalar yeniden düzenlendi. Grafiklerde oturum başlangıcı ve ölçüm boşluğu ayrı görünür.
- Dokunmatik ekranda bütün hedefler en az 44 piksel.
- Saldırı laboratuvarı, disk yetersizse en az 10 GB gerektiğini söyler.
- Tehdit sayfası, alarm üreten kuralları artık "yalnız gölge" diye göstermiyor.

**Değişmedi**
- Sekiz canlı kuralın eşikleri ve önem düzeyleri.

## 2.0.0-rc.1 – rc.4 · Aralık 2026

Yerel adaylar; GitHub'da yayımlanmadı. Raporları `docs/v2` klasöründedir: [rc.2](docs/v2/RC2_RELEASE_REPORT.md), [rc.3](docs/v2/RC3_RELEASE_NOTES.md), [rc.4](docs/v2/RC4_RELEASE_NOTES.md).

- Yeni arayüz, iki dil, yörünge haritası, dedektör sağlığı, canlı güncelleme (SSE).
- Yavaş tarama için model araştırması; adaylar elendi.
- Alarm güvenilirliği: ölçüm kalitesi denetimi, tekrarların birleşmesi, dakikalık sınırlar.

## 1.6.0

Mezuniyet projesinin birinci dönem sürümü. Faz günlüğü: [PHASE_HISTORY_TR.md](docs/PHASE_HISTORY_TR.md).
