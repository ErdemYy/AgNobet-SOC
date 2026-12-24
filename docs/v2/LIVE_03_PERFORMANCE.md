# LIVE-03 · Performans

Uygulamanın tüm süreçleri, saniyede yaklaşık iki örnek, 569 örnek. Ölçüm aracı ayrı sayıldı.

| Ölçüm | Değer |
|---|---|
| CPU, tek çekirdek: ortalama / ortanca / tepe | %31,2 / %11,9 / %216,7 |
| CPU, tüm bilgisayar (16 mantıksal çekirdek): ortalama / tepe | %1,95 / %13,5 |
| RAM, ortalama / tepe | 198 / 356 MiB |
| RAM, ilk ve son 30 saniye | 188 → 197 MiB |
| Arayüz güncelleme gecikmesi, ortanca / %95 / en uzun | 14 / 20 / 27 ms (91 örnek) |
| Sayfaların veri yenilemesi | 2 saniyede bir |
| Durdurma: metin / sunucu (en geç) / onay metni | 31 / 152 / 79 ms |
| Açılış | 1,9 sn |
| Kapanma yanıtından sürecin bitişine | 0,07 sn |
| Profil boyutu | 34 KB |

- **Bellek artışı:** 9 MiB. Sürekli büyüme görülmedi, ama 5 dakika sızıntıyı dışlamaya yetmez.
- **Disk:** Boş alan oturum sırasında en çok 181 MiB azaldı. Bu tüm bilgisayarın değeridir, ürüne bağlanamaz.
- **Sunucu süresi** aralıklı okumayla görüldüğü için üst sınırdır; onay metni daha erken, 79 ms'de geldi.
- **Ölçüm aracı:** ortalama %12,2 CPU, en çok 982 MiB RAM.
- **Boş RAM** en düşük 4,63 GiB. Başlangıçta 6 GiB koşulu sağlanmıştı.

## LIVE-01R2 ile karşılaştırma

| | LIVE-01R2 | LIVE-03 |
|---|---:|---:|
| Süre | 30,1 sn | 295,4 sn |
| Paket | 7.379 | 207.898 |
| Paket/sn, ortalama / tepe | 245 / 986 | 704 / 5.458 |
| CPU, tüm bilgisayar: ortalama / tepe | %0,60 / %2,51 | %1,95 / %13,5 |
| Ortalama CPU, saniyede 1.000 paket başına | %2,4 | %2,8 |
| RAM, ortalama / tepe | 146 / 149 MiB | 198 / 356 MiB |

Ortalama yük 2,9 kat, CPU 3,3 kat arttı; artış büyük ölçüde trafikle açıklanır. RAM farkının nedeni ayrılamadı: sürüm, süre ve yük aynı anda değişti. Kesin karşılaştırma eşit trafik ister.
