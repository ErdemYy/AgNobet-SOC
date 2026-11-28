# Veri yaşam döngüsü — Phase 5C

Tüm süreler politika önizlemesidir; otomatik silme açılmadı. Dry-run 50 adayla
sınırlı, `(persisted_at,id)` sıralı ve audit zorunludur. `eligible_for_deletion`
her zaman false. Receipt bağımlılığı önceki sorguda kontrol ediliyordu; artık
`has_sensor_receipt_reference` yanıt alanında da görünür.

| Tür | Amaç / saklama | Kanıt bağı / silme uygunluğu | Audit / geri dönüş |
|---|---|---|---|
| Gözlem | Yeniden inceleme; 90 gün inceleme eşiği | Signal/intel/ML/receipt kontrolü; run/PCAP ayrıca tutulur; silme yok | Dry-run audit; restore manifest/hash |
| Detection signal | Hipotez ve contributing event'ler; manuel tutma | Incident ve event id dizileri; transitive hold; silme yok | Yetkili karar gerekir; DB restore |
| Incident / analyst actions | İnsan kararı ve geçmiş; manuel süresiz | Signal/not/history/user referansları; silme yok | Append-only geçmiş; DB restore |
| Audit | Hesap verebilirlik; süresiz manuel | Checkpoint ve dış anchor gereksinimi; silme yok | DB trigger/checkpoint; off-host BLOCKED |
| Sensor/enrollment/credential | İptal ve kimlik lineage; manuel tutma | Receipt/heartbeat/grant geçmişi; silme yok | Trust action audit; anahtar içermez |
| Receipt/inbox/event-key | Kalıcı kabul ve idempotency; manuel tutma | Gözlem/run/credential; processed olsa da replay bilgisi gerekli | Retry/processed audit; PG otorite |
| DLQ / failure | Hata araştırması ve kontrollü retry | Canonical PG receipt korunur; Redis MAXLEN tam arşiv garantisi değil | ADMIN retry audit; içerik incelemesi yerel |
| PCAP/source reference | Yeniden üretilebilir kanıt; referans yaşadıkça | Run/gözlem/signal/incident/ML ile birlikte hold; silme yok | Kaynak SHA-256; DB dump dosya yerine geçmez |
| ML araştırması | Tekrar üretim, model/lisans/label geçmişi | inference/window/model/artifact bağları; silme yok | Araştırma audit/manifest; production inference kapalı |

Dry-run tüm fiziksel dosyaları tarayan veya bütün transitive hukukî hold'ları
çözen bir garbage collector değildir. İlişkisel olmayan diziler, araştırma
artifact'leri ve hold onayı çözülmeden hiçbir kaydın silinebileceği iddia
edilmez. Mevcut intel operatör prune CLI'si bu genel dry-run'dan ayrıdır;
bu fazda çağrılmadı. Yedek saklama süreleri backup mimarisindeki öneridir,
etkin purge değildir. Veri geri dönüşü yalnız doğrulanmış backup ve korunmuş
kaynak dosyalarıyla mümkündür; SHA-256 kayıp kaynak baytlarını geri getirmez.
