# UI-02B.2 · API Önerisi: Beacon Tablosunun Doluluğu

22 Aralık 2026 · **Yalnız öneri.** Kod yazılmadı; uygulanması kullanıcı onayı ister.

## Sorun

Beacon dedektörü bağlantı geçmişini ortak havuzda değil, kendi tablosunda tutar (`MAX_BEACON_KEYS = 4.096`). API bu tablonun doluluğunu vermiyor: `stateItems` beacon için `null`. Bu yüzden arayüz bugün **"Ayrı tablo"** yazıyor ve doluluk göstermiyor. Analist kaybı ancak olduktan sonra görüyor.

## Önerilen alan

`detectors.items[<dedektör>]` altına, yalnız ayrı tablosu olan dedektör için:

```json
"ownTable": { "kind": "connection_history", "items": 812, "limit": 4096 }
```

| Kural | Açıklama |
|---|---|
| `items` | Tablodaki anlık kayıt sayısı. Yalnız okunur; dedektör kararına girmez |
| `limit` | Motorun gerçek sınırı. Arayüz sayıyı kendi içine yazmaz |
| Alan yoksa | Eski paket. Arayüz "Ayrı tablo" yazmayı sürdürür |
| Ayrı tablo yoksa | Alan `null`. Sıfır gönderilmez |
| Yüzde | API göndermez. Arayüz yalnız iki gerçek sayıyı "812 / 4.096" biçiminde yazar |
| `stateItems` | Değişmez; beacon için `null` kalır |

## Etki

- **Motor:** `live_ids.py` içinde bir okuma. Eşik, kural, sınır ve alarm politikası değişmez.
- **Dosya özeti değişir.** `live_ids.py` özeti `9ff185a6…` olmaktan çıkar; DETECT-02B uyumluluk notu ve motor manifesti yenilenmeli. Mühürlü dosyalara dokunulmaz.
- **Geriye uyum:** Alan eklenir, hiçbir alan silinmez. Arayüz iki durumu da kabul eder.

## Kabul ölçütleri

1. Aynı kayıtlarla eski ve yeni motorun sinyalleri birebir aynı.
2. `items` hiçbir zaman `limit` değerini geçmez; oturum başında 0, yakalama kapalıyken alan yok.
3. Tablo dolunca `items = limit` olur. `losses.connection_history` yalnız silinen kayıt hâlâ anlamlıysa artar (bugünkü davranış). Bu yüzden "dolu" ile "kayıp var" aynı şey değildir; arayüz ikisini ayrı yazar.
4. Analist hesabı yeni bilgi olarak adres veya etiket görmez.

## Bu öneride olmayanlar

Gelen/giden trafik ayrımı ve saniyelik boşluğun nedeni de API'de yok. Grafik bunları göstermiyor. İstenirse ayrı öneri gerekir, çünkü ikisi de yakalama yolunu etkiler.

## Karar

`ownTable` alanının eklenmesi: **onay bekliyor.**
