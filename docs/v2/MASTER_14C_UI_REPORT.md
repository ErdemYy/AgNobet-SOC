# MASTER-14C · Yapay zekâ ekranı

27 Aralık 2026. Windows uygulamasında **Yapay zekâ** sayfası (`/ml`). Akış tasarım dili korundu; hiçbir sayfa veya işlev kaldırılmadı.

## Ne değişti?

Sayfanın ilk iki sekmesi artık **Canlı analiz** ve **Kayıtlı analiz**. Her ikisi de en üstte hangi trafiğe ait olduğunu söyler: "Canlı ağ · Uyarı üretmez" veya "Hazır kayıt · Şu anki trafiğiniz değil". Diğer sekmeler (Denenen modeller, Araştırma ölçümleri, Model kayıtları) aynı.

**Bugün göreceğiniz:** onaylı model olmadığı için "Canlı yapay zekâ analizi kapalı", nedeni ve kayıtlı analize giden bağlantı. **Grafik, puan veya örnek sayı yok.**

## İstenen bilgiler

| İstenen | Nerede |
|---|---|
| Aktif model veya neden kapalı | Başlık ve "Neden kapalı?" bölümü |
| Modelin adı, çalışma durumu | Bilgi satırı |
| Analiz edilen aralık, son analiz, pencere sayısı, gecikme | Bilgi satırı |
| Anormallik puanı | Bilgi satırı, sınırıyla birlikte; "olasılık veya yüzde değildir" |
| Zaman içindeki değişim | Grafik: puan, sınır, modelin ve kuralların işaret şeritleri. Eksik ölçüm boşluktur, sıfır çizilmez. Tablo görünümü var |
| Kurallarla karşılaştırma | Üç sayı: ikisi de, yalnız model, yalnız kurallar |
| Katkıda bulunan ölçümler | "Son bir dakikada ölçülen farklar": cümle, ölçülen ve olağan değer, puandaki payı |
| Kayıtlı / canlı ayrımı | İki ayrı sekme ve kaynak satırı |
| Teknik ayrıntı | Kapalı bölümde: işlemci, bellek, hesap süresi, kuyruk |

## Dürüstlük kuralları

- Cümle yalnız ölçülmüş ve yeterince büyük bir fark varsa yazılır. Yoksa ekran bunu söyler.
- "İşaretlendi" sonucunun yanında her zaman "Bu, saldırı olduğu anlamına gelmez" yazar; işaretlenmeyende "güvenli olduğu anlamına gelmez".
- Kuralların uyarıları okunamadıysa sıfır yazılmaz, okunamadığı yazılır.
- Model kimliği, kod veya İngilizce teknik ad gösterilmez.

## Araştırma gösterimi

Canlı analizde yeni bir bölüm var: 11 koşulun durumu, neden kapalı olduğu ve hepsi tamamsa süre seçimiyle açma. Açıkken "Araştırma modu · Alarm değildir · kalan süre" bandı ve **Durdur** düğmesi sayfada kalır. Ayrıntı: [süreli araştırma izni](MASTER_14C_ARASTIRMA_IZNI.md). Beş durumu 1.280 ve 390 pikselde çizilip incelendi; yana kayma yok, telefonda düğmeler en az 44 piksel. Uygulamanın içinde henüz denenmedi.

## Denetim

- Arayüz testleri gerçek bir çevrimdışı koşunun çıktısını kullanır (`docs/evidence/master-14/live-view.json`: herkese açık bir kayıt, adres içermez).
- Türkçe ve İngilizce metinler aynı başlıklara sahip; ikisi de testle denetlenir.
- İşaretli, bitmiş ve kapalı durumlar 1.280 ve 390 piksel genişlikte çizilip gözle incelendi; yana kayma yok. Düzeltilenler: sınır yazısının çizginin üstüne binmesi, aynı bilginin iki kez görünmesi, uzun oturumda saat etiketlerinin sıkışması.
- Çizimler hazır derlemenin stilleriyle, uygulama açılmadan yapıldı. Kayıt bitince uygulamanın içinde de bakıldı: Windows tarayıcı testlerinin 47'si de geçti ve rc.11 paketinde bant, durdurma, süre dolması ve model hatası 1.440, 820 ve 390 piksel genişlikte incelendi. Orada bulunan tek görsel sorun, dar ekranda bandın gereğinden yüksek olmasıydı; düzeltildi. Sonuçlar: [nihai rapor](MASTER-14_FINAL_REPORT.md).
