# UI-02B.1 Ekran Boyutu ve Erişilebilirlik Raporu

22 Aralık 2026 · Kaynak: UI-02B1 Windows paketi, çevrimdışı durumlar, Chromium

## Ölçüm

Sayfadaki öğeler tek tek ölçüldü: yatay taşma, panelden çıkan etiket, kesilen metin, 44 pikselden küçük dokunma hedefi (820 ve altı).

| | UI-02A | UI-02B.1 |
|---|---|---|
| Yatay taşma | 0 | **0** |
| Panelden çıkan grafik veya topoloji öğesi | 0 | **0** |
| Kesilen metin olan görüntü | 29 | **0** |
| Küçük dokunma hedefi olan görüntü | 24 | **0** |
| Tarayıcı hatası | 0 | **0** |

**Düzeltme (UI-02B.1-R):** Bu denetim, içinde başka öğe bulunan alanlardaki kesilmeyi görmüyordu. Gerçek koşuda canlı trafiğin "Kaynak → hedef" sütununda kesilen ad bulundu ([R2](UI_02B1_ACCEPTANCE_REPORT.md#bulgular)). "Kesilen metin 0" yalnız denetimin görebildiği öğeler için geçerlidir.

UI-02A'da G2 taşması bu denetimde çıkmadı; gerçek lab görüntüsünde görülmüştü. "0" değeri yalnız denenen durumlar içindir. Yeni sürümde denetim yan menüyü de kapsıyor; UI-02A sayıları yalnız sayfa içeriği içindir.

## Boyutlar

| Boyut | Sayfalar |
|---|---|
| 1920x1080, 1440x900, 820x1180, 390x844 | Ana durumların tümü |
| 1366x768, 1280x800, 1024x768, 360x800 | Komuta Merkezi, canlı trafik, izleme kapalı, son oturum, bağlantı kesintisi |
| 1440x900, 1280x800, 1024x768, 390x844 | İngilizce Komuta Merkezi |
| %125 ve %150 yakınlaştırma (1440x900) | Komuta Merkezi |

Yakınlaştırma, aynı pencerenin küçülen görünüm alanıyla (1152x720 ve 960x600) denendi; tarayıcının yakınlaştırma düğmesiyle değil. Diğer sayfaların genel taşma denetimi E2E testlerinde 375–1920 arasında yapılıyor.

## Klavye ve kontrast

- Topolojide uca Tab ile gidildi, odak çerçevesi göründü, Enter ayrıntıyı açtı.
- Grafikte ok tuşları ve dokunma tek saniyeyi okuyor; tablo görünümü var.
- Mobil menüde odak kilidi, Escape ve odağın geri dönmesi E2E'de geçti.
- Kontrast denetimindeki bütün metin çiftleri 4,5:1, çizgiler 3:1 üstünde.
- Tehdit kırmızısı tek başına kullanılmıyor; "alarm" yazısı eşlik ediyor.

## Denenmeyenler

Gerçek telefon ve tablet, Firefox ve Safari, ekran okuyucu.
