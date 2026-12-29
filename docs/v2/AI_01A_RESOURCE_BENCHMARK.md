# AI-01A · Kaynak Ölçümü

22 Aralık 2026. Windows 11, 16 mantıksal işlemci. Her eğitim ayrı süreçte, sırayla, 4 iş parçacığıyla.

**Sonuç:** Bu ölçekte GPU veya ek bellek gerekmiyor. Darboğaz eğitim değil, paketlerin okunması.

## Eğitim ve çıkarım

Altı kattaki değer aralığı (2.518–6.369 pencere; denetimsiz ailelerde 1.931–3.523).

| Aile | Eğitim süresi | Süreç tepe RAM | Tek pencere | Toplu, pencere başına |
|---|---|---|---|---|
| İstatistiksel | 0,02–0,03 sn | 61 MiB | 0,007 ms | 7 µs |
| Isolation Forest | 1,9–2,1 sn | 180–182 MiB | 10–11 ms | 8–18 µs |
| Random Forest | 1,9–2,2 sn | 180–183 MiB | 9 ms | 5–14 µs |
| LightGBM | 1,7–1,8 sn | 177–181 MiB | 0,36 ms | 5–8 µs |

- Süre ve RAM artışının önemli bölümü kütüphanelerin ilk yüklenmesidir (yaklaşık 120 MiB).
- 24 kat eğitimi, ayar denemeleri, kontroller ve 8 son eğitim toplam 121 sn sürdü.
- Canlı sensörle birlikte yük **ölçülmedi**.

## Özellik çıkarımı

| Blok | Paket | Süre | Tepe RAM |
|---|---|---|---|
| LOIC-UDP (ilk 5 dakika) | 31.008.584 | 754 sn | 36 MiB |
| HOIC (bütün) | 10.837.997 | 332 sn | 50 MiB |
| Diğer 10 blok | 981.767 | blok başına 0,7–5,5 sn | 26–31 MiB |

Süreç başına yaklaşık 33.000–41.000 paket/sn. Yoğun bir selde (100.000 paket/sn) bu Python çıkarıcı **canlı hıza yetişemez**.

## Bütçe ve korumalar

| Kaynak | Başta | Sonda |
|---|---|---|
| Boş RAM | 7,33 GiB (en düşük 7,14) | 7,38 GiB |
| Boş disk | 24,31 GiB | 24,30 GiB |

- Araştırma klasörünün tamamı 4,6 MB. Sıkıştırılmış dosyalar diske açılmadı, veri indirilmedi, dosya silinmedi.
- Adım başlamadan 2 GiB RAM ve 20 GiB disk aranır. Çalışan eğitim bellek veya süre sınırını aşarsa yalnız o süreç durdurulur; test edildi, gerçek koşuda gerekmedi.
