# Arayüz denetimi · 2.0.0-rc.5

24 Aralık 2026 · Önceki belge: [UI-03](UI_03_AUDIT.md) · Teknik görsel test geçti. **Kişisel görsel kabul kullanıcıda; rc.4 ve rc.5 için verilmedi.** RC3 onayı yalnız RC3 içindir.

## Referanslardan alınan kararlar

Üç örneğin yalnız düzen ilkesi kullanıldı. Çizim, marka, yazı tipi ve kod alınmadı.

| Örnek | İlke | AğNöbet'te hangi işe | Sonuç |
|---|---|---|---|
| [Algorithmic Trading Dashboard](https://www.awwwards.com/inspiration/dashboard-layout-algorithmic-trading-dashboard) | Yoğun veri bölgelere ayrılır; ölçüler tek şeritte | Şu an ne oluyor? | Komuta Merkezi: grafik ve topoloji yan yana. Canlı trafik: altı ölçü tek şeritte |
| [AssetMetrix](https://www.awwwards.com/inspiration/dashboard-assetmetrix) | Büyük sayı, küçük etiket; grafik ile tablo birlikte | Ölçüme ne kadar güvenebilirim? | Telemetri, sensör ve yapay zekâ sayfalarında aynı ölçü şeridi; model karşılaştırması tek tabloda |
| [Factura](https://www.awwwards.com/inspiration/invoice-dashboard-with-payment-forecast-factura) | Liste ile ayrıntı arası kısa; sayılar sağa hizalı | Önce hangi uyarıya bakmalıyım? | Öncelikli inceleme tehdit listesinin yanında; incelenen satır listede işaretli |

## Ortak dil

- Koyu lacivert zemin, bir ton açık panel, turkuaz etkileşim. Kırmızı ve turuncu yalnız önem ve durum gösterir.
- Kart içinde kart, parlama, sahte sayaç ve sürekli animasyon yok. `prefers-reduced-motion` uygulanır.
- Yazı tipleri ve simgeler pakettedir; ekran denetiminde dış istek sayısı 0.
- Bütün açılır bölümler aynı oku, bütün tablo başlıkları aynı yazıyı kullanır.

## Rotalar

Her rota yönetici ve analist hesabıyla, 1440×900 ve 390×844 ölçülerinde açıldı ve görüntüsü incelendi.

| Rota | Kullanıcının işi | Bu sürümde | Analist |
|---|---|---|---|
| `/login` | Giriş | Korundu: UI-03'te yenilendi, kusur bulunmadı | Aynı |
| `/welcome` | İlk tanıtım | Korundu: dört adım, izleme başlatmaz | Kendi adımları |
| `/command-center` | Genel durum ve öncelik | Boş bant kalktı; grafik topolojiyle aynı boyda; son olaylar tam genişlikte | Trafik ve topoloji oturum açıkken görünür |
| `/live` | Trafiği okuma, izlemeyi yönetme | Ölçü şeridi, yön ayrımı, iki grafikte ortak zaman işareti, daha kısa sayfa | Uç nokta ayrıntısı ve başlatma yok |
| `/telemetry` | Kayıtlı gözlemler | Ortak açılır bölüm | Yalnız kendisine açık sensörler |
| `/orbital` | Kayıtlı ilişkiler | Telefonda dört dar sütun yerine 2 × 2 ölçü | Aynı |
| `/sensors`, `/sensors/[id]` | Kaynakların durumu | Ölçü şeridi, okunur tablo başlıkları | Yalnız okur |
| `/overview` | Eski genel bakış | Korundu; bağlantılar okunur boyda | Aynı |
| `/detections` | Tehdit sinyalleri, 13 sınıf | Boş zaman aralığı tek çizgi; metin içi bağlantı düzeldi | Aynı |
| `/incidents`, `/incidents/[id]` | Olay incelemesi | Korundu | İşlem yetkisi sunucuda denetlenir |
| `/intelligence` | Tehdit göstergeleri | Korundu: Windows'ta neden bulunmadığını söyler | Aynı |
| `/ml` | Yapay zekâ kararı | **Yeni:** "Canlı model neden yok?" | Gölge ayarını yalnız görür |
| `/model-lab` | Araştırma modelleri | Zaman biçimi ortaklaştı | Aynı |
| `/demo` | Kayıtlı senaryolar | Senaryo adları telefonda kırpılmıyor | Analiz başlatamaz |
| `/admin/users`, `/admin/audit`, `/admin/tablet` | Hesap, denetim, tablet | Korundu; tablo başlıkları ortak | Sunucu reddeder |
| 404, 500, yetkisiz, bağlantı yok | Geri dönüş | Korundu | Aynı |

## Grafik kaydı

| Grafik | Yanıtladığı soru | API alanı | Birim ve aralık | Eksik veri | Tablo |
|---|---|---|---|---|---|
| Paket hızı (`/live`, Komuta Merkezi) | Trafik ne zaman arttı? | `traffic.series[].packets` | paket/sn, son 120 sn | Ölçülmeyen saniye boş; ölçülen sessiz saniye 0; oturum öncesi ayrı | Var |
| Bayt / bit hızı (aynı yerler) | Ne kadar veri geçti? | `traffic.series[].bytes` | `/live` bayt/sn; Komuta Merkezi bit/sn (×8) | Aynı | Var |
| Gelen / giden | Yön dengesi nedir? | `traffic.direction` | Oturum toplamı, paket | Ölçülmediyse yazılmaz | Metin |
| Protokol dağılımı | Trafik neyden oluşuyor? | `protocols` | Oturum toplamı, paket ve pay | Oturum yoksa boş durum | Etiketli çubuk |
| Topoloji | Kim kiminle konuştu? | `pairs`, `devices` | Oturum toplamı | Tablo dolunca "toplam bilinmiyor" | Klavyeyle gezilen liste |
| Yörünge haritası | Kayıtlı ilişkiler neler? | `/visualization/observations` | Seçilen dönem | "Coğrafi değil" etiketi | Uç listesi |
| Önem dağılımı | Kaç kritik sinyal var? | `by_severity` | Sayı, seçili süzgeç | 0 ile yüklenemedi ayrı | Etiketli sayı |
| Model adayları | Neden model yok? | Kayıtlı kanıt dosyaları (testle bağlı) | Olay sayısı | İki ölçüm ayrı tabloda; doğruluk yazılmaz | Tablonun kendisi |

Başlıktaki sayı **son saniyenin** değeridir, ortalama değildir; yanında yazar.

## Düzeltilen kusurlar

| Kusur | Yer | Çözüm |
|---|---|---|
| Panellerin kenarlığı yoktu | `/ml` | Eksik renk değişkenleri tanımlandı |
| Grafik altında büyük boş bant | Komuta Merkezi | Yerleşim değişti |
| Ham adres (`/telemetry`) bağlantı metni | `/detections` | "Telemetriyi aç" |
| Ham ISO zamanı | `/model-lab` | Ortak tarih biçimi |
| 8 px yazı, dört dar sütun | `/orbital`, telefon | Ortak ölçü şeridi |
| "0 sinyal ·" sonunda boş ayraç | `/demo` | Boş önem yazılmaz |
| Kırpılan senaryo adları | `/demo`, telefon | Alt satıra geçer |
| Model reddinin nedeni arayüzde yoktu | `/ml` | Yeni panel |
| Eşleşen tablet eski genel bakış sayfasıyla açılıyordu | Tablet köprüsü, Android uygulaması | Komuta Merkezi ile açılır; eski v1.4.0 uygulaması da oraya yönlenir |
| Tablette çalışmayan düğmelerin nedeni yazmıyordu | Bütün sayfalar, yalnız tablet köprüsünde | "Tablet görünümü: salt okunur" notu |
| Eşleştirme sayfası ve Android uygulaması eski renklerdeydi | Tablet | 2.0 renkleri |
| Masaüstü simgesi eski mavi-mor renklerdeydi | Windows | Renkler güncel logodan okunur |

## Denetim sonuçları

Ölçümler [son test matrisindedir](TEST_MATRIX_FINAL.md). Tablet ve telefon sonuçları **tarayıcı emülasyonudur**; fiziksel cihazda denenmedi.
