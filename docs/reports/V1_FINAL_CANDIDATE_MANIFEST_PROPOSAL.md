# Final aday manifesti — Onay öncesi şema

3 Aralık 2026 · `approval.state = proposed`. Bu şema ve SHA-256 envanteri hazırlık artefaktıdır. Candidate ID, dağıtım kapsamı, commit ve final arşiv henüz atanmadı.

| Alan | Önerilen kayıt ve durum |
| --- | --- |
| `candidate_id` / `git_commit` | ID onaydan sonra. Başlangıç commit `899eb486c876b1bef73df699e1fc4a7079c294c5`, branch ve tree ayrı. |
| `overlay[]` / `overlay_manifest_sha256` | Path, tracked/untracked state, SHA-256, önceki faz, product/test/documentation/lab, inclusion/exclusion, kanıt, risk. Öneri tabanı 92 yol. Yalnız ayrı onaylı allowlist final manifestte. |
| `dependency_locks` | `uv.lock` ve `pnpm-lock.yaml` tam SHA, kilitli araç ve platform sürümleri. |
| `engine_images[]` | Motor, platform, OCI manifest digest, config ID, binary sürümü, ruleset hash, imaj kaynağı ve hedef ölçüm tarihi. RC2 pin’leri referans; final alanlar unverified. |
| `models[]` / `fixtures[]` | Rol, SHA-256, beklenen boyut, model sürümü; Golden provenance, paket sayısı, kaynak sınırı. Paket kapsamı ayrı onay. |
| `migration` / `redis` | Source revision 0011 tarihsel, aday head 0012, izole/canlı kanıt ayrı. Redis 8.4.8/R9C, target OCI ve ACL kanıtı, ACK/PEL/DLQ recovery. |
| `test_matrix[]` / `required_runtime` | Aday ID, kanıt hash, fixture ve ortam ID, sonuç ve tarih; host/guest admission, engine/VM, izolasyon, bağımsız Windows, erişilebilirlik. |
| `excluded_files[]` | Repo dışı QA, secrets, credentials, canlı PCAP/yedek/rollback/cache, kişisel geçici kanıt ve lab kapsamı varsayılan hariç. `runtime_lease_worker.py` QA helper; testlerin paket rolü ayrı. |
| `approval` / `rollback` | Onay sahibi, kapsam, tarih, ayrı kaynak ve yayın kararı; eski aday, restore, abort/uzlaştırma kanıtı. |

Önerilen taban B checkpoint. C’den ürün kodu ve testleri inceleme listesine al. Platform/adapter/quota/lease kodunun final kaynakta yer alması ile ardışık özelliğin etkinleştirilmesi ayrı kararlar. Çalıştırma kapıları bu taslakla açılmaz. [92 yolun SHA-256 envanteri](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4p-master-19d57b37009444fa85ff4ac12ad839a4/overlay-inventory.json) · [Paket sözleşmesi](../../scripts/v1_local_release.py) · [Pilot kararı](V1_PHASE_4MA32_REAL_PILOT_DECISION.md)

