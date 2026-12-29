# MASTER-11 · Tablet bağlantısı

Kullanıcının isteği (25 Aralık 2026): köprü açmakla uğraşmamak, tablette bir uygulama olması, bilgisayarda AğNöbet açılınca tablette simgeye basmanın yetmesi, tabletin işlem de yapabilmesi ve eski Wi-Fi köprüsünün tamamen kalkması.

## Karar

| | Eski köprü (rc.8'e kadar) | Yeni bağlantı (rc.9) |
|---|---|---|
| Ağ | Aynı Wi-Fi, Windows'ta "Özel" | Kullanıcının kendi Tailscale ağı |
| Açılış | Her açılışta elle | Tablet ekliyse AğNöbet ile birlikte kendiliğinden |
| Kurulum | Adres + sertifika kodu + 8 hane | Tek kod, 16 hane |
| Giriş | Her açılışta parola | Parola yok; tabletin kendi oturumu |
| Yetki | Yalnız izler | Ekleyen yönetici adına işlem yapar |

Kullanıcının kabul ettiği bedel: kilidi açık tableti eline alan kişi yönetici işlemi yapabilir. Karşılığı: tablette ekran kilidi, bilgisayarda tek düğmeyle kaldırma.

## Kim, ne zaman bağlanabilir?

1. **Tablet eklenmediyse** hiçbir şey dinlemez ve Tailscale'e soru bile sorulmaz.
2. Eklendiyse yalnız bilgisayarın Tailscale IPv4 adresi, port 47643. Tailscale kapanınca kapanır, açılınca açılır.
3. Gelen cihaz için `tailscale whois` aynı kullanıcıyı söylemezse 403 `not_your_device`. Cevap alınamazsa da reddedilir.
4. Cihaz çerezi yoksa veya tablet kaldırıldıysa 401 `tablet_not_paired`. Diskte yalnız çerezin SHA-256 özeti durur. 90 gün kullanılmayan tablet düşer, en çok üç tablet tutulur.
5. TLS sertifikası bilgisayarda üretilir. Uygulama eklenirken gördüğü sertifikayı sabitler ve bunu yalnız tablet VPN üzerindeyken yapar; Tailscale adresin arkasındaki cihazı zaten kanıtlar.

**Kod (16 hane):** adresin 100.64.0.0'dan uzaklığı (7), rastgele sayı (8), Luhn denetimi (1). 10 dakika, 5 deneme, tek kullanım. Tablete yazılan yanlış hane gönderilmeden yakalanır.

**Oturum:** `server.py` tablet için ayrı bir oturum açar. Belirteci tablete hiç gitmez; bağlantı katmanı isteğe ekler. CSRF, Origin, rol, izin ve denetim kaydı kuralları aynen geçerlidir; tabletten yapılan işlemler denetim kaydında `device: tablet` taşır.

**Bilgisayarda kalanlar** (403 `computer_only`): `/admin/users`, `/admin/tablet`, `/auth/login`, `/auth/logout`, `/windows/shutdown`. 64 KB üstü gövde, yani dosya yükleme de kabul edilmez.

**İzleme kimin?** Yakalama, onu başlatan oturumla yaşar. Önceden herhangi bir yönetici oturumunun bitmesi izlemeyi durduruyordu; tablet ve bilgisayar aynı hesapla yan yana çalıştığı için artık yalnız başlatan oturumun bitmesi durdurur (`owns_capture`). Başlatanı bilinmeyen yakalama eskisi gibi her çıkışta durur.

## Arayüz sözleşmesi

`GET /api/v1/admin/tablet` → `{state, tablets: [{id, pairedAt, lastSeen, online}], code: {digits, expiresInSeconds} | null}`. `state`: `none`, `opening`, `open`, `tailscale_missing`, `tailscale_off`, `port_in_use`. `digits` yalnız `add` cevabında bulunur.
`POST /api/v1/admin/tablet/add | cancel | remove`, gövde `{}`; engel varsa 409 ve kod.

## Denenenler ve denenmeyenler

26 Aralık 2026, kaynak `f77bb46`, bu bilgisayarda. Tailscale bu denemelerin hepsinde bir taklittir ve bağlantı yalnız bilgisayarın içinden (127.0.0.1) kurulur.

| Deneme | Sonuç |
|---|---|
| Windows sunucusu, bütün testler | 1.195 geçti, 19 atlandı |
| · bunun içinde tablet bağlantısı ve tablet uygulamasının bağlantı sınıfı | 50 + 3 geçti |
| Web birim testleri | 1.068 geçti |
| Windows tarayıcı testleri, paketteki arayüzün aynısında | 37 / 37 |
| Paket denemeleri (`link` yeni bağlantıdır) | 12 / 12 |
| Sunucu sürümünün tarayıcı testleri (geçici PostgreSQL ve Redis) | 190 / 190, tek koşuda |
| Araştırma ve model kodu | 729 geçti |

Sunucu testleri ilk koşuda, bilgisayar doluyken, dört yerde takıldı; dördü tek başına, sonra bütün testler sakin bilgisayarda baştan koşunca geçti. Paketin `link`, `entry` ve `restart` denemelerini de önce uygulamanın kaynak koruması durdurdu; koruma değiştirilmeden, bellek boşalınca geçtiler.

**Denenmedi:** Uygulama hiçbir Android cihazda çalıştırılmadı; bu bilgisayarda Android sanal cihazı yok. Bağlantı sınıfı (`Link.java`) gerçek bağlantı kodunun karşısında bilgisayarda denendi, ekranlar (`MainActivity.java`) yalnız derlendi. Gerçek Tailscale üzerinden bağlantı ve Windows Güvenlik Duvarı'nın davranışı da kullanıcının ilk denemesinde görülecek.
