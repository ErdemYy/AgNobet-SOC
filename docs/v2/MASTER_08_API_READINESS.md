# MASTER-08 · Arayüzün güvendiği API alanları

24 Aralık 2026 · [Rapor](MASTER_08_REPORT.md) · [Envanter sözleşmesi](MASTER_07_INVENTORY_API.md)

İki rota da `GET` ile yalnız okur: yakalama, komşu önbelleği okuması, model yükleme ya da süreç başlatmaz. Arayüz bu görevde yeni bir rota istemedi. Canlı akışın saniye satırlarına yalnız `inboundBytes` ve `outboundBytes` eklendi (`915be38`).

## `GET /api/v1/network/inventory` · `agnobet.inventory.v1`

Okuyan kod: `apps/web/src/lib/inventory.ts`. Sözleşmeye uymayan bir cevap bütünüyle reddedilir ve ekran "Cihaz bilgisi alınamadı" der.

| Alan | Ekranda | Kural |
|---|---|---|
| `state` | Kapalı, bekliyor, okunamıyor, hazır | Dört ayrı cümle; yalnız `ready` iken sayı ve liste vardır |
| `sections.networkDevices.listed` | "{n} cihaz görüldü" | Bu bilgisayarın gördüğü; ağdaki toplam değildir |
| `connectedClients.total`, `asOf` | "Erişim noktasına göre {n} cihaz bağlı" ve listenin saati | **Yalnız sayıysa.** `null` ise "toplam cihaz sayısı bilinmiyor"; hiçbir zaman 0 olmaz. Güncel ve tam liste yoksa istemci sayıyı ayrıca reddeder |
| `sections.*.{shown,left}`, `limits.itemsPerSection` | "Liste en çok 256 kayıt tutar; {left} kayıt sığmadı" | Sınır, cihaz toplamı gibi yazılmaz |
| `sections.*.items[]` | Harita ve liste | Analistte `null` gelir; "yalnız yönetici görebilir" yazar |
| `items[].{state,evidence,identity}` | Durum, kanıt kaynakları, belirsizlik | `cache_only` "bağlı" diye gösterilmez |
| `sources.*.{state,reason,readAt}` | "Bu bilgi nereden geliyor?" | Ek iki kaynak kapalı başlar, yalnız yönetici açar |
| `session.source` | `lab_live` ise "gerçek cihaz değildir" | Deneme verisi gerçek ağ gibi sunulmaz |

IP, MAC ve cihaz adı bu cevapta yoktur. Ekran, oturumla sınırlı kısa etiketler kullanır.

## `GET /api/v1/ml/shadow` · `diagnosis`

Okuyan kod: `apps/web/src/lib/shadow.ts`, `apps/web/src/components/ml/ai-now.tsx`.

| Alan | Ekranda |
|---|---|
| `diagnosis.scoreAvailable` | Puan var mı |
| `diagnosis.stoppedAt`, `diagnosis.reason` | Puan yoksa nedeni, tek cümleyle |
| `diagnosis.layers[].{id,state,reason}` | Adımlar: tamam, bekliyor, engelli, gelinmedi |

- Eski bir sunucu `diagnosis` göndermezse ekran neden uydurmaz.
- `coverage.gaps.window_too_wide` bu görevde eklendi (`de543a3`): fazla geniş bir pencere bırakıldı, analiz sonrakiyle sürüyor.

Üç kayıp ayrı tutulur: gölgenin değerlendirmediği pencereler (`coverage.gaps`, `coverage.skipped`), V1'in işlemediği paketler (canlı akıştaki kalite sayaçları) ve sürücünün bildirmediği kayıp (`captureLoss`; bilinmiyorsa "ölçülemiyor" yazar).

## Örnek veri

Canlı cevabın yerine geçen örnek veri yoktur. Kurmaca cevaplar `*.fixtures.ts` dosyalarında, yalnız testler içindir.
