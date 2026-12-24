# AI-02A Performans Raporu

22 Aralık 2026. Yalnız araştırma kodu. Kanıt: `docs/evidence/ai-02a/benchmark.json`, `benchmark-long.json`, `parity.json`.

**Bu sayılar canlı yakalama kapasitesi değildir.** Kayıtlar önceden belleğe alındı; tek süreç, tek iş parçacığı ölçüldü.

## Nerede zaman harcanıyordu?

1. Her pakette adres nesnesi üretmek ve bunları sözlüklerde tekrar tekrar özetlemek (en büyük kalem).
2. Aynı paket için birçok ayrı kümeye ve sayaca yazmak.
3. Her pakette akış tablosunu temizlemeye bakmak.
4. Pencere kapanışında sıralama ve entropi (pencere başına 0,15–0,3 ms).

**Yeni yöntem:** Başlık tek seferde okunuyor, adres bayt olarak kalıyor. Her akışın tek kaydı var; toplamlar pencere kapanırken alınıyor. Alışılmadık paketler (parçalı, IPv6, VLAN, seçenekli) sensörün kendi çözücüsüne gidiyor. Pencereyi eski kod kapatıyor. Hiçbir paket veya özellik atlanmıyor.

## Eşlik

- 19 kaydın tamamı, 45 milyondan fazla paket ve **90.863 pencere**: eski vektörlerin hepsi birebir aynı.
- Rastgele üretilen paketlerle ve küçültülmüş tablo sınırlarıyla da aynı.
- Geliştirme sırasında eşlik denetimi birkaç hata yakaladı; hepsi düzeltildi.

## Hız: eski ve yeni

Her kayıttan en çok 200.000 paket, 3 tekrar, ortanca. **Yeni kod v2 özelliklerini de hesaplıyor, eski kod hesaplamıyor.**

| Kayıt | Eski paket/sn | Yeni paket/sn | Kat | Yeni pencere/sn |
|---|---|---|---|---|
| LOIC seli | 27.980 | 362.939 | 13,0 | 1,8 |
| Echo (yoğun akış) | 26.973 | 358.433 | 13,3 | 17,9 |
| HOIC seli | 24.556 | 126.831 | 5,2 | 3,8 |
| Sakin sunucu | 28.857 | 94.284 | 3,3 | 1.392 |
| Mirai | 27.625 | 75.333 | 2,7 | 1.461 |
| Muhstik | 22.296 | 52.458 | 2,4 | 1.357 |
| Hide and Seek | 23.229 | 52.122 | 2,2 | 984 |
| Yapay: 200.000 yeni akış | 20.402 | 28.182 | 1,4 | 0,1 |

Ölçüm sırasında dört süreç birlikte çalıştı. Bu yüzden mutlak sayılar AI-01B'dekinden (39.000–49.000) düşük; eski ve yeni aynı koşuldaydı, geçerli olan oran. Tek başına kısa denemelerde Hide and Seek 77.000, Echo 784.000 paket/sn verdi.

**100.000 paket/sn hedefi:** Az akışlı sellerde aşıldı. Taramada ve çok sayıda yeni akışta **aşılamadı**.

## İşlem süresi ve işlemci

256 paketlik gruplarda paket başına süre, µs:

| Kayıt | Eski p50 / p95 / p99 | Yeni p50 / p95 / p99 |
|---|---|---|
| LOIC | 37,7 / 38,3 / 38,6 | 2,3 / 2,5 / 15,3 |
| HOIC | 40,1 / 43,4 / 50,2 | 5,6 / 8,2 / 59,9 |
| Hide and Seek | 39,3 / 47,0 / 48,0 | 18,1 / 28,1 / 28,7 |
| Muhstik | 44,3 / 68,0 / 78,3 | 13,8 / 47,9 / 71,5 |
| Yapay akışlar | 43,6 / 46,9 / 199,8 | 13,4 / 18,5 / 250,3 |

İşlemci: bir çekirdeğin %98–100'ü. Paket başına işlemci süresi LOIC'te 35,6 µs'den 2,7 µs'ye, Hide and Seek'te 42,9'dan 19,2'ye indi.

**Kötüleşen yer: en uzun duraklama.** İş toplu yapıldığı için en yavaş grup uzadı: HOIC'te yaklaşık 29 ms'den 90 ms'ye, tablo dolunca 0,2 sn'den 0,8 sn'ye. Canlı kullanımdan önce paket tamponunun bunu karşıladığı ölçülmeli.

## Bellek

| | Eski | Yeni |
|---|---|---|
| Hide and Seek'in tamamı (1,69 milyon paket), ortalama ek | 20 MiB | 35 MiB |
| Aynı kayıt, tepe ek | 22 MiB | 38 MiB |
| Akış tablosu dolu, tepe ek | 147 MiB | **381 MiB** |

- Uzun kayıtta bellek ilk 450.000 paketten sonra düz kalıyor; sürekli büyüme yok.
- Yeni kod daha çok bellek kullanıyor. Bir bölümü 10 dakikalık hedef belleğinden, bir bölümü akış başına daha büyük kayıttan geliyor.
- Sınırlar: 120.000 akış, 200.000 pencere kaydı, 65.536 hedef, 4.096 düzenli hedef. Dolunca değer "eksik" yazılır, küçük gösterilmez.

## Tekrarlanabilirlik

Her tekrar aynı sonucu verdi; eski ve yeni çıktının özeti sekiz kayıtta da aynı.

## Kalan darboğaz

Üründeki V1 kuralları paket başına 34–49 µs harcıyor (AI-01B ölçümü). Canlıda sınırı artık özellik çıkarımı değil, V1 belirler. Aynı yöntem V1'e de uygulanabilir; bu ürün değişikliğidir ve onay ister.
