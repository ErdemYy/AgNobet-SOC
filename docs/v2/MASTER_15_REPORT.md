# AğNöbet 2.0 · MASTER-15 raporu

28 Aralık 2026 · Dal `master-15/experimental-live` · Aday paket `2.0.0-rc.13`

## Kısa sonuç

- **Yeni ekran hazır:** Yapay zekâ → **Deneysel canlı analiz**. Yalnız bu bilgisayardaki yönetici açabilir, 15 veya 30 dakika sürer, varsayılan olarak kapalıdır ve kendiliğinden kapanır.
- *(Sonradan, 28 Aralık 2026: karar verildi ve rc.14'te uygulandı; bkz. [MASTER-15B](MASTER_15B_REPORT.md). Aşağısı rc.13'ün durumudur.)*
- **Üç modelin hiçbiri canlı puan vermiyor.** Projenin yazılı kuralı buna izin vermiyor. Kural gizlice aşılmadı; üç kartta da neden yazıyor.
- **Bugün canlı çalışan bölüm trafik ölçümüdür:** o anki trafik, değişen ölçümler ve aynı aralıktaki kural uyarıları.
- **Üç model aynı zaman ekseninde görülebiliyor, ama kayıtlı trafikte:** Kayıtlı analiz → **Üçü birlikte**.
- **Teknik yol üç model için de hazır.** Yalnız teste özel bir izinle, hazır kayıtlarda denendi: puanlar kayıtlı analizle birebir aynı, sekiz kuralın kararları değişmedi.
- **Fiziksel ağda hiçbir şey ölçülmedi.** Yakalama başlatılmadı.

## Hangi kural engelliyor?

| | |
|---|---|
| Dosya | [`MASTER_14C_AKADEMIK_GOLGE.md`](MASTER_14C_AKADEMIK_GOLGE.md), "Neden yalnız bu aday?" |
| Soru | "Sunumda canlı gösterilebilir mi?" |
| Cevap | LightGBM, Isolation Forest ve autoencoder için: "Hayır. Kabul edilmediler ve başka ağda öğrendiler." |
| Destekleyen belgeler | [`MASTER_13_MODEL_KARTLARI.md`](MASTER_13_MODEL_KARTLARI.md), `AGENTS.md`, `ML_VALIDATION_PLAN.md` |
| Koddaki karşılığı | `deploy/professional-live/ai_lesson_models.py`: `PERMITTED = {}` |

**11 koşul bunu kapsamıyor.** O koşullar tek bir kişisel modelin araştırma gösterimi içindir (`ai_research.py`). Üç genel model için cevap yukarıdaki tablodadır ve doğrudan "hayır"dır. Bu yüzden 11 koşulu geçmek de, ders amacıyla yeni bir ekran yapmak da izni kendiliğinden vermez.

**Gereken ürün kararı tektir:** "Üç genel model, yalnız ders gösteriminde, uyarı üretmeden ve en geç 7 Ocak 2027 sonuna kadar canlı puan gösterebilir mi?" Evetse belgedeki kural değişir, `PERMITTED` içine üç satır yazılır, paket yeniden üretilip denenir. Hayırsa hiçbir şey değişmez.

Kişisel modeller bu kararın dışındadır. Birincisi açıklama koşulunda kaldı, ikincisi hiç görmediği bir günde sınanmadı.

## Üç modelin uygunluğu

Ortak olanlar: genel sürümdür, kişisel veri içermez. Dosyalar bu bilgisayarda `%LOCALAPPDATA%\AgNobet\model-trials\models` altındadır, düz JSON tablosudur, özeti (SHA-256) tutmazsa açılmaz. 22 ölçüm alırlar; sıra, birim ve ölçekleme model dosyasındadır. Pencere 10 saniyedir, puan son 60 saniyedeki en az üç pencerenin ortalamasından çıkar.

| | Isolation Forest | LightGBM | Autoencoder |
|---|---|---|---|
| Dosya ve sürüm | `isolation-forest.json`, m13-three-1 | `lightgbm.json`, m13-three-1 | `autoencoder.json`, m13-three-1 |
| Eğitim ortamı | Bir ofis bilgisayarının normal günü | Beş ofis bilgisayarının temiz trafiği ve etiketli zararlı trafik | Bir ofis bilgisayarının normal günü |
| Puan yükselince | Öğrendiği normale daha az benziyor | Eğitimdeki zararlı trafiğe daha çok benziyor | Öğrendiği normale daha az benziyor |
| Eşik | 0,55008 | 0,63246 | 1,65003 |
| Eşiğin kaynağı | Eğitim gününde, puanlanan bölümü görmemiş modellerle; puanların %1'i üstte | Aynı | Aynı |
| İlk puan için gereken geçmiş | Yaklaşık 100 saniye | Yaklaşık 100 saniye | Yaklaşık 100 saniye |
| Canlı ölçümlerle biçim uyumu | Uyuyor | Uyuyor | Uyuyor |
| Bu bilgisayarın normalini biliyor mu? | Hayır | Hayır | Hayır |
| Proje kararı | Kabul edilmedi | Kabul edilmedi | Kabul edilmedi |
| Canlı kullanım izni | **Yok** | **Yok** | **Yok** |

Dosyaların kendi son kullanma tarihi yoktur; izin verilirse tarihli olmak zorundadır, tarihsiz satır kodda geçersizdir. Yeniden eğitim yapılmadı, eşik değişmedi, eksik ölçüm sıfırla doldurulmadı.

## Nasıl çalışıyor?

Yakalama ve sekiz kural eskisi gibi çalışır. Gösterim açıkken her paketin yalnız başlık bilgisi, sınırlı bir kuyrukla ayrı bir sürece kopyalanır. Kuyruk dolarsa **gösterim** kayıp verir ve bunu sayar; yakalama beklemez.

- Açık gösterimi yalnız onu başlatan yönetici oturumu görür. Tablet, analist, uzaktan erişim ve ikinci yönetici oturumu puan alamaz; yetki her istekte yeniden sorulur.
- Süre dolunca, izleme veya oturum bitince, ağ değişince, modelin izni bitince, bellek azalınca, süreç hata verince ya da uygulama kapanınca kapanır. Değerler silinir, kendiliğinden yeniden açılmaz.
- Gösterimi durdurmak izlemeyi durdurmaz.
- Ham trafik, puan ve ölçüm diske yazılmaz. Adres, MAC ve site adı ekrana çıkmaz.
- Sürücünün paket kaybı oturum bitmeden öğrenilemez. Ekran o sırada sıfır değil, "Şu an ölçülemiyor" yazar.

| Ne? | Dosya |
|---|---|
| İzin listesi | `deploy/professional-live/ai_lesson_models.py` |
| Açma, kapatma, süre, oturum | `deploy/professional-live/ai_lesson.py` |
| Ayrı süreçte puanlama | `deploy/professional-live/ai_lesson_worker.py` |
| Ekran | `apps/web/src/components/ml/lesson.tsx`, `model-rows.tsx` |
| Kayıtlı analizde "Üçü birlikte" | `apps/web/src/components/ml/replay.tsx` |

## Hazır kayıtlarla ölçülenler

Bunların hepsi çevrimdışıdır, bu bilgisayarda yapıldı ve gerçek ağ performansını göstermez. İzin yalnız test sürecinin belleğinde vardı.

**Aynı puan mı?** Evet. Beş kayıtta, her model tek başına ve üçü birlikteyken her pencerenin zamanı, altı haneli puanı, eksik puanı ve işareti kayıtlı analizle aynı ([kanıt](../evidence/master-15/lesson-equal.json)).

**Kurallar etkileniyor mu?** Hayır. 34 girdide üç model açık ve kapalıyken kararlar aynı, önceki sürümle de aynı: 2.119 işaret, 207 uyarı, 0 fark ([kanıt](../evidence/master-15/lesson-parity.json)). Bu test paketleri gerçek hızdan çok daha hızlı verir. Bir girdide (`torii`) gösterimin kuyruğu doldu ve 23.127 gözlem atladı; kurallar o girdide de hiçbir şey kaybetmedi.

**Yükü ne?** Ofis kaydı, 55.487 paket, üç tekrar ([kanıt](../evidence/master-15/lesson-cost.json)):

| | Kapalı | Bir model (Isolation Forest) | Üç model |
|---|---|---|---|
| Yakalama tarafında paket başına süre | 92 µs | 97 µs | 107 µs |
| Bir pencerenin puanlanması, orta / en yavaş %5 | – | 0,17 / 0,33 ms | 0,61 / 1,35 ms |
| Ayrı sürecin işlemci süresi, 44 dakikalık kayıt için | – | 0,7–1,2 sn | 0,8–1,5 sn |
| Ayrı sürecin en yüksek belleği | – | 19 MB | 25 MB |
| Kuyrukta en çok bekleyen (sınır 50.000) | – | 1.688 | 2.111 |
| Atlanan gözlem / kaybolan paket | – / 0 | 0 / 0 | 0 / 0 |

Çok sayıda sahte adresli yoğun girdide (60.000 paket) bellek 129 MB'a, paket başına süre 171'den 226 µs'ye çıktı; kayıp yine 0. Kayıt 60 kat hızla oynatıldığında puan, pencereyi kapatan paketten sonra ortada 51 ms, en yavaş %5'te 102 ms içinde geldi. Canlıda buna geç kalan yanıtlar için beklenen 3 saniye eklenir.

Üç modeli açmak tek modelden belirgin biçimde pahalı değil, çünkü işin çoğu ölçümleri çıkarmak ve bu üçü için bir kez yapılıyor.

## Karıştırılmaması gereken sayılar

- **9/11:** Yalnız ilk kişisel adayın araştırma koşullarıdır. Üç genel modelle ilgisi yoktur.
- **%36,1:** İlk adayda en iyi üç ölçümün açıklayabildiği paydır. Sınır %40'tı, kaldı.
- **%66:** İkinci adayın aynı ölçüsüdür, ama daha önce görülmüş veridendir. Kabul sayılmaz.
- Bunların **hiçbiri saldırı yakalama oranı değildir.**
- **Bir saatlik gerçek ölçüm** kodda bir saattir. Bir izleme oturumu en çok 30 dakika sürer ve elle durdurulan oturum sayılmaz; bu yüzden pratikte üç oturum gerekir. **Ders provası bu ölçümün yerine geçmez.**
- Kişisel model ve kayıtlar **8 Ocak 2027 20.19'da** silinir. Bu süre değişmedi.

rc.13'te araştırma gösteriminin altı test koşulu "bu sürümde sınanmadı" görünür. Kanıt dosyası rc.12'ye bağlıdır ve yeniden üretilmedi, çünkü bu görev o yola dokunmuyor. O yolun kodu da değişmedi.

## Sizin yapacaklarınız

- Ders öncesi [prova](MASTER_15_REHEARSAL.md), isteğe bağlı, 10–15 dakika.
- Yukarıdaki tek ürün kararı.

[Testler ve paket](MASTER_15_TEST_REPORT.md)
