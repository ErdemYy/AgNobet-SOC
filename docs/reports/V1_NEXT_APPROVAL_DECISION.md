# Sonraki onay kararı

3 Aralık 2026 · **Önerilen ilk karar, aday kaynak kapsamını onaylamak.** Bu karar bir canlı çalıştırma yetkisi değildir.

| Kullanıcı kararı | Gerekli girdi | Onay sonrası ilk sınırlı çıktı |
| --- | --- | --- |
| Final aday kaynak kimliği | B checkpoint üzerine C’den hangi ürün, test, belge veya lab dosyaları alınacak? Ardışık mock-only hazırlık kaynakta mı kalacak, özellik hangi koşullarda etkinleşecek? | Tam path allowlist, SHA/envelope ve P0 kanıt sahipliği. Paket veya Git işlemi için ayrı sonraki onay. |
| Bağımsız Windows | İkinci PC/VM takma adı, yetkili operatör, Docker/WSL/bağımsız disk ve kaynak, izinli dependency erişimi. | Orijinal RC2 checksum ve hedef preflight. Son aday farklı kimlikte ayrıca tekrar. |
| PG canlı pencere | Güncel kapsam ve rollback yetkisi, ayrı boş restore ve kararlı 2 GiB. | Kimlik/admission ve read-only yazıcı/lock baseline. Güncel şifreli backup ve restore geçmeden DDL yok. |
| Gerçek pilot / kota / lab | 4/3 GiB pilot ve ayrı 6 GiB lab admission, güvenilir guest, izole mount ve hedef pin’leri. | Yetkili salt okunur telemetry, sonra ayrı izole kabul. Phase 4N ancak 4M runtime ve ayrı offline onay sonrası. |
| Yeni final RC ve yayın | Sabit manifest, aynı aday regresyonu, bağımsız hedef ve geri dönüş. P0 kapanışı ve P1 kararları. | Önce ayrı RC oluşturma onayı. Resmî yayın kararı bundan sonra bağımsız GO/NO-GO olarak kaydedilir. |

Bu incelemede aday oluşturma, Git checkpoint/commit, canlı servis veya motor yürütme, 4N, akademik sunum, paket ve yayın yapılmadı. **Yerel v1.0 NO-GO. Production NO-GO.**

[Manifest önerisi](V1_FINAL_CANDIDATE_MANIFEST_PROPOSAL.md) · [Kuyruk](V1_REMAINING_EXECUTION_QUEUE.md) · [Birleşik inceleme](V1_PHASE_4P4_CONSOLIDATED_CLOSURE_REVIEW.md)

