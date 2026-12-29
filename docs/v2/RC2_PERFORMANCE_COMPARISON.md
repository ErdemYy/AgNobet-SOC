# RC2 Performans Karşılaştırması

23 Aralık 2026 · **Ürün gerilemesi görülmedi.** rc.1 kabulünde ölçülen CPU artışı eşit koşulda yinelenmedi.

CPU değerleri tek çekirdeğin yüzdesidir.

## Laboratuvar oturumları

rc.1 değerleri 22 Aralık kabulündendir; rc.1 yeniden koşulmadı. A oturumu iki sürümde aynı adımları izledi. rc.2'nin B oturumunda ek telefon denetimleri vardı.

| Ölçüm | rc.1 A | rc.2 A | rc.1 B | rc.2 B |
|---|---|---|---|---|
| RAM, ortalama / tepe (MiB) | 183 / 317 | 181 / 307 | 178 / 311 | 172 / 305 |
| CPU, ortalama / tepe | 19,7 / 192 | 13,7 / 116 | 18,1 / 146 | 11,0 / 109 |
| CPU, trafik sürerken ortalama | 9,6 | 6,7 | 10,7 | 6,0 |
| Paket/sn, tamamlanan koşu | 12,4 | 12,8 | 12,8 | 12,6 |
| Arayüz gecikmesi, ortanca / %95 / en uzun (ms) | 20 / 38 / 47 | 14 / 21 / 28 | 19 / 35 / 55 | 15 / 30 / 47 |
| Üreticinin durması | – | – | 148 ms | 179 ms |

Arayüz gecikmesi sunucu ölçümünden ekrana çizime kadardır; 1 saniyelik yenileme aralığını içermez. Durdurma tek örnektir, 31 ms'lik fark yorumlanamaz. Oturumlar ayrı günlerde koştuğundan rc.2'nin düşük CPU'su iyileşme sayılmamalı.

## Eşit koşul denemesi

Aynı kurgulanmış kayıtlar, aynı iki açık sayfa, yakalama ve ekran görüntüsü yok. Her deneme 30 saniye, sıra değişmeli.

| Karşılaştırma | Önceki | Sonraki |
|---|---|---|
| UI-02B.1 → rc.1 | %3,0–3,6 (ortalama 3,3) | %2,1–3,2 (ortalama 2,6) |
| rc.1 → rc.2 | %3,1–3,5 (ortalama 3,3) | %3,4–3,9 (ortalama 3,6) |

- rc.1 aynı yöntemle iki turda ortalama 2,6 ve 3,3 verdi. Turlar arası oynama, sürümler arası farklar kadar büyük.
- rc.2'deki 0,3 puanlık fark sıklaşan durum isteklerinden gelebilir. Üç denemeyle kesinleşmez ve küçüktür.
- **rc.1 kabulündeki artış** (trafik sürerken %7'den %10'a) üründen kaynaklanıyor görünmüyor. O gözlem daha çok ekran görüntüsü almış, bir analist oturumu açmıştı. Kesin neden geriye dönük ayrılamaz.
- Bu deneme gerçek yakalamanın (dumpcap) maliyetini kapsamaz.

## Gözlem aracının payı (rc.2)

| | A | B |
|---|---|---|
| Sürücü ve tarayıcı CPU, ortalama | 18,1 | 16,9 |
| Trafikte, ekran görüntüsü alınırken / alınmazken | 43,4 / 13,0 | 46,8 / 15,6 |
| Ürün CPU, ekran görüntüsü alınırken / alınmazken | 5,2 / 7,0 | 10,2 / 5,1 |
| Sürücü ve tarayıcı RAM, tepe (MiB) | 814 | 997 |

Sürücü ürün tablolarına dahil değil. Ekran görüntüleri asıl olarak tarayıcıyı yükler; ürüne etkisi iki oturumda ters yönde çıktı, örnek sayısı az (7 ve 11).

## Açılış ve kapanış

Yakalama olmadan, sırayla üçer deneme:

| | rc.1 | rc.2 |
|---|---|---|
| Hazır olma (sn) | 1,78–1,94 | 1,78–1,90 |
| Kapanış (sn) | 0,54–0,56 | 0,55 |
| Boşta RAM (MiB) | 133–136 | 131–133 |

Laboratuvar oturumlarında rc.2 1,9 ve 1,8 saniyede açıldı, kapanış isteğinden sonra 0,1 saniyede çıktı.
