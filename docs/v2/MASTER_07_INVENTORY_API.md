# MASTER-07 · Yerel cihaz envanteri: API sözleşmesi

24 Aralık 2026 · Sözleşme `agnobet.inventory.v1` · [Backend raporu](MASTER_07_BACKEND_REPORT.md)

Örnek cevaplar (**DEMO**, ürün koduyla üretildi, bütün adresler uydurma):

- [Karışık kanıt](../evidence/master-07/inventory-demo-mixed.json): biri yalnız komşu önbelleğinde, biri son bir dakikada konuştu, biri erişim noktası listesinde.
- [Süresi dolmuş kanıt](../evidence/master-07/inventory-demo-expired.json): aynı ağ üç dakika sonra; toplam `null`, "ayrıldı" denmiyor.

`demo`, `label` ve `about` alanları yalnız bu dosyalarda var. Yenilemek için: `python scripts/inventory_examples.py`.

## Ne söyler, ne söylemez

- Yalnız **bu bilgisayarın gördüğünü** listeler. Ağdaki bütün cihazların listesi değildir.
- Tarama yapmaz, paket göndermez, modeme bağlanmaz, parola istemez.
- Bir cihazın listede olmaması, ağda olmadığı anlamına gelmez.
- Bağlı cihaz **toplamı** yalnız güncel ve tam bir istemci listesi varsa sayıdır; aksi halde `null`. Hiçbir zaman tahmini sıfır yoktur.

## Rotalar

| Rota | Kim | Ne yapar |
|---|---|---|
| `GET /api/v1/network/inventory` | Yönetici, analist | Son anlık görüntüyü okur. Hiçbir şey başlatmaz, sisteme veya ağa sormaz |
| `POST /api/v1/network/inventory/switch` | Yönetici | İsteğe bağlı kaynakları açar veya kapatır |
| `POST /api/v1/network/inventory/client-list` | Yönetici | Yöneticinin elle dışa aktardığı bir listeyi alır |

Bütün rotalarda mevcut oturum, CSRF ve yerel adres denetimleri geçerli. Eşleşmiş tablet, onu ekleyen yönetici adına bu rotaları da kullanabilir (2.0.0-rc.9; önceden kapalıydı). Denetim kaydına yalnız kaynak adı, sayı ve kod yazılır.

### Kaynakları açmak

```json
{
  "enabled": true,
  "sources": ["windows_neighbors"],
  "acknowledgements": {"ownOrPermittedNetwork": true, "householdInformed": true, "readOnlyNoScan": true}
}
```

Kapatmak: `{"enabled": false}`. Seçim o oturuma bağlıdır; çıkışta, yakalama bitince ve sunucu kapanınca hem kapanır hem bellekten silinir. Diske yazılmaz.

### İstemci listesi

AğNöbet'in kendi değişim biçimi. **Hiçbir modem markasının bunu ürettiği iddia edilmez**; dönüştürmeyi kullanıcı yapar.

```json
{
  "schema": "agnobet-client-list-v1",
  "exportedAt": "2030-01-01T11:59:40+00:00",
  "scope": "wifi_clients_of_one_access_point",
  "complete": true,
  "gatewayLinkAddress": "00:00:5e:00:53:01",
  "clients": [
    {"linkAddress": "00:00:5e:00:53:04", "addresses": ["192.0.2.44"], "kind": "association", "connected": true}
  ]
}
```

- Bilinmeyen alan reddedilir; cihaz adı yanlışlıkla taşınamaz.
- Ağ geçidi adresi bu ağınkiyle eşleşmezse liste alınmaz (`client_list_other_network`).
- `dhcp_lease` satırı "adres verildi" demektir, "bağlı" değil; `connected` orada `null` olmalıdır.
- Gövde sınırı 64 KB, en çok 256 istemci (MASTER-12; önceden 8 KB).
- MASTER-12'den beri aynı rota `agnobet-router-reply-v1` zarfını da alır; ayrıntı ve sayım alanı (`counts`) için [cihaz envanteri](MASTER_12_DEVICE_INVENTORY.md).

- MASTER-12B: satırda isteğe bağlı `deviceKind` (`phone`, `computer`, `tablet`, `tv`, `printer`, `router`, `smart_home`, `other`).

## Kaynaklar

| Kaynak | Varsayılan | Sınır | Geçerlilik |
|---|---|---|---|
| `traffic` | Yakalama izniyle birlikte | Bu bilgisayarın paketleri | Son 60 sn "yakın zamanda" |
| `windows_neighbors` | **Kapalı** | Yalnız izinli bağdaştırıcının önbelleği, `GetIpNetTable2` | Okuma 10 sn'de bir, 30 sn geçerli |
| `router_client_list` | **Kapalı** | Yöneticinin verdiği tek dosya | Dışa aktarmadan sonra 120 sn |

Her kaynağın kendi sağlığı var:

| `state` | Anlamı | Örnek `reason` |
|---|---|---|
| `ok` | Güncel | – |
| `off` | Açılmadı | `not_enabled` |
| `waiting` | Henüz okuma veya liste yok | `not_read_yet`, `no_client_list` |
| `blocked` | İzin yok | `isolated_lab`, `physical_live_not_accepted`, `authorization_expired`, `authorization_revoked` |
| `unavailable` | Okunamadı | `api_unavailable`, `adapter_unknown`, `read_failed`, `table_too_large`, `reading_expired`; 12B: `network_changed`, `adapter_offline`, `network_not_confirmed` |
| `expired` | Liste eski | `list_expired` |

## Cevabın durumu

| `state` | `sections` | Anlamı |
|---|---|---|
| `idle` | `null` | Yakalama oturumu yok |
| `waiting` | `null` | Oturum yeni başladı |
| `unavailable` | `null` | Anlık görüntü 10 sn'den eski |
| `ready` | Dolu | Okunabilir |

`null` "bilinmiyor" demektir. Arayüz bunu "0 cihaz" diye göstermemelidir.

## Bölümler

| Bölüm | İçerik | Cihaz sayılır mı |
|---|---|---|
| `networkDevices` | Donanım adresi veya istemci kaydı olan yerel kayıtlar | Evet |
| `localEndpoints` | Bu ağda görünen, başka kanıtı olmayan adres | Hayır, adres |
| `internetEndpoints` | İnternet adresleri | **Hayır** |
| `otherNetworks` | Başka özel ağlar (VPN, sanal ağ) | Hayır |
| `thisComputer` | Bu bilgisayar | Ayrı gösterilir |
| `notDevices` | Çoklu yayın, genel yayın, geri döngü sayıları | Hayır |

Bir kaydın durumu:

| `state` | Kanıt |
|---|---|
| `connected_confirmed` | Güncel istemci listesi "bağlı" diyor |
| `observed_recently` | Son 60 sn'de paket görüldü veya Windows "erişilebilir" diyor |
| `cache_only` | Yalnız komşu önbelleğinde; ne zaman görüldüğü bilinmiyor |
| `historical` | Kanıtın süresi doldu |
| `unknown` | Kaynaklar çelişiyor veya durum anlaşılamıyor |

- `lastObservedAt` yalnız kaynak zaman veriyorsa doludur; aksi halde `null` ve `lastObservedAtReason`.
- `traffic.scope` her zaman `packets_of_this_computer`: cihazın toplam trafiği **değildir**.
- `traffic.sentBytes` (MASTER-16): `bytes` içinden bu bilgisayarın gönderdiği kısım. Haritadaki ışığın yönü buradan gelir.
- `identity.randomized: true` rastgele donanım adresidir; aynı cihaz sonra başka kayıt gibi görünebilir.
- `identity.ambiguity` / `conflict`: `shared_hardware_address`, `address_reassigned`, `address_reported_for_two_devices`, `sources_disagree`. Bu kayıtlar birleştirilmez.

## MASTER-12B ekleri

| Alan | Anlamı |
|---|---|
| `environment` | Bu bilgisayarın bağlantıları, VPN ve son değişiklikler. İzleme kapalıyken de vardır. Bağdaştırıcı adını yalnız yönetici görür |
| `environment.links[].hotspot` | Olası paylaşım (`iphone`, `android`, `windows`, `usb`, `bluetooth`); kanıt değildir |
| `environment.vpn.carries` | `all`, `part` veya `null` (görülmedi) |
| `onlyGateway` | Birkaç okumadan sonra yalnız ağ geçidi görülüyor; `null` henüz bilinmiyor |
| `items[].maker` | Sabit donanım adresinin üreticisi |
| `items[].classification` | `kind`, `confidence` (`certain`, `strong`, `probable`), `basis`, `conflict`, `guess` |

Örnek (**DEMO**): [network-demo.json](../evidence/master-12/network-demo.json).

## Gizlilik

- Ham IP, MAC, SSID, cihaz adı cevapta yoktur; yerine oturuma özel, anahtarlı kısa etiketler gelir. Her yeni yakalama oturumunda etiketler değişir.
- Analist yalnız sayıları görür: `items: null`, `thisComputer: null`, `restricted: true`.

## Arayüz için metin önerileri

| Durum | TR | EN |
|---|---|---|
| Başlık | Bu bilgisayarın gördüğü cihazlar | Devices this computer has seen |
| Açıklama | Ağdaki bütün cihazları göstermez. Tarama yapılmaz. | Not a list of every device on the network. Nothing is scanned. |
| `idle` | Liste, canlı izleme başlayınca oluşur. | The list appears once live monitoring starts. |
| `waiting` | İlk bilgiler toplanıyor. | Collecting the first readings. |
| `unavailable` | Liste şu anda okunamıyor. Bu, cihaz olmadığı anlamına gelmez. | The list cannot be read right now. This does not mean there are no devices. |
| Toplam `null` | Bağlı cihaz sayısı bilinmiyor | Number of connected devices unknown |
| Toplam sayı | Erişim noktasına göre {n} cihaz bağlı ({saat}) | {n} devices connected, according to the access point ({time}) |
| `connected_confirmed` | Bağlı (listeyle doğrulandı) | Connected (confirmed by the list) |
| `observed_recently` | Son bir dakikada görüldü | Seen in the last minute |
| `cache_only` | Windows hatırlıyor, ne zaman görüldüğü belli değil | Remembered by Windows, time unknown |
| `historical` | Bilgi eski | Information is out of date |
| `unknown` | Kaynaklar uyuşmuyor | Sources disagree |
| `internetEndpoints` | İnternet adresleri (cihaz değil) | Internet addresses (not devices) |
| `localEndpoints` | Kimliği belirsiz yerel adresler | Local addresses without an identity |
| Trafik notu | Yalnız bu bilgisayarla olan trafik | Only traffic with this computer |
| Rastgele adres | Gizli adres kullanıyor; sonra yeni cihaz gibi görünebilir | Uses a private address; may show up as a new device later |
| Kaynak kapalı | Windows önbelleği kapalı. Yönetici açabilir. | Windows cache is off. An administrator can turn it on. |
| Açma onayı | Bu ağ benim veya izinliyim. Evdekiler bilgilendirildi. Yalnız okunacak, tarama yapılmayacak. | This network is mine or I have permission. The household has been told. Read only, no scanning. |

## Bilinen sınırlar

- `windows_neighbors` **gerçek ağda hiç çalıştırılmadı**. Çağrı sahte bir Windows kitaplığıyla test edildi; bellek düzeni SDK 10.0.26100 başlıklarıyla karşılaştırıldı.
- Ağ geçidi yalnız `windows_neighbors` açıkken işaretlenir.
- Etiketler 8 hanelidir; bir oturumda iki adresin aynı etikete düşme olasılığı 256 adreste yaklaşık 130.000'de birdir.
- Bir adresin el değiştirdiği yalnız önbellek okunurken fark edilir.
