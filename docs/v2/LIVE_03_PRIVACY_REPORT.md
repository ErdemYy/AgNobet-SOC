# LIVE-03 · Gizlilik

**Sonuç: PASS.** Yalnız onaylanan kapsam gözlendi; geriye anonim kanıt kaldı.

| Konu | Doğrulama |
|---|---|
| Kapsam | Yalnız seçilen Wi-Fi; filtre bu bilgisayarın adresleriyle sınırlı, karışık (promiscuous) mod kapalı |
| Başka cihazlar | Trafikleri istenmedi. Telefonun kendi trafiği bu yöntemle görünmez |
| Paket içeriği | Paket başına en çok 128 bayt başlık, yalnız bellekte işlendi; içerik saklanmadı |
| Ham PCAP | Oturumdan sonra profilde 0 dosya |
| Adresler | API ve arayüzde maskeli kodlar |
| Profil içeriği | Silmeden önce tarandı: gerçek IP, MAC, alan adı, ağ adı veya bilgisayar adı yok |
| Yetki | Tek kullanımlık izin tükendi, etkin yetki 0, fiziksel ayar kapalı |
| Güvenlik ayarları | Değişmedi; güvenlik duvarında 575 kural |

## Saklama

Ürünün otomatik silme özelliği yok. Bu, başlatmadan önce bildirildi; `live03-profile` gözlemden sonra elle silindi (10 dosya: hesaplar, izinler, alarm, günlük, anahtarlar). Maskeleme anahtarı da silindiği için görüntülerdeki kodlar yeniden üretilemez.

Silme olağan dosya silmesidir; diskten kurtarılamayacağı iddia edilmez.

## Görüntüler

Ölçüm aracı, sayfasında gerçek adres, MAC, alan adı, ağ adı veya kullanıcı adı bulunan görüntüyü kaydetmez; hiçbir görüntü bu nedenle reddedilmedi. Seçilen 15 görüntü ayrıca gözle incelendi.

Kalan bilgi: alarm kaydı ve metrikler, bu bilgisayarın yerel bir uca yoğun TCP 53 trafiği gönderdiğini söyler. Alan adı veya sorgu içermez.
