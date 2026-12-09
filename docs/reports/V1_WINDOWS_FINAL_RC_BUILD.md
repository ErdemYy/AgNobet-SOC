# AĞNÖBET v1.0 — WINDOWS RELEASE CANDIDATE BUILT / OFFICIAL RELEASE NO-GO

Windows inceleme adayı `agnobet-winrc-20261204-87d0641e` 5 Aralık 2026’da son doğrulamadan geçti. ZIP 59.745.190 bayt ve 951 payload dosyası içeriyor. Ürün sürümü `1.0.0-rc.2`, Python API sürümü `1.0.0rc2` ve şema hedefi `0012`.

- ZIP SHA-256 `1ec92fef38ccea32dae3dc899118973dfeee7a8b8b099b97305a59c949820da4`. [Windows RC ZIP](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/Agnobet-1.0.0-rc.2-agnobet-winrc-20261204-87d0641e.zip) · [SHA-256 dosyası](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/Agnobet-1.0.0-rc.2-agnobet-winrc-20261204-87d0641e.zip.sha256)
- Payload SHA-256 `a3f03e20c872311f986a1eb9310b3af9ed4a5ec793d6ac9ba29a47e501dec5de`. ZIP içindeki `V1_LOCAL_MANIFEST.json`, bütün yolları, dosya boyutlarını ve özetleri içeriyor. [Manifest](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/source-manifest.json) · [Son doğrulama](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/final-verification.json)

## Onaylı kaynak kapsamı

Git tabanı `899eb486c876b1bef73df699e1fc4a7079c294c5`. Aday, checkout’tan bağımsız bir dizinde Git arşivi ve daha önce doğrulanan 4R dosya özetleriyle oluşturuldu. `apps/ingest/src/agnobet_ingest/cli.py` checkpoint baytlarıyla alındı. `--engine-mode sequential` reddediliyor ve normal analiz mevcut paralel yolu kullanıyor.

| Checkpoint üstündeki ürün dosyası | SHA-256 |
| --- | --- |
| `apps/ingest/src/agnobet_ingest/config.py` | `096049249a68e2abd579ba975d272a4cb9fcdae11fad2534a39e3897810dd7b2` |
| `apps/ingest/src/agnobet_ingest/persistence.py` | `143d9d75e4786e22fad611df9fe84786eb6135138891304a540cfa21afc3bc2b` |
| `apps/ingest/src/agnobet_ingest/streams.py` | `3cbcd5012e23f80068597c9f0cdd1c6653c86d01d5d3c815d9c919627053ccf5` |

4T ve önceki final teknik kabul, bu 4R ürün dosyalarının gerçek servis kanıtını sağladı. Adaptif kaynak politikası izole lab QA’sına aittir. Yeni bir ürün overlay’i gerekmedi.

Paketlenmeyen ingest modülleri `sequential.py`, `docker_platform.py`, `docker_sequential.py`, `docker_transport.py`, `runtime_bridge.py`, `runtime_lease.py` ve `runtime_quota.py`. Yeni 4R testleri aday kopyasında haricen koşturuldu. Checkpoint’te sürümlenmiş testler, kullanım belgeleri ve örnek konfigürasyonlar mevcut paket sözleşmesine göre alındı. Üç tarihsel RC2 inceleme raporu, yeni çalışma ağacı raporları, `deploy/security-lab/`, özel ortam dosyaları, PCAP’ler ve yedekler paket dışında kaldı.

## Paket bütünlüğü

- ZIP ve temiz açılımda 951 payload yolu ve hash’i doğrulandı. Windows ayrılmış adları, yol geçişi ve büyük/küçük harf çakışması kontrol edildi.
- `uv.lock`, `pnpm-lock.yaml` ve sekiz model dosyası manifestten doğrulandı. Temiz açılımda `uv sync --locked --offline --all-packages` ve `pnpm install --frozen-lockfile --offline` geçti. [Python kaydı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/uv-sync-extracted.log) · [Web kaydı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/pnpm-install-extracted.log)
- PostgreSQL/Redis ve Suricata/Zeek üst imajlarının yerel digest/config ID eşliği ile motor yapılandırma hash’leri doğrulandı. [Manifest](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/source-manifest.json)
- Manifest dahil 952 dosyada tarama yapıldı. Özel anahtar, token kalıbı veya bilinen 11 runtime değeriyle eşleşme bulunmadı. [Secret scan](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/secret-scan.json)
- Tarihsel RC2 ZIP SHA-256 değeri `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` ile eşleşti. Önceki 1.082 dosyanın özetleri ve Git index doğrulandı. [Koruma ve temizlik](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/final-verification.json)

Windows duman testi ve açık yayın kapıları [aday kabul raporunda](V1_WINDOWS_FINAL_RC_ACCEPTANCE.md).
