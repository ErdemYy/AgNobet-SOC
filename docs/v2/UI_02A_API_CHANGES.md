# UI-02A · API Değişiklikleri

Yalnız ekleme. Uç nokta, yetki, akış sınırı ve şema adı (`agnobet-detector-capacity-v1`) aynı.

`GET /api/v1/windows/ids` → `liveCapture.pipeline.detectors.items.<dedektör>` ve `GET /api/v1/windows/live` → `liveIds.detectors.items.<dedektör>`:

| Alan | Değer | Anlamı |
|---|---|---|
| `degradedReasons` | neden → pencere sayısı | Pencerenin neden güvenilir sayılmadığı. Bir pencerede birden çok neden olabilir |
| `warmup` | `null` veya `{requiredSeconds, observedSeconds}` | Yalnız UDP/ICMP dedektörü 30 saniye geçmiş toplar |
| `lastWindowAt` | ISO zaman veya `null` | Son kapanan pencerenin sonu, paket saatiyle |
| `lastReliableWindowAt` | ISO zaman veya `null` | Son güvenilir pencerenin sonu |

Nedenler: `capacity_exceeded`, `conversation_table_full`, `timestamp_regression`, `incomplete_transport_headers`, `conversation_history_warmup`, `dns_names_truncated`, `incomplete_udp_headers`, `reply_evidence_incomplete`.

## Uyumluluk

- Eski istemci yeni alanları yok sayar.
- Yeni arayüz eski API ile çalışır; eksik alan "Ölçülmüyor" veya "bu sürüm nedeni bildirmiyor" olur.
- SSE ve anlık görüntü sözleşmesi değişmedi.
- Alanlarda adres, port veya kimlik yok; yalnız sayaç ve zaman var.
