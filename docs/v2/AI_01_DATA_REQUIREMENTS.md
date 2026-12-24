# AI-01 · Veri Gereksinimleri

22 Aralık 2026. Dayanak: `agnobet-live-window-v1` ve [uyumluluk ölçümü](../evidence/ai-01/dataset-compatibility.json). Ölçüm etiket okumadı.

**Sonuç:** Eldeki veri geliştirme denemesine yeter, bağımsız kabul testine yetmez. Canlıya aday olacak bir model için yeni veri gerekir.

> **AI-01A, 22 Aralık 2026:** Yerel eğitim tamamlandı; aday veri setleri [INDEPENDENT_DATASET_RESEARCH.md](INDEPENDENT_DATASET_RESEARCH.md) içinde. [AI_01A_TRAINING_REPORT.md](AI_01A_TRAINING_REPORT.md)

## Yerel verinin uyumu

| Veri | Pencere (ısınma sonrası) | Uyum | Kullanım |
|---|---|---|---|
| CSE-CIC-IDS2018 normal cihaz | 2.841 | Tam; pencerelerin %15'inde okunamayan IP başlığı | Geliştirme |
| CSE-CIC-IDS2018 botnet, 3 cihaz | 2.480 / 3.084 / 3.069 | Tam | Geliştirme |
| CSE-CIC-IDS2018 DDoS, 2 kurban | 431 / 79 (ilk 400.000 paket) | Tam; daha çok pencere çıkarılabilir | Geliştirme |
| CTU-13 senaryo 12 | 31 (ilk 1,6 milyon paket) | Kısmi: çerçeveler 66 baytta kesik | Yardımcı |
| CTU-13 senaryo 6 | 1 (ilk 1,6 milyon paket) | Zayıf: TCP başlıkları eksik | Önerilmez |
| CICIDS2017 yerel kesitler | 0 | Çok kısa; taban çizgisi oluşmuyor | Kullanılamaz |
| UNSW-NB15 | – | **Uyumsuz:** paket yok, yalnız Zeek ve CSV | Kullanılamaz |

- Pencere sayısı bağımsız örnek sayısı değildir. 2018 kayıtları tek ağdandır; bağımsız grup sayısı düşüktür.
- 2018 etiketleri takvime dayanır. Bulaşmış cihazın her penceresi saldırı değildir.
- Eski modellerin özellikleri (`flow-v1`) bu şemaya dönüştürülemez.
- Bu kayıtlar önceki aşamalarda incelendi; kabul verisi olamaz.

## Eğitim için gerekenler

| Gerek | En az |
|---|---|
| Biçim | Paket kaydı (pcap/pcapng), en az 128 baytlık görünüm, iki yön |
| Süre | Cihaz başına kesintisiz; ilk 2 dakika ısınmaya gider |
| Birimler | Sınıf başına 30 bağımsız birim ve 2 bağımsız grup (arayüzün alt sınırı, yeterlilik garantisi değil) |
| Normal veri | Birden çok ağ ve gün; yoğun ama zararsız trafik dahil |
| Etiket | Saldırı tarafı günlüğünden zaman aralığı; takvim etiketi yetmez |
| Bölme | Ağ, gün ve cihaz grubuna göre; pencere düzeyinde rastgele bölme yok |
| Kabul verisi | Geliştirmede hiç açılmamış ayrı bir ağ |

**Kullanılamaz:** `final-2` kapsamındaki laboratuvar kayıtları. Model geliştirme ve eşik ayarı için ayrı veri gerekir.

## Kaynaklar

| Kaynak | İhtiyaç |
|---|---|
| Özellik çıkarımı | CPU, süreç başına yaklaşık 40.000 paket/sn; 100 milyon paket tek süreçte yaklaşık 42 dakika (hesap) |
| Eğitim | GPU gerekmez. Bu ölçekteki tablo verisi için CPU yeterli olmalı; **süre ve bellek ölçülmedi** |
| Bu makine | 16 mantıksal işlemci, yaklaşık 7 GiB boş RAM, 25 GiB boş disk |
| Disk | Sınırlayıcı kaynak. Büyük kayıtlar açılmadan akış hâlinde okunmalı |
| Yeni bağımlılık | Yok |

## Onay gerektiren sonraki adımlar

1. Yalnız geliştirme amaçlı ilk eğitim (yerel 2018 verisi). Sonuç ürün başarısı olarak sunulamaz.
2. Bağımsız veri: yayıncı, lisans ve boyut incelemesi, ardından ayrı indirme onayı.
3. Cihazdan normal trafik özelliği toplama: fiziksel yakalama ve gizlilik onayı gerektirir.
