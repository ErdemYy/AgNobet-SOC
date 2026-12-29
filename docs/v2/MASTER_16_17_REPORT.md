# AğNöbet 2.0 · MASTER-16 ve MASTER-17 raporu

29 Aralık 2026 · Dal `integration/master-16-17` (yerel) · Aday paket `2.0.0-rc.15`

Başlangıç commit'i `20be7e1` (rc.14) · Paketin üretildiği commit `5ef81ba` · Bitiş commit'i bu belgeyi içeren son commit

## Kısa sonuç

- Bütün çalışmalar tek uygulamada ve yeni görünümde. Windows paketi ile tablet uygulaması hazır.
- **Gerçek ağda ve gerçek tablette denenmedi.** Bütün denemeler hazır veya kurgulanmış kayıtlarla yapıldı. Bu iki denemeyi siz başlatacaksınız.
- Sekiz kural hâlâ tek uyarı kaynağıdır. Modeller uyarı üretmez.

## On iki soru

### 1. 12B ve 15B tam birleşti mi?

Evet. MASTER-12, 12B, 13, 14, 14D, 15 ve 15B aynı dalda. Çakışmalar dosya dosya çözüldü. Pakette 12B'nin dört, 15B'nin üç sunucu modülü ayrıca arandı ve bulundu; rc.14'te olan hiçbir sunucu dosyası eksilmedi.

### 2. Hangi özellikler kullanılabilir?

| Bölüm | Kullanılabilir olan | Koşul |
|---|---|---|
| Ana ekran | Büyük düğme; trafik, uyarılar, son hareketler, cihazlar, yapay zekâ | – |
| Cihazlar | Liste, etkileşimli harita, cihaz hafızası, yeni cihaz bildirimi | Kimlik için izleme izni ve cihaz kaynağı açık olmalı |
| Canlı trafik | Hız grafiği, protokol payı, yerel ağ ve internet ayrımı, en çok konuşulan adresler | İzleme açıkken |
| Tehditler | Sekiz kuralın uyarıları, olaylar, sinyaller | – |
| Yapay zekâ | Üç modelle kayıtlı ve deneysel canlı analiz | Canlı puan 7 Ocak 2027 sonuna kadar; yalnız yönetici, yalnız bilgisayarda |
| Tablet | Aynı sayfalar, kendi uygulamasında | Tailscale; bir kez ekleme |

### 3. Farklı ağlarda cihaz tanıma nasıl çalışıyor?

Uygulama tarama yapmaz. Windows'un zaten bildiği cihazlardan ve bu bilgisayarın trafiğinden yararlanır. Modem markası fark etmez. Her ağın cihazları, adları ve notları ayrı tutulur; ağ değişince eskiler yeni ağa karışmaz.

Bağlı cihazların **toplam sayısı** yalnız modemden alınan güncel ve tam bir listeyle bilinir. Liste yoksa ekran "Bilinmiyor" yazar. Türü kanıtlanamayan cihazın türü boş kalır.

### 4. Üç modelli canlı analiz korundu mu?

Evet. Isolation Forest, LightGBM ve Autoencoder'ın izni, 7 Ocak sınırı, eşikleri ve hesap yolu değişmedi. "Modeller alarm üretmez" yazısı hep görünür. Puanlar yüzdeye çevrilmez. Analist hesabı puanları göremez.

### 5. Hangi ekranlar yenilendi?

- **Baştan düzenlenenler:** giriş, tanıtım, ana ekran, cihazlar ve harita, canlı trafik, yapay zekâ, uyarılar.
- **Aynı görünüme geçenler:** olaylar, sinyaller, genel durum, ağ kayıtları, yörünge haritası, veri kaynakları, model denemeleri, kayıtlı gösterim, kullanıcılar, işlem kayıtları, tablet bağlantısı.

Animasyonlar arka plandaki sayfada ve hareketi azalt ayarında durur. Yeni ağır bir bileşen eklenmedi.

### 6. Hangi sorunlar bulundu ve düzeltildi?

| Sorun | Şimdi |
|---|---|
| Saatler UTC yazıyordu, üç saat geri görünüyordu | Windows sürümünde bilgisayarın saati |
| Ana ekran panelleri 820 piksel genişlikte sıkışıyordu | Tablet düzeni düzeltildi |
| Özet şeridinin sütunu tablet ve telefonda kesiliyordu | Alt satıra geçiyor |
| Ana ekranın panel bağlantıları tablette 32 piksel yüksekti | 44 piksel; parmakla rahat basılır |
| Listelerde kural ve işlem kodları görünüyordu | Okunur ad; kod yalnız ayrıntıda |
| "Bilinen tehditler" sekmesi bu sürümde hep boştu | Menüden kalktı; sayfa duruyor |
| Tablet uygulamasının üretimi iki haneli sürüm adında (rc.10 ve sonrası) duruyordu | Numara düzeni değişti, eskisinin üstüne güncellenir |

**Hâlâ açık:** yoğun TCP 53 trafiğinde görülen uyarının (B14) doğru mu yanlış mı olduğu bilinmiyor. Arayüz bunu saklamaz; eşik değişmedi.

### 7. Tablet uygulaması hazır mı?

APK üretildi ve imzası doğrulandı. İmza rc.9 ile aynı olduğu için üstüne güncellenebilir. **Gerçek tablette denenmedi.** Tabletin yetkileri genişletilmedi.

### 8 ve 9. Paketler nerede?

`%USERPROFILE%\Documents\AgNobet-kits\MASTER-16-17\`

| Dosya | Yer |
|---|---|
| Açılış | `AGNOBETI_AC.cmd` |
| Windows ZIP, 108 MB | `2.0.0-rc.15\delivery\Agnobet-2.0.0-rc.15-Windows.zip` |
| Tablet APK | `tablet\AgNobet-Tablet-v2.0.0-rc.15.apk` |
| Önce ve sonra | `ONCE_SONRA.html` |
| Kısa kurulum notu | `KURULUM_NOTU.txt` |
| Seçilmiş ekranlar | `ekranlar\` |
| Özetler | `SHA256SUMS.txt` |

ZIP'in SHA-256 özeti: `8a340d27f606159df32e606d4dbde813342ac79e1e99053479faa6a2ced606ba`

3.638 dosyanın hepsi paketteki listeyle aynı. Model dosyası, kişisel kayıt, parola veya özel adres bulunmadı. rc.12, rc.13 ve rc.14 paketleri değişmedi.

### 10. Hangi testler geçti, hangileri çalıştırılmadı?

Hepsi hazır veya kurgulanmış trafikle yapıldı.

| Denetim | Sonuç |
|---|---|
| Web bileşen testleri, tamamı | 1.335 geçti |
| Tür ve yazım denetimi, üretim derlemesi | 0 hata |
| Tarayıcı, Windows sürümü (giriş, gezinme, cihazlar, izinler, üç model) | 63 / 63; dokunma düzeltmesinden önce, o düzeltme yalnız stil dosyasındaydı |
| Değişen sunucu bölümleri, yetki ve gizlilik yolları dahil | 425 geçti, 3 atlandı |
| Yapay zekâ izni ve çalışma yolu, tablet uygulaması | 110 geçti |
| Sekiz kural, 34 kayıtlı girdi | 0 fark: 2.119 işaret, 207 uyarı ([kanıt](../evidence/master-16-17/lesson-parity.json)) |
| Paket: açma, giriş, kurallar, yeniden başlatma, kapatma | Geçti |
| Paket: giriş ekranları, dokunma alanları, üç modelle canlı ekran | Geçti |
| Geri dönüş: rc.15'in yazdığı profili rc.14 açıyor mu? | Evet; cihaz hafızası da bozulmadı, rc.15 sonra yine açtı |
| Ekran genişlikleri 390, 820, 1440 | Taşma yok |
| APK üretimi ve imzası | Geçti |

Tekrarlanan denemeler:

- Bir tarayıcı testi eski sayfa düzenini bekliyordu. "Son oturum" bilgisi artık başka panelde olduğu için test yeni yere bakıyor; aranan bilgi aynı.
- Bir tarayıcı testini uygulamanın bellek koruması durdurdu, çünkü bilgisayarda başka programlar çalışıyordu. Bellek açılınca o ve sırada bekleyen üç test çalıştırıldı, dördü de geçti.
- Dokunma denemesi gerçek bir kusur buldu (soru 6). Düzeltildikten sonra paket yeniden üretildi ve paket denemelerinin hepsi baştan yapıldı.

**Çalıştırılmadı:** gerçek ağ yakalaması, gerçek tablet, sunucu sürümünün 190 tarayıcı testi, Docker servisleri, Suricata ve Zeek, araştırma testlerinin tamamı, uzun dayanıklılık denemesi. Araştırma ve sunucu sürümünün testleri en son rc.14'te geçmişti.

### 11. Gerçek cihazlarda neyi denemelisiniz?

1. **Gerçek ağ, yaklaşık 17 dakika:** [adımlar](MASTER_15B_PROVA.md). Üç modelin gerçek ağdaki puanı, gecikmesi ve paket kaybı ancak böyle ölçülür.
2. **Cihazlar:** evde ve başka bir ağda (örneğin telefon paylaşımı) sayfayı açın. İki ağın cihazları karışmamalı.
3. **Tablet:** APK'yı eskisinin üstüne kurun, bağlanın, ekranı çevirin, bilgisayarı kapatıp açın. Kendiliğinden yeniden bağlanmalı.

### 12. MASTER-FINAL'e ne kaldı?

- Bu üç denemenin sonucu ve çıkarsa düzeltmeler.
- Masaüstü kısayolunun yeni sürüme geçmesi; hâlâ rc.6'yı açıyor.
- Sunum provası.
- Yayın ve `main` birleştirmesi, siz isterseniz.
