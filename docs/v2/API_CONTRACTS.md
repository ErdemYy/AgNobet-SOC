# AğNöbet 2.0 — API Sözleşmeleri

## 1. Command Center'ın kullandığı mevcut uç noktalar

Hepsi mevcut istemciler üzerinden; V2-01 sunucuya yeni uç nokta eklemedi.

| Uç nokta | İstemci | Ana | Windows | Panel |
|---|---|---|---|---|
| `GET /api/v1/detections/summary` | `lib/detections.ts` | ✔ | ✔ | Kritik KPI, önem dağılımı, bildirim rozeti |
| `GET /api/v1/detections/signals?severity&origin&since&limit` | aynı | ✔ | ✔ | Öncelikli tehdit listesi, bildirimler |
| `GET /api/v1/detections/signals/{id}` | aynı | ✔ | ✔ | Sinyal detay çekmecesi |
| `GET /api/v1/incidents/summary` | `lib/incidents.ts` | ✔ | ✔ | Açık olaylar |
| `GET /api/v1/sensors` | `lib/sensors.ts` | ✔ | ✔ | Aktif sensör KPI, sensör paneli |
| `GET /api/v1/ml/health` | `lib/ml.ts` | ✔ | ✔ | AI paneli (yalnız kayıt bilgisi) |
| `GET /api/v1/telemetry/summary` | `lib/telemetry.ts` | ✔ | ✔ | Geçmiş protokol dağılımı |
| `GET /api/v1/live/snapshot` | `lib/live-network.ts` | 404 | ✔ | Kaynak, trafik, cihazlar, topoloji, motorlar, olay akışı |
| `GET /api/v1/live/stream` (SSE) | aynı | 404 | ✔ | Aynı, 1 sn |

Hata sözleşmesi Command Center'da şöyle yorumlanır (`components/command-center/use-api.ts`):

| Durum | Yorum | Arayüz |
|---|---|---|
| 200 + geçerli şema | ready | veri |
| 200 + geçersiz şema | error | "Yanıt beklenen biçimde değil" + yeniden dene |
| 401 | oturum bitti | girişe yönlendir |
| 403 (CSRF dışı) | restricted | kilit + "rolünüz bu veriyi göremez" |
| 404 | absent | "bu kurulumda yok" |
| 5xx / ağ | error | yeniden dene |

## 2. Eksik sözleşmeler (önerilen)

### 2.1 Yetenek bayrağı — "sıfır" ile "desteklenmiyor" ayrımı (V2-02)
Windows profili desteklemediği uç noktalarda 200 + boş/sıfır döner (`deploy/professional-live/soc_api.py:6`). Öneri:
```
404 {"error":"not_supported_in_profile","profile":"windows_standalone"}
```
veya mevcut yanıta `"capability": "unsupported"`. İstemci ayrıştırıcıları bu alanı tanıyıp `absent` durumuna çevirir.

### 2.2 Ana API topolojisi (V2-02)
```
GET /api/v1/topology?since=&until=&limit=200
200 {"generatedAt": ISO, "source": "historical",
     "nodes": [{"id","label","role":"local|remote","masked":bool}],
     "edges": [{"source","target","flows":int,"bytes":int,"protocols":[str]}],
     "truncated": bool}
```
Analist rolünde adresler canlı sözleşmedeki gibi maskelenir.

### 2.3 Yakalama kaybı (V2-02)
Canlı anlık görüntüde `session` altına:
```
"captureLoss": {"kernelDropped": int|null, "interfaceDropped": int|null,
                "featureCapacityDrops": int, "flowTableEvicted": int,
                "measuredAt": ISO}
```
`null` = sürücü bu sayıyı vermiyor (uydurulmaz). Command Center "Veri kalitesi" KPI'ı bugün yalnız `connections.evicted + devices.evicted` gösteriyor ve kernel kaybını "API'de yok (V2-02)" olarak işaretliyor.

### 2.4 Bildirimler (V2-02)
Bugün bildirim rozeti tüm zamanların kritik+yüksek sinyal toplamıdır (okunmamış kavramı yok). Öneri:
```
GET  /api/v1/notifications?unread=1&limit=20
POST /api/v1/notifications/{id}/read     (CSRF)
```
Kullanıcı başına okundu durumu; kaynak (`real_live|isolated_lab|historical`) her öğede.

### 2.5 Sistem sağlığı (V2-07)
```
GET /api/v1/system/health
{"services":[{"name","state":"ready|degraded|down","checkedAt","detail"}],
 "queues":[{"name","lagSeconds"}], "storage":{"freeBytes","usedPercent"}}
```

### 2.6 AI Analyst (V2-05)
```
POST /api/v1/incidents/{id}/analysis   (CSRF, hız sınırı)
200 {"model":{"name","version","promptVersion"}, "generatedAt",
     "summary":[{"text","evidence":[signalId|eventId]}],
     "suggestions":[{"text","kind":"investigate|query","evidence":[...]}],
     "advisory": true}
```
`advisory: true` sabittir; hiçbir alan durum değişikliği tetiklemez.

## 3. Sözleşme testleri

* Ön yüz: her `lib/*.ts` ayrıştırıcısının Vitest testleri (geçersiz şema reddi).
* Windows: `deploy/professional-live/tests/test_soc_contract_and_live_windows.py` (bu oturumda geçti).
* Ana: `apps/api/tests/*` (PostgreSQL gerektirir; bu oturumda çalıştırılamadı).
