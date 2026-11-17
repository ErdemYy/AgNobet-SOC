# Saklama, depolama ve dağıtım sınırları — Phase 5A

Phase 5B güncellemesi: [backup/restore ve retention](backup-restore-and-retention.md).
0007→0011 additive migration, ayrı runtime/migration rolleri, gerçek restore
ve PCAP/log arşiv hash doğrulaması eklendi. Aşağıdaki 5A politikası korunur;
destructive cleanup veya public deployment açılmadı.

Politika araştırma/geliştirme içindir; hukuki uyum garantisi vermez. Mevcut
veri silinmez. Bu faz yeni cleanup worker veya DELETE yolu eklemez.

| Kategori | Amaç / varsayılan politika | Konum / erişim | Silme uygunluğu ve bağımlılık / risk |
|---|---|---|---|
| PCAP | Yeniden analiz ve kaynak kanıt; otomatik süre yok, manuel tutma | `data/runs/*/input`; yerel operatör | Run/gözlem/sinyal/olay referansları ve legal hold çözülmeden silinmez; hassas paket içeriği |
| Motor logları | Satır/hash doğrulaması; PCAP ile birlikte tutma | run Suricata/Zeek dizinleri; operatör | SourceRecord bağımlılığı; silinirse kanıt doğrulama kaybı |
| Normalize gözlemler | İnceleme/detector tekrar üretimi; 90 gün **inceleme eşiği** | PG network_observations; sensör-scope API | Sinyal/intel/ML bağı kontrol edilir; bağlı olmasa da manual review, sıfır otomatik silme |
| Sinyaller | Hipotez ve olay kanıtı; manuel tutma | PG detection_signals; tüm contributing sensor scope | Event id dizileri FK değildir; transitive evidence planner eksik |
| Olaylar | Analist kararı/tarihçe; manuel tutma | PG incidents/history/notes; RBAC | Append-only tarihçe/notlar otomatik silinmez |
| Kanıt referansları | Bütünlük ve lineage; referans yaşadığı sürece tutma | SourceRecord/run manifest/hash | Sadece hash tutmak kaynak baytlarının korunmasına eşdeğer değildir |
| İstihbarat | Kaynak zamanı/iptal ve eşleşme bağlamı | PG intel tabloları; ADMIN config, scoped matches | Mevcut **operatör çağrılı** intel prune, 365 gün pasif kaynakları eşleşme yoksa kaldırabilir; değiştirilmedi/çalıştırılmadı; yeni genel cleanup bayrağı bu eski CLI'yi yönetmez |
| ML araştırması | Tekrar üretilebilir araştırma, model/etiket lisansları | `data/ml`, PG ml tabloları; yerel operatör | Aktif model yok; model/manifest/çıktı bağımlılığı incelenmeden silinmez |
| Audit | Güvenlik/hesap verebilirlik; manuel süresiz tutma | PG append-only trigger; ADMIN read | Otomatik purge yok; owner/superuser trigger'ı aşabilir; dış değişmez arşiv gerekli |
| Geçici dosyalar | İşlemin tamamlanması; operatör incelemesi | İşe özel geçici dizinler | Path/symlink/aktif iş kontrolleri olmadan temizlenmez; bu faz dosya taramaz |
| DLQ | Hata inceleme ve tekrar oynatma | Redis bounded DLQ / PG ingestion_failures | Mevcut DLQ MAXLEN operasyon sınırıdır; tam hata arşivi garantisi değil |
| Enrollment/credential | İptal ve kimlik lineage | Yeni PG metadata tabloları; ADMIN mutate | Otomatik silinmez; dolu tabloda downgrade reddedilir |

## Uygulanan görünürlük

`AGNOBET_RETENTION_OBSERVATION_DAYS` 1–3650 (default90),
`AGNOBET_STORAGE_DATABASE_BUDGET_BYTES` 16 MiB–1 TiB (default10 GiB),
`AGNOBET_STORAGE_WARNING_RATIO` .5–.99 (default.8). Model doğrulaması geçersiz
değerleri reddeder. İki etkinleştirme alanı Literal[False]'tır; env true ile
remote ingress veya destructive cleanup açılamaz.

Storage ölçümü `pg_database_size(current_database())`dır. DB dosyalarının
boyutunu gösterir; fiziksel disk kapasitesi, PCAP/log boyutu, sensor quota veya
bir hard limit değildir. Budget yalnız planlama eşiğidir; unknown ölçüm sıfır
gösterilmez. Güncel disk/artefact accounting ve alarm dispatch Phase 5B işidir.

Retention preview POST'unda her sorgu 2s statement timeout, en fazla51 aday
okuma/50dönüş, `(persisted_at,id)` deterministik sıralama, dependency reason
ve audit vardır. Eşik işleme zamanına uygulanır; tarihsel event-time'a göre
yeni yüklenen kanıt anında temizlenmez. Bütün adaylar `eligible_for_deletion=false`.
Transitive kanıt bağı/hold ve onay olmadan hiçbir silme uygunluğu iddia edilmez.

## Yerel çalışma ve test izolasyonu

Geliştirme `.env`/`.env.local` değiştirilmez. Yeni test DB'si `_test` ile biter,
geliştirme DB adıyla aynı olamaz. Redis index1..15 ayrı olmalıdır. Bu makinede
AğNöbet Redis'i6380'de;6379'a müdahale edilmez. Test komutları secret'ları
argüman veya rapora yazmaz. UI/CLI test hesapları git-ignored state'te tutulur;
tam sahiplik ID'leriyle temizlenir. Kanıt veya enrollment lineage kazanmış
sensor korunur; audit kaydı silinmez.

Yeni laboratuvar için açık kaynak ve hedef E2E bağlantıları ortamda atanır;
`uv run python scripts/e2e_resources.py` doğrulanır; ardından
`uv run python scripts/phase5a_seed_lab.py` yeni hedefe salt okunur sentetik
snapshot alır. Hedef mevcutsa reddedilir. Testler `AGNOBET_DATABASE_URL` ve
`AGNOBET_REDIS_URL` olarak aynı **izole** kaynakları kullanmalıdır. Normal
pytest'in kendi `.env` varsayılanı ingest integration için geliştirme DB'si
olabilir; bu nedenle aşağıdaki explicit environment şarttır.

```text
AGNOBET_E2E_DATABASE_URL = explicit postgresql+asyncpg URL /agnobet_phase5a_<name>_test
AGNOBET_E2E_REDIS_URL = dedicated Redis host/port and nonzero index
AGNOBET_LAB_SOURCE_DATABASE_URL = separate existing synthetic laboratory
AGNOBET_DATABASE_URL = same isolated destination
AGNOBET_REDIS_URL = same isolated Redis resource
AGNOBET_ENV = test
PW_CHANNEL = chrome
PW_WORKERS = 2
```

Snapshot sonrasında `uv run pytest …`, web için `pnpm.cmd --filter @agnobet/web
build`, ardından `pnpm.cmd --filter @agnobet/web exec playwright test
e2e/sensor-operations.spec.ts e2e/auth.spec.ts e2e/orbital.spec.ts` çalıştırılır.
Playwright webServer kendi loopback API/web süreçlerini yönetir, portları
başka bir servis kullanıyorsa mevcut servisi reuse etmez.

## Üretim önkoşulları / Phase 5B devri

1. Ayrı migration owner ve least-privilege API/ingest/detector DB rolleri;
   superuser runtime yok; Redis ACL/stream yetkisi ayrımı. Henüz uygulanmadı.
2. İç TLS proxy ve CA, mTLS peer kimliği, clientAuth/SAN doğrulama, iptal ve
   otomatik yenileme; proxy spoofing güven sınırı. Public listener açılmadı.
3. Güvenli one-time credential teslimi; kısa ömür, rate-limit ve idempotent
   enrollment recovery. İç çekirdeğin gerçek dış adaptörü henüz yok.
4. Durable receipt/outbox ile PostgreSQL+Redis crash sınırı; atomik admission
   kotaları, batch partial failure ve overload fault-injection.
5. Kimliği doğrulanmış heartbeat ve receive evidence, storage alarmı,
   backup/restore tatbikatı, gözden geçirilmiş silme/hold/dependency planner.
6. Docker daemon'ı API/sensöre vermeden offline engine operatörünü ayırma;
   rootless alternatif değerlendirme; SSO/MFA ve dış audit arşivi.

Bu işler otomatik başlatılmaz. Kontrollü alım dahi bu kontroller olmadan
üretime veya uzak ağa açılmaz. Phase 5A testleri kapasite sertifikası değildir.
