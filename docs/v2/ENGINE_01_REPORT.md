# ENGINE-01 · Motorların Gerçek Durumu

23 Aralık 2026. **SURICATA_OFFLINE: PASSED · ZEEK_OFFLINE: PASSED** (ana sistem, Docker, sentetik kayıt). Canlı kullanım iki motorda da kapalı.

## Hangi ortamda ne çalışıyor

```text
Windows paketi   dumpcap (128 bayt) → V1 motoru → alarm, olay, SSE      [gölge analiz: ayrı süreç, kapalı gelir]
                 kayıtlı PCAP → kurulu Suricata / WSL Zeek → SOC kayıtları
Ana sistem       PCAP → Suricata + Zeek kapsayıcıları → normalleştirme → Redis → PostgreSQL
                 → dedektör → korelasyon → API → web
```

| Durum | Windows · Suricata | Windows · Zeek | Ana sistem · Suricata | Ana sistem · Zeek |
|---|---|---|---|---|
| Kayıtlı | Evet | Evet | Evet | Evet |
| Erişilebilir | Evet, 8.0.8, özeti doğrulandı | Kurulu, 9.0.2 | Evet, 8.0.8 | Evet, 9.0.1 |
| Bugün çalıştı | Evet, dosyadan, 1,8 sn | **Hayır**: Docker açıkken bilerek başlamaz | Evet | Evet |
| Veri üretti | 13 kayıt | — | 711 kayıt | 619 kayıt |
| Verisi işlendi | Kayıt klasörü okundu; arayüzde denenmedi | — | API'ye kadar | API'ye kadar |
| Canlı ağ | Kapalı | Kapalı | Kapalı | Kapalı |

Motorlar Windows paketinin **içinde değildir**; ayrı kurulum ister.

## Uçtan uca deneme (ana sistem)

19.259 paketlik sentetik kayıt: 1.330 olay → 16 sinyal → 3 olay kaydı. Beklenen sayılarla aynı. Zeek'in `packet_filter` satırı bilerek atlanır. Aynı olay ikinci kez gönderildiğinde yeni satır oluşmadı; tekrar değerlendirme yeni sinyal üretmedi. Arayüz görünümü bu koşuda API düzeyinde doğrulandı, ekranla değil.

## Hata durumları

| Durum | Test |
|---|---|
| Yinelenen satır | `test_duplicate_lines_emitted_once`; ayrıca gerçek koşuda |
| Bozuk satır | `test_garbage_lines`, `test_invalid_records_rejected_not_defaulted` |
| Eksik alan veya günlük | `test_missing_optional_fields`, `test_zeek_missing_logs_are_absent_not_errors` |
| Motor yok | `test_ingest_engines.py`; Windows'ta `unavailable` ve `blocked` nedenleri |

Bu durumlar zaten testliydi, yeni adaptör düzeltmesi gerekmedi. Ayrıca kural seti tespit kuralı değildir: tek etkin kural, zararsız deneme adresini arayan `9000001`. **Suricata bugünkü kurallarıyla hiçbir tehdit sınıfını kapsamaz.** Zeek ise alarm değil protokol kaydı üretir.
