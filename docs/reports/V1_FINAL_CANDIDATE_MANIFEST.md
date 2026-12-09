# AğNöbet v1.0 final aday manifesti

**Kapsam önerisi · paket onayı bekliyor.** Kaynak tabanı `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş Git index. Yerel QA kimliği `a8e9f5e5bc4940b5bd71f1a36a4c405d`. Aday ID, ZIP, paket SHA-256 ve aday SBOM henüz yok.

| Kaynak kararı | Kapsam |
| --- | --- |
| Önerilen ürün değişikliği | `streams.py` içindeki persister DLQ/ACK ve scope kontrolü. Gerçek Redis/ACL ve cross-store kabulü açık. |
| A-min kapsamında önerilen | Mevcut `cli.py` ve `sequential.py` birlikte. Üst düzey import iki dosyayı bağlar. `sequential.py` var olan engine/normalize/PCAP modüllerini kullanır. Gerçek ardışık CLI çıkışı 3 / `sequential_runner_unavailable`. Varsayılan paralel seçim hedefli testte korundu. |
| Beklemede | `docker_sequential.py`, `docker_platform.py`, `docker_transport.py`, `runtime_bridge.py`, `runtime_quota.py`, `runtime_lease.py`. CLI başlangıcı bu altı modülü bağlamıyor. Guest, quota, lease ve motor pilotu bekliyor. |
| QA | 4Q'nun 5 test/worker yolu ve iki DLQ test dosyası QA kapsamı. Tarihsel 9 lab yolu bağımsız laboratuvar kapsamı. |
| Doküman ve kanıt | Tarihsel 82 doküman inceleme kapsamında. Dört 4Q dışlama yolu, QA çıktıları, hosta özgü kanıtlar, env dosyaları ve Golden paket dışında. Dağıtım belgesi seçkisi onay bekliyor. |

108 overlay yolu ve SHA eşleşti. Mevcut paketleyicide salt okunur yol seçimi `working_tree_contains_unreviewed_paths` verdi. Son izin listesi, gizli bilgi taraması, imaj ve dependency integrity, SBOM ve final regresyon onaylı aday kimliğine bağlanacak. RC2 ZIP 951 üye ile doğrulandı. Sekiz model pini SHA referansıyla eşleşti.

| Sabit | Güncel kanıt |
| --- | --- |
| `uv.lock` | `64c6343758538bc2e21aa7957ec965ad52408cfef13e63929991780e9a986ce0` |
| `pnpm-lock.yaml` | `32e518e06351969868c1ca40c6afe156185befa8b27142ce876b9d7d82157fff` |
| RC2 ZIP | `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` |
| Golden PCAP | `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` |
| PostgreSQL | `0011 → 0012` soy bağı ve PostgreSQL 17.12 Windows QA doğrulandı. 17.6 ürün profili ve canlı kesim bekliyor. |
| Redis | Ürün referansı 8.4.8 / R9C. Lua kodu Redis 7+ tabanlı. Gerçek ACL ve recovery açık. |
| Motor | Suricata 8.0.8 ve Zeek 9.0.1 mevcut pinleri. Taze OCI/config eşliği bekliyor. |

Ham dosya seçimi ve değişiklik SHA'ları QA kökünde. Dokuz hedefli mock ile ayrı PostgreSQL ve UI kapsamları geçti. Final regresyon NOT RUN. PostgreSQL penceresinde 7.810–8.008 MiB kullanılabilir RAM, en fazla %23 CPU, yaklaşık 155 MiB örneklenen QA working set tepesi ve 177,9 GiB disk. Docker kaynakları kullanılmadı. Canlı kaynaklarda işlem yapılmadı. QA kalıcı verisi ayrı dizinde ve durdurulmuş durumda. **11 P0, 5 P1, 3 P2 açık. G1 UNVERIFIED, G8 BLOCKED.** [Kaynak seçenekleri](V1_FINAL_CANDIDATE_SCOPE_APPROVAL.md) · [Kapı kararı](V1_FINAL_RELEASE_GO_NO_GO.md)
