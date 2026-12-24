# Uygulama Katmanı Telemetri Sözleşmesi · DETECT-02A

21 Aralık 2026. Şema adı `agnobet-app-telemetry-v1`. Kod `research/validation/app_telemetry.py`, sentetik fixture'lar `research/validation/fixtures/app_telemetry_synthetic.jsonl`. **İsteğe bağlı ve araştırma aşamasında.** Ürüne bağlanmadı, canlıda veri toplanmıyor. Bu telemetriyle hiçbir saldırı türü doğrulanmış olarak gösterilmez.

## 1. Gerekçe

Başlık düzeyindeki ağ sensörü şunları göremez:

- tamamlanmamış HTTP istekleri (Slowloris, Slow POST),
- işçi veya bağlantı havuzunun dolması,
- 408/503 artışı,
- yanıt süresi bozulması.

DETECT-01B'de HOIC birimlerinin 19/30'u V1 hacim eşiğinin altında kaldı. Bu sınıf için ağ dışı bir kaynak gerekir.

## 2. Olay

Her olay, bir hizmet için en çok 60 sn'lik bir pencerenin **toplu** sayımıdır. Tek istek, istemci veya içerik taşımaz.

| Alan | Tür | Not |
|---|---|---|
| `schema` | `"agnobet-app-telemetry-v1"` | Bilinmeyen sürüm reddedilir |
| `eventTime` | ISO 8601, `Z` | Olay üretim zamanı |
| `source.kind` | `reverse_proxy`, `web_server` ya da `application` | Olayın kaynağı |
| `source.serviceId` | `svc-` ve 16 onaltılık karakter | HMAC'ten türetilir; host adı ve adres yasak |
| `source.clockSync` | bool | Saat eşitlenmemişse korelasyonda kullanılmaz |
| `window.start`, `window.seconds` | ISO, 1–60 | Pencere |
| `health` | `healthy`, `degraded`, `unavailable` ya da `unknown` | Hizmet sağlığı. `unknown` korelasyonda kullanılmaz. |
| `requests` | `total`, `completed`, `incompleteHeaders`, `timeouts408`, `errors4xx`, `errors5xx`, `rejected503` | Negatif olmayan tam sayılar. Tutarlılık denetlenir. |
| `connections` | `open`, `maxConcurrent`, `opened`, `longLivedLowRate` | `longLivedLowRate ≤ open ≤ maxConcurrent` |
| `latencyMs` | `p50`, `p95` ya da `null` | Sonlu, negatif olmayan değerler |
| `privacy` | `clientIdentity`: `none` ya da `hmac`; `payloadIncluded: false` | İçerik taşıyan olay reddedilir |

## 3. Gizlilik ve veri minimizasyonu

- Doğrulama **fail-closed** çalışır. Fazla, eksik ya da bilinmeyen alan reddedilir.
- Herhangi bir derinlikte yasak alan adları reddedilir: `ip`, `clientIp`, `url`, `path`, `query`, `userAgent`, `cookie`, `headers`, `body`, `user`, `email`, `referer`, `host`.
- Herhangi bir metin değerinde IPv4 ya da IPv6 adresi görülürse olay reddedilir.
- İstemci kimliği yalnız toplu sayımlarda örtük olarak bulunur. Tekil istemci kaydı yoktur.
- Saklama süresi ve erişim yetkisi ürüne bağlanırken ayrıca belirlenecek. Bu aşamada yalnız sentetik fixture'lar kullanıldı.

## 4. Korelasyon ve kanıt yeterliliği

`correlate(ağ_penceresi, olaylar, service_id)` aynı hizmetin, ±2 sn saat kayması toleransıyla örtüşen pencerelerini kullanır. Çıktı:

| `evidenceLevel` | Anlam |
|---|---|
| `corroborated` | Ağ adayı var ve uygulama stres göstergesi var |
| `network_only` | Ağ adayı var, uygulama normal |
| `app_only` | Uygulama stres gösteriyor, ağ adayı yok. Düşük hızlı ve uygulama katmanı DoS için tipik. |
| `no_stress` | İkisi de normal. Yoğun ama sağlıklı yük de buraya düşer. |
| `insufficient` | Kullanılabilir olay yok: eksik, saat eşitlenmemiş ya da sağlık bilinmiyor |

Stres göstergeleri **araştırma** amaçlıdır. Kodda önceden kaydedildiler. Operasyonel eşik ya da alarm politikası değildirler:

- `incomplete_requests`: tamamlanmamış başlık payı ≥ 0,5
- `slow_connections`: uzun ömürlü düşük hızlı bağlantı payı ≥ 0,5
- `rejections`: (408 + 503) / toplam ≥ 0,2
- `health_degraded`, `health_unavailable`

`candidate` en fazla `application_layer_dos` olur. `verifiedClass` her zaman `null` kalır.

## 5. Sentetik doğrulama

| Fixture | Beklenen | Sonuç |
|---|---|---|
| `normal` | `no_stress` | ✓ |
| `flash_crowd_normal` (900 istek/10 sn, sağlıklı) | `no_stress` | ✓ |
| `slow_headers_synthetic` | `app_only`, aday `application_layer_dos` | ✓ |
| `volumetric_overload_synthetic` ve ağ adayı | `corroborated`, aday yok (yavaş bağlantı yok) | ✓ |
| `clock_unsynced` | `insufficient` | ✓ |
| Başka hizmet kimliği | `insufficient` | ✓ |
| 10 bozuk ya da gizlilik ihlalli olay | Reddedildi | ✓ |

Bunlar **sentetik**. Gerçek bir uygulama ya da proxy günlüğü üzerinde doğrulama yapılmadı.

## 6. Ürüne bağlama önkoşulları (onay gerektirir)

1. Hangi proxy ya da sunucudan (ör. nginx `stub_status`, erişim günlüğü toplayıcısı) olay üretileceğinin seçimi
2. HMAC anahtarının sensör anahtarından ayrı yönetilmesi
3. Saklama süresi, rol tabanlı erişim, denetim günlüğü
4. Gerçek etiketli düşük hızlı DoS verisiyle bağımsız doğrulama (`INDEPENDENT_VALIDATION_PROTOCOL.md`)
