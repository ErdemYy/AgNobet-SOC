# MASTER-12 · Cihaz envanteri ve cihaz hafızası

27 Aralık 2026 · Dal `master-12/device-inventory` · Sözleşmeler `agnobet.inventory.v1` (genişletildi), `agnobet.devices.v1` (yeni)

Bağlı belgeler: [MASTER-12B raporu](MASTER_12B_REPORT.md) · [ağ haritası](MASTER_12_NETWORK_MAP.md) · [tablet](MASTER_12_TABLET_REVIEW.md) · [test raporu](MASTER_12_TEST_REPORT.md) · [entegrasyon](MASTER_12_INTEGRATION_HANDOFF.md) · [MASTER-07 sözleşmesi](MASTER_07_INVENTORY_API.md)

**Durum:** Bu belgedeki her şey uydurma verilerle denendi. Gerçek ağda, gerçek modemle veya gerçek tabletle deneme yapılmadı.

## Dört kaynak ayrı ayrı

| Kaynak | Varsayılan | Ne gösterebilir | Ne gösteremez |
|---|---|---|---|
| Bu bilgisayarın trafiği | İzlemeyle birlikte | Bu bilgisayarla paket alıp veren adresler | Başka cihazların kendi aralarındaki trafiği; donanım kimliği |
| Windows komşu önbelleği | Kapalı | Windows'un kısa süre önce tanıdığı yerel cihazlar | Bu bilgisayarla hiç konuşmayan cihazlar. Eski kayıt "bağlı" demek değildir |
| Yöneticinin verdiği istemci listesi | Kapalı | O erişim noktasına bağlı cihazlar | Listenin kapsamadığı ikinci erişim noktası veya kablolu cihazlar |
| Modemden doğrudan okuma | **Yok** | – | Bağlantı kodu ürüne konmadı; aşağıya bakın |

**Toplam bağlı cihaz sayısı** yalnız iki dakikadan yeni ve eksiksiz bir istemci listesi varsa yazılır. Aksi halde ekranda "Ağa bağlı toplam cihaz sayısı bilinmiyor" durur.

## Beş ayrı sayı

`counts` alanı cihazları donanım adresine göre sayar; aynı cihaz IPv4 ve IPv6 ile görünürse bir sayılır.

| Ekrandaki ad | Alan | Bilinmiyorsa |
|---|---|---|
| Bağlı, doğrulandı | `counts.confirmed` | "Bilinmiyor – Güncel modem listesi yok" |
| Şu sıralar görülen | `counts.present` | "Bilinmiyor" |
| Daha önce görülen | `devices.counts.seenBefore` | "Cihaz hafızası kapalı" |
| Yeni | `devices.counts.new` | "Ağ öğreniliyor" veya "Cihaz hafızası kapalı" |
| Durumu belirsiz | `counts.unclear` | "Bilinmiyor" |

Bu sayılar toplanmaz. Bir sinyal tekrarlayıcı, arkasındaki birkaç cihazı tek donanım adresiyle gösterebilir.

## Yanlış eşleştirmeye karşı

- Adres değişmesi yalnız bir oturum içinde gözlendiyse ve iki adres hiç aynı anda kullanılmadıysa tek cihaz sayılır (`addressChanged`). Emin olunamıyorsa kayıtlar ayrı kalır ve belirsizlik yazılır.
- Rastgele (gizli) donanım adresi kullanan cihazın kimliği "zayıf" gösterilir; telefon adresini değiştirirse yeni cihaz gibi görünür.
- Kimlik güvenilirliği dört değer alır: sabit donanım adresi, değişen adres, çelişen kaynaklar, yalnız ağ adresi.
- Cihaz türü kaynağı ve güven düzeyiyle yazılır (12B): kişi, ağ geçidi, Windows'ta kurulu yazıcı, kullanılmış hizmet, verilen liste. Üretici yalnız ayrı duran bir tahmindir. Ayrıntı: [MASTER-12B](MASTER_12B_REPORT.md#kesin-güçlü-olası-tahmin).
- Bu bilgisayar, modem listesinde olsa da ikinci bir cihaz gibi sayılmaz.

## Cihaz hafızası

Varsayılan **kapalıdır**. Yönetici iki ifadeyi onaylayıp açar: ağı kullananları bilgilendirdiği ve kayıtların bu bilgisayarda saklanacağı.

| Konu | Davranış |
|---|---|
| Ne saklanır | İlk ve son görülme, kişinin yazdığı ad, tür, not ve "tanıyorum" işareti; kanıtla bulunan tür (tahmin değil); ağın adı ve yeri; bildirim geçmişi |
| Ne saklanmaz | IP adresi, donanım adresi, modemdeki cihaz adı, trafik, parola |
| Kimlik | Donanım adresinin bu profile özel anahtarla üretilmiş izi; başka bilgisayarda anlamı yoktur |
| Yer | Profil klasöründe `device-memory.json` ve `device-memory.key` |
| Kime ait | Açan hesaba. Başka kullanıcı, yönetici de olsa, göremez |
| Süre | Son görülmeden sonra: adsız cihaz 90 gün, adsız ve gizli adresli 14 gün, ad veya not verilen 365 gün |
| Üst sınır | Hesap başına 512 cihaz; dolunca en eski, adsız ve bakılmış kayıt düşer |
| Silme | Tek kayıt veya hepsi, onay sorarak. Silinen cihaz yeniden görülürse yeni sayılır |
| Durdurma | Yeni kayıt eklenmez; eskiler süreleri dolana veya silinene kadar kalır |
| Bozuk dosya | `.damaged` adıyla kenara alınır, ekranda söylenir |
| Ağ değişimi | Ağ, çıkış noktasının iziyle tanınır; her ağ ayrı öğrenilir ve ayrı kaydedilir. İz yoksa hiçbir şey kaydedilmez |

## Yeni cihaz bildirimi

- İlk açılışta görülenler yeni değildir: komşu önbelleği için 30 okuma (yaklaşık 5 dakika), istemci listesi için ilk eksiksiz liste yalnız öğrenmedir.
- Eski önbellek kaydı ve ağ geçidi hiçbir zaman "yeni cihaz" olmaz.
- Bildirim cihaz sayfasında, zilde ve menüdeki noktada durur. "Gördüm" denince o cihaz için bir daha çıkmaz; kapatılabilir.
- Metin saldırı demez ve hiçbir şey engellemez.
- Tanınan cihazın uyarıları susturulmaz: hafızayı hiçbir algılayıcı veya uyarı okumaz (test: `test_a_known_device_hides_no_alert`).

**Sınır:** Yeni cihaz için komşu önbelleği veya istemci listesi açık olmalıdır. Yalnız trafikten cihaz kimliği çıkmaz; ekran bunu söyler.

## Rotalar

| Rota | Bilgisayar | Eşleşmiş tablet |
|---|---|---|
| `GET /api/v1/network/devices` | Yönetici | Yönetici adına |
| `POST …/devices/describe` `{id, name?, kind?, known?, note?}` | Yönetici | Yönetici adına |
| `POST …/devices/review` `{ids}` | Yönetici | Yönetici adına |
| `POST …/devices/settings` `{remember, notify, acknowledgements?}` | Yönetici | Hayır (`computer_only`) |
| `POST …/devices/network` `{id, name?, place?}` | Yönetici | Yönetici adına |
| `POST …/devices/forget` `{id}`, `{network}` veya `{all: true}` | Yönetici | Hayır (`computer_only`) |

Analist hepsinde 403 alır. Oturum, CSRF ve hız sınırı mevcut denetimlerdir. Denetim kaydına yalnız sayı ve kod yazılır; ad ve not yazılmaz.

Örnek cevap (**DEMO**, ürün koduyla): [devices-demo.json](../evidence/master-12/devices-demo.json).

## Modem sağlayıcıları

`router_clients.py` üç modem ailesinin **belgelenmiş, yalnız okuyan** cevabını istemci listesine çevirir:

| Sağlayıcı | Okunan | Belge |
|---|---|---|
| `openwrt-ubus` | `ubus call iwinfo assoclist` | https://openwrt.org/docs/guide-developer/ubus/iwinfo |
| `mikrotik-rest` | `/rest/interface/wireless/registration-table`, isteğe bağlı `/rest/ip/dhcp-server/lease` | https://help.mikrotik.com/docs/display/ROS/REST+API |
| `fritzbox-tr064` | `GetGenericHostEntry`, isteğe bağlı `GetHostNumberOfEntries` | https://fritz.com/fileadmin/user_upload/Global/Service/Schnittstellen/hostsSCPD.pdf |

- Üçü de `verified = "sample_only"`: hiçbiri gerçek modemle denenmedi.
- Doğrulanamayanlar: yeni MikroTik sürümlerindeki `wifi` yolu ve FRITZ!Box alanlarının tam tablosu.
- Ürün modeme bağlanmaz ve parola istemez. Bugün yönetici cevabı kaydedip aynı dosya düğmesinden şu zarfla verir:

```json
{"schema": "agnobet-router-reply-v1", "provider": "openwrt-ubus", "exportedAt": "2030-01-01T11:59:40+00:00",
 "gatewayLinkAddress": "00:00:5e:00:53:01", "complete": true, "replies": {"assoclist": [{"results": []}]}}
```

- Alınanlar: donanım adresi, IP adresi, bağlı olup olmadığı. Adlar ve sinyal bilgisi atılır.
- Doğrudan bağlantı için gerekenler: kişinin izni, gerçek modemle denenmiş bir taşıyıcı ve parola için Windows Kimlik Bilgisi Yöneticisi gibi düz metin olmayan bir yer.
