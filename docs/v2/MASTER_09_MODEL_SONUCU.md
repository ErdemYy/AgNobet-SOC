# MASTER-09 · İkinci model denemesinin sonucu

25 Aralık 2026. Plan: [`MASTER_09_DENEY_PLANI.md`](MASTER_09_DENEY_PLANI.md), sonuç dosyası: [`deviation-results.json`](../evidence/master-09/deviation-results.json).

## Karar

**Model kabul edilmedi** (`NO_ADDED_VALUE`). Yedi koşulun altısı tuttu, K5 tutmadı: temiz 12 yarım saatin 2'sinde de "fark edildi" çıktı; sınıra göre en çok 1 olabilirdi. Deney bir kez çalıştırıldı, sınır sonradan değiştirilmedi. Üründe onaylı model yok, canlı izleme aynı.

| Koşul | Sonuç | Tuttu mu |
|---|---|---|
| K1 · en az 6 bilgisayar | 6 | Evet |
| K2 · işaretlenen pay | ortanca %0,94, en kötü %3,27, saatte 0,57 olay | Evet |
| K3 · kararlılık | en düşük uyum 0,95 | Evet |
| K4 · basit modelden iyi sıralama | 6 bilgisayarın 4'ünde, ortanca kazanç 0,046 | Evet |
| K5 · temiz yarım saatlerde susma | 12'de 2 (%16,7; sınır %10) | **Hayır** |
| K6 · kuralların sustuğu yerde fark etme | hide_and_seek ve mirai ilk yarım saat, 12/12 | Evet |
| K7 · basit modelden çok fark etme | 101'e 82 (120 durumda) | Evet |

İlk denemede aynı model yük sınırında kalmıştı (ortanca %2,51, en kötü %15,72; 11 bilgisayar). O sorun bu altı bilgisayarda çözüldü.

## Zararlı yazılım bindirilen 120 durum

| Trafik | V1 kuralları | Basit model | Isolation Forest | Sekiz kısa oturumla eğitilen |
|---|---|---|---|---|
| Temiz (kontrol) | 0/12 | 1/12 | 2/12 | 2/12 |
| hakai, ilk yarım saat | 12/12 | 10/12 | 11/12 | 12/12 |
| hakai, 6 saat sonra | 12/12 | 9/12 | 11/12 | 11/12 |
| hide_and_seek, ilk yarım saat | **0/12** | 10/12 | **12/12** | 12/12 |
| hide_and_seek, 6 saat sonra | 12/12 | 10/12 | 12/12 | 12/12 |
| mirai, ilk yarım saat | **0/12** | 10/12 | **12/12** | 12/12 |
| mirai, 6 saat sonra | 12/12 | 8/12 | 12/12 | 10/12 |
| muhstik, ilk yarım saat | 12/12 | 10/12 | 12/12 | 12/12 |
| muhstik, 6 saat sonra | 12/12 | 10/12 | 12/12 | 12/12 |
| torii, ilk yarım saat | 0/12 | 5/12 | 6/12 | 4/12 |
| torii, 6 saat sonra | 0/12 | 0/12 | 1/12 | 0/12 |

- Kuralların sustuğu 48 durumun 31'inde model işaret verdi. Modelin kaçırıp kuralın yakaladığı 2 durum var; 17 durumu ikisi de kaçırdı, çoğu torii.
- Bu sayılar yakalama oranı değildir. Karışımlar yapaydır; doğal saldırı sıklığı bilinmez.
- V1 için "fark etme", temiz kontrole göre fazladan alarm demektir.

## K5'i bozan iki durum (sonradan incelendi, kararı değiştirmez)

Kontrolü gürültülü olan iki parça çıkarılınca model kalan 100 durumun 82'sini, basit model 66'sını işaretliyor. Yani fark etmeler yalnız gürültüden gelmiyor.

- **H, 14:39–14:58:** 10 pencere. Basit model de aynı yarım saatte 14 pencere işaretledi.
- **J, 11:58–11:59:** 4 pencere, yaklaşık yarım dakika süren yoğun bağlantı.

K5 benim planımda K2'den daha sıkıydı: K2 saatte 2 olaya izin verirken K5 yarım saatlerin en çok %10'unda olay kabul ediyordu. Bunu sonuçtan önce görmeliydim. Yine de sınır, sonuç görüldükten sonra gevşetilmez.

## Kısa oturumlardan öğrenmek (ikincil ölçüm)

Model, bütün gün yerine güne yayılmış sekiz yarım saatle eğitildiğinde neredeyse aynı sonucu verdi: işaretlenen pay ortanca %0,96, en kötü %2,99; 120 durumun 97'si. Bu, kesintisiz 3,5 saatlik kayıt şartının kalkabileceğini gösterir. İlk puan da 10 dakika yerine yaklaşık 1 dakikada gelir. İkisi de üründe **yok**; yalnız araştırma kodunda ölçüldü.

## Bilinen sınırlar

- 11 bilgisayarın tamamı artık kullanıldı. Aynı veride üçüncü bir ayar, sonucu ezberlemek olur; dürüst bir sonraki deneme yeni kayıt ister.
- Yöntem seçilirken bakılan iki bilgisayarda (C, G) yayıncının cuma günkü bot saati hiç işaretlenmedi. Model her saldırıyı görmez.
- Zararlı yazılım küçük Linux cihazlarından gelir ve ofis trafiğine sonradan bindirilmiştir. Kayıtlar 2017–2018 tarihlidir.
- Girdi sırası, eşik ve bir dakikalık ortalama ürünün model okuyucusunda yoktur; model geçseydi eklenmesi gerekirdi.

## Yeniden üretmek

```powershell
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_mix prepare
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_mix windows BDFHJK
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_mix rules BDFHJK
```

Koşan kod `4b6fc75` commit'indedir; `deviation2.py` sonradan yalnız biçimlendirildi. `deviation2 confirm` sonucu olan bir deneyi ikinci kez çalıştırmaz. Karar, saklanan sayılardan testte yeniden hesaplanır.
