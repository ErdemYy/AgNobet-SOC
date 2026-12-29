# AI-01B · Veri Denetimi

22 Aralık 2026. Kaynak: [IoT-23](https://www.stratosphereips.org/datasets-iot23), Stratosphere Laboratory. Kesin adres, boyut ve SHA-256 değerleri [dondurma kaydında](../evidence/ai-01b/freeze.json).

**Sonuç:** Kayıtlar 37 özellikle uyumlu ve etiketler paketlere eşlenebiliyor. Bağımsız kabul verisi olarak yeterli değil.

## Seçilen senaryolar

| Senaryo | Tür | İndirilen (kayıt + etiket) | Neden |
|---|---|---|---|
| 1-1 Hide and Seek | Zararlı | 294 MB | En uzun kayıt; yatay tarama |
| 3-1 Muhstik | Zararlı | 82 MB | Farklı alt ağ, IRC botu |
| 8-1 Hakai | Zararlı | 3,5 MB | Komuta trafiği ağırlıklı |
| 20-1 Torii | Zararlı | 4,5 MB | Az sayıda zararlı akış |
| 34-1 Mirai | Zararlı | 129 MB | Tarama, komuta ve sel bir arada |
| 4-1 Philips Hue | Normal | 0,4 MB | Gerçek, sessiz cihaz |
| 5-1 Amazon Echo | Normal | 382 MB | Gerçek, yüksek hacimli cihaz |

**Hiç açılmadan ayrılanlar:** 21-1 (Torii), 42-1 (Trojan), 7-1 (Somfy kilit). İndirilmediler. Diğer 13 senaryo boyut nedeniyle seçilmedi.

## Lisans

Veri seti sayfası ve ana README **CC BY 2.0** diyor. Bazı senaryo README'lerinde ise "Stratosphere Lab'den izin gerekir" cümlesi duruyor. Araştırma için kullanıldı ve yeniden dağıtılmadı. Yayın veya ticari kullanımdan önce yayıncıya sorulmalı. Bu not hukuki görüş değildir.

## Dosya bütünlüğü

| Dosya | Sonuç |
|---|---|
| Mirai kaydı | Yayıncının SHA-256 değeriyle **aynı** |
| Hue kaydı | **Farklı.** Paket sayısı (21.664), ilk ve son paket zamanı aynı; nedeni bilinmiyor |
| Diğer beş kayıt | Yayıncı kayıt özeti vermiyor; yalnız boyut denetlendi |
| Echo kaydı | Son paketi yarım; 398.312 tam paket okundu |

README'deki zararlı yazılım özetleri kayıt özeti olarak kullanılmadı.

## Etiketlerin eşlenmesi

Cihazın her paketi, uç noktaları ve zamanı ile etiketli bir akışa bağlandı. Pencere etiketi yalnız kendi paketlerinden gelir.

| Senaryo | Kullanılan pencere | Zararlı | Karışık | Zararlı işaretsiz | Normal |
|---|---|---|---|---|---|
| Hide and Seek | 40.272 | 38.761 | 1.511 | 0 | – |
| Muhstik | 12.815 | 12.788 | 27 | 0 | – |
| Hakai | 7.032 | 5.697 | 885 | 450 | – |
| Torii | 8.612 | 8.367 | 220 | 25 | – |
| Mirai | 4.877 | 4.025 | 43 | 809 | – |
| Hue | 3.777 | – | – | – | 3.777 |
| Echo | 881 | – | – | – | 881 |
| **Toplam** | **78.266** | **69.638** | **2.686** | **1.284** | **4.658** |

- **Zararlı:** Paketlerin en az yarısı zararlı akıştan. **Karışık:** Daha azı.
- **Zararlı işaretsiz:** Enfekte cihazda zararlı paket yok. Güvenilir "normal" sayılmadı.
- **Dışlanan:** 89 pencere (11 kısmi, 78 ısınma). Etiketi eşleşmediği için ayrılan pencere yok.
- **Eşleşmeyen paket:** Mirai'de 47.496, diğerlerinde toplam 343. 38.326'sı, bağlantı noktası taşımayan UDP parçalarıdır; kalan 9.170'i sel sırasındaki TCP paketleridir.
- **Etiket kuralının kusuru:** Bu UDP parçaları yüzünden zararlı payı yarının altına düşen 4 Mirai penceresi (3'ü sel) "karışık" sayıldı. Kural sonuçlardan sonra değiştirilmedi; etkisi 78.266 pencerede 4 penceredir.

## Etiket güvenilirliği

- **Bağımsız değil.** Etiket ve özellikler aynı paketlerden geliyor.
- **Eksik etiket var.** Mirai'nin zararlı dosya indirmeleri "Benign" işaretli.
- **Torii:** 8.367 pencere yalnız **16 akıştan** geliyor.
- **Sel çok az:** 7 pencere (karışık sayılan 3 pencereyle birlikte 10). Sel hakkında sonuç çıkarılamaz.
- Pencereler bağımsız gözlem değildir; gerçekte 5 zararlı kayıt ve 2 normal cihaz var.

## Sızıntı ve görünürlük

| Kontrol | Sonuç |
|---|---|
| Eğitim verisiyle ortak vektör | 0 |
| Etiket değişince model girdisi | Değişmiyor (test) |
| 128 bayt ile tam paket görünümü | 78.355 pencerenin tamamı aynı |
| İki yön de görünüyor | Bütün pencereler |
| Eksik özellik değeri | 250.965 / 2.895.842; hepsi gerekçeli, sıfırla doldurulmadı |

En sık gerekçeler: bağlantı denemesi yok, üçten az paket, önceki pencere yok.

**Cihaz kimliği:** Zararlı ve normal trafik farklı cihazlardan geliyor. Bir model saldırıyı değil cihaz türünü ayırt ediyor olabilir. Bu veriyle ayrılamaz.
