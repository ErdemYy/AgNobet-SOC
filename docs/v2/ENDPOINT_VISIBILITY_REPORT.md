# Uç Nokta Görünürlüğü (B11)

23 Aralık 2026 · LIVE-04A

## Bulgu

"256 cihaz" bir cihaz sayısı değildi. `capture.py` en çok 256 adres tutan bir tablo işletir; tablo dolunca en uzun süredir görülmeyen adres çıkar. Arayüz tablonun o anki doluluğunu "Gözlemlenen cihaz" diye gösteriyordu. Kayıtların çoğu internet adresiydi.

## Kavramlar ve kaynakları

| Kavram | Kaynak | Arayüzde |
|---|---|---|
| İzlenen bilgisayar | `devices.local` (bilgisayarın kendi adresleri) | "Bu bilgisayarın adresleri" |
| Yerel uç noktalar | `devices.peerByClass`: özel + bağlantı-yerel | "Yerel uç noktalar" |
| İnternet uç noktaları | `devices.peerByClass.public` | "İnternet uç noktaları" |
| Etkin bağlantılar | `connections.active` (süresi dolanlar kendiliğinden düşer) | Tablo doluysa "256+" |
| Tablo kapasitesi | `devices.capacity`, `limits.maxFlows` | Dolunca açıklama |
| Tablodan çıkan kayıt | `devices.evicted`, `connections.evicted` | Sensör ayrıntıları |
| Benzersiz toplam | `devices.unique` | Kayıt çıkmadıysa sayı, çıktıysa **"Bilinmiyor"** |

Çıkarılan bir adres geri dönebilir. Bu yüzden ilk çıkarmadan sonra gerçek toplam hesaplanamaz; "256+" yalnız alt sınırdır.

## Değişen metinler

- "Gözlemlenen cihaz", "Ağdaki cihazlar", "Ağ cihazları" → "Gözlemlenen uç nokta" (EN: "Observed endpoints").
- Panelde sabit açıklama: "Yalnız bu bilgisayarın trafiğinde görülen adresler. Bir adres bir cihaz demek değildir; ağdaki diğer cihazlar burada görünmeyebilir."
- Topoloji ve son oturum özeti de aynı kuralı kullanır.

Ağ taraması veya aktif keşif eklenmedi. Tablo sınırı değişmedi.

## Sınırlar

- Bir bilgisayarın birden çok adresi olabilir (IPv4, IPv6, geçici IPv6). Adres sayısı cihaz sayısına çevrilemez.
- Oturum başladıktan sonra alınan yeni bir yerel adres izlenmez; yakalama süzgeci başlangıçtaki adreslerle kurulur.
- LIVE-03'ün gerçek benzersiz uç nokta sayısı **bilinmiyor** ve sonradan hesaplanamaz.

Testler: `test_live04a.py`, `live-04a.test.ts`, `command-center-view.test.tsx`.
