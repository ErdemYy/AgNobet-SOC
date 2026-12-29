# AI-02 Hazırlık Değerlendirmesi

22 Aralık 2026. Kod entegrasyonu yapılmadı.

**Karar: Salt okunur gölge çalışmaya hazır değil.** Önce özellikler, sonra hız, sonra yeni ve temiz normal veri gerekiyor.

## Sorular

**Hangi model sürmeli?** Random Forest ve LightGBM, dar bir soru için: yavaş yatay tarama. Komuta trafiği için bugünkü hâlleriyle umut vermiyorlar.

**Hangi özellikler kararlı, hangileri bağımlı?** 18'i kararlı, 3'ü ağa bağımlı ([rapor](AI_01B_FEATURE_STABILITY_REPORT.md)).

**Hangi model V1'e ek bilgi veriyor?** Ağaç modelleri, yalnız yatay taramada. Komuta trafiğinde V1'in periyodik bağlantı kuralı modellerden çok daha fazlasını kapsıyor. İki sonuç ayrı tutulmalı, tek karara birleştirilmemeli.

**37 özellik yeterli mi?** Hayır. Eksikler:

| Eksik | Neden gerekli |
|---|---|
| Pencereler arası periyodiklik | Komuta trafiği tek 10 saniyede normal görünüyor |
| Aynı bağlantı noktasına farklı hedef sayısı | Yatay taramayı doğrudan tanımlar |
| Temiz olduğu bilinen döneme göre sapma | Enfekte cihazın kendi geçmişi kirli |
| Akış yaşı için üst sınır | Kayıt uzunluğuna bağlılığı kaldırır |

Yatay tarama için **basit bir kural** da denenmeli; modelden önce gelebilir.

**Darboğaz nerede?** Özellik çıkarımında, tek iş parçacığında:

| | Paket başına | Yaklaşık hız |
|---|---|---|
| Yalnız başlık okuma | 2,8 µs | – |
| Özellik çıkarımı (başlık dahil) | 20–25 µs | 39.000–49.000 paket/sn |
| V1 kuralları (başlık dahil) | 34–47 µs | 21.000–29.000 paket/sn |

En büyük tek kalem, Python adres nesnelerinin sözlüklerde tekrar tekrar özetlenmesi. Adresi bir kez tamsayıya çevirmek ilk denenecek iyileştirme. V1 ve özellik çıkarımı aynı süreçte çalışırsa süreler toplanır.

## Gölge çalışma için eksik koşullar

| Koşul | Durum |
|---|---|
| Farklı ağda genelleme | **Gösterilemedi** |
| Metrik kapısı (bağımsız etiket) | **NOT_MET** |
| Gerçek kullanıcı ağından normal referans | Yok |
| Canlı yakalamada özellik eşliği | Ölçülmedi |
| Sensör yanında CPU ve RAM yükü | Ölçülmedi |
| Yoğun trafikte hız | Yetersiz |
| Model çıktısının alarm yolundan ayrılığı | Tasarlanmadı |
| Kullanıcı onayı | Yok |

## Önerilen aşama: AI-02A, çevrimdışı

1. Özellik sözleşmesinin yeni sürümü: periyodiklik, hedef yayılımı, sınırlı akış yaşı. Eski sürüm korunur.
2. Adres dönüşümüyle hızlandırma; çıktının aynı kaldığı testle gösterilir.
3. Yatay tarama için basit bir araştırma kuralı ile modelin karşılaştırılması.
4. Yeni sürümle yeniden eğitim: **ayrı kullanıcı onayı ister.**
5. Ayrılan 21-1, 42-1 ve 7-1 senaryolarıyla bir kez, sonda deneme: **ayrı indirme onayı ister.**

Bu aşamada incelenen 7 senaryo artık görülmüş veridir ve bağımsız test olarak kullanılamaz. 21-1, Torii ile aynı aileden olduğu için zayıf bir testtir. Metrik kapısı için saldırgan tarafı kaydı olan veri hâlâ gerekir.
