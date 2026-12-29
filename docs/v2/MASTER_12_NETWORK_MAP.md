# MASTER-12 · Ağ haritası ve cihaz ekranı

27 Aralık 2026 · Akış tasarım dili (MASTER-08) korundu; renk değişmedi.

## İlk bakışta

| Soru | Ekrandaki yer |
|---|---|
| Hangi ağdayım? | "Ağım": kullanıcının verdiği ad, bağlantı türü, varsa VPN notu (12B) |
| Kaç cihaz görüyorum? | Ağ adının altındaki büyük cümle, toplamın bilinip bilinmediği, yeni ve tanımlanan cihaz sayısı |
| Hangisi benim cihazım? | "Bu bilgisayar" satırı ve haritanın ortası |
| Yeni cihaz var mı? | Üstteki bildirim, "Yeni" sayısı, menüdeki nokta, zil |
| Bakmam gereken bir şey var mı? | Tek satır ve ilgili cihazları süzen "Göster" |
| Bilgi ne kadar güncel? | Son okumanın saati; gecikirse uyarı çıkar, sayılar soluklaşır, hareket durur |

Kaynaklar, adresler ve bağlantılar açılır bölümlerdedir. Bilinmeyen kodlar ekrana ham yazılmaz.

## Haritanın kuralları

- **Çizgi**, yalnız bu bilgisayarla trafik görüldüyse çizilir. Trafik yoksa çizgi yoktur (önceki kesik çizgi kaldırıldı).
- **Parlama**, yalnız iki okuma arasında trafik arttıysa olur. Yön veya paket canlandırması yoktur, çünkü bu bilgi ölçülmüyor.
- Cihazların birbirine nasıl bağlandığı bilinmiyor; harita bunu altında yazar. Bir cihazın yeri anlam taşımaz.
- Durum yalnız renkle verilmez: dolu, boş, kesikli işaret ve ekran okuyucu metni birlikte kullanılır.
- Türü bilinmeyen cihaz soru işareti taşır; üreticiden çıkan tahmin simgeyi değiştirmez.

## Kullanım

| İş | Fare | Dokunma | Klavye |
|---|---|---|---|
| Yakınlaştır (1–3 kat) | Düğmeler, Ctrl + tekerlek | İki parmak, düğmeler | `+` `-` |
| Kaydır | Yakınken sürükle | Yakınken sürükle | Seçilen cihaz çerçeveye gelir |
| Ortala | Düğme | Düğme | `0` |
| Cihazlar arasında gez | – | – | Ok tuşları, Home, End |
| Ayrıntı | Tıkla: yan panel | Dokun: tam sayfa ayrıntı | Enter |

- Normal tekerlek sayfayı kaydırır; harita sayfayı tutmaz. Çizim çerçevesinden çıkamaz.
- Yakınlaşınca adlar büyümez, cihazların arası açılır.
- 18'den (telefonda 8'den) çok cihazda harita duruma göre gruplanır; grup sayfa sayfa gezilir, hiçbir cihaz saklı kalmaz.
- Arama ad, tür, not, durum ve kısa kimlikte çalışır. Süzgeç: yeni, tanıdıklarım, tanımadıklarım, bakılması gerekenler, trafiği görülenler, tür.
- Liste görünümü haritanın eksiksiz, sade karşılığıdır.
- Hareket düğmesi ve sistemin "hareketi azalt" ayarı bütün canlandırmaları durdurur.
- Yazılan ad veya not, tablet döndürülünce kaybolmaz.

## Dosyalar

`components/devices/`: `devices-view` (sayfa), `device-summary`, `device-map`, `device-detail`, `memory-panel`, `device-look`, `network-card`, `network-history`. Metinler `i18n/device-inventory.ts`, `i18n/device-network.ts` ve `i18n/akis.ts`; stil `app/akis.css`, "Devices" bölümü. Yeni paket eklenmedi.
