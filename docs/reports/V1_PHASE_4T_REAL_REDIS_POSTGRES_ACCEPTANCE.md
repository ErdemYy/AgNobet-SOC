# AğNöbet v1.0 Phase 4T — Gerçek Redis/PostgreSQL kabulü

**V1 PHASE 4T REAL REDIS/POSTGRES ACCEPTED — G4 PARTIALLY VERIFIED**

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` + başlangıçtaki Phase 4R çalışma ağacı. Kullanıcı onayıyla yalnız bu koşuya ait yeni Redis 8.4.8 ve PostgreSQL 17.6 QA kaynaklarında sentetik veriyle test yapıldı. G4 kalıcılık ve kurtarma için kısmi kabul aldı. Yerel v1.0 ve production **NO-GO**.

**19 hedefli kontrol PASS.** Son mutabakatta 8 benzersiz observation, 17 PostgreSQL hata kaydı, 2 conflict audit kaydı, 20 kaynak stream, 22 consumer group ve 19 DLQ girdisi vardı. 19 DLQ satırından biri doğrudan Lua kontrolünün test girdisiydi. Kalan 18 uygulama DLQ satırı 17 hata kaydıyla eşleşti. AOF testinde aynı kaynak mesajı iki grubun ayrı teslimi olarak iki DLQ satırı üretti, kaynak kimliği tek hata satırında kaldı. Açık PEL, yanlış eşleşen hata/DLQ, çift DLQ teslimi ve FK yetimi sıfır. [Test ve ölçüm matrisi](V1_PHASE_4T_FAILURE_INJECTION_MATRIX.md)

## Redis ve Phase 4R bütünlüğü

- Redis **8.4.8**, AOF açık, `appendfsync everysec`, `maxmemory 64 MiB`, `noeviction`. Varsayılan kimlik kapalıydı. R9C sözleşmesinin bu iş akışına ait QA eşleniğinde health PING, worker stream/Lua ve API okuma çalıştı. Worker’ın ACL/CONFIG ve kapsam dışı key erişimi, API XADD ve health XLEN reddedildi.
- Gerçek ürün Lua betiğinde, aynı teslim için eşzamanlı çağrılar **0 ve 1**, bir DLQ, sıfır PEL verdi. XACK yetkisi eksikliği, XADD yetkisi eksikliği ve yanlış tip DLQ hedefi PEL’i korudu. Ayrı kontrollü Lua fixture’ında önceki yazı sonraki komut hatasına rağmen durdu. Bu sonuç Redis Lua yürütme atomikliği ile komut hatası sonrası yazının kalıcılığını birlikte kanıtlar.
- İki stream’de aynı açık Redis mesaj ID’si iki PostgreSQL hata anahtarı ve birebir DLQ lineage üretti. A işlenirken B kendi PEL’inde kaldı. Eski teslimleri tekrar işlemek veri çoğaltmadı.
- Aynı UUID ve kanonik payload, aynı stream’de ve ayrı stream’de tek observation bıraktı. Aynı UUID ve farklı payload özgün satırı korudu ve conflict audit üretti. DLQ reddinde audit ve hata satırı commit edilmişken PEL kaldı. Başarılı retry sonrasında tek audit, tek hata ve tek DLQ vardı. Tam aynı ham kaynak lineage’ıyla farklı UUID, `uq_obs_source` kısıtında karantinaya gitti.
- Ayrı worker prosesi Redis teslimini aldıktan sonra çıktı. Yeni consumer PEL’i geri aldı, bir observation yazdı ve ACK verdi. Aynı veri tekrar teslim edildiğinde satır sayısı sabit kaldı. AOF fsync bariyerinden sonra kopya ayrı bir Redis sürecine yüklendi. İki grubun cursor, PEL, kaynak ID ve DLQ durumu restore ve yeniden başlatma sonrasında birebir eşleşti.

## PostgreSQL 17.6 ve cross-store sınırı

- `0011 → 0012 → 0011 → 0012` geçti. `ix_detection_signals_event_ids` GIN, valid ve ready. 41 doğrulanmış FK, sıfır yetim. Sentetik observation ile sinyal korundu. Ürün API sorgu handler’ında bilinen event için 1, bilinmeyen event ve kapsam dışı analist için 0 sonuç alındı.
- Gerçek PostgreSQL INSERT, audit ve ertelenmiş COMMIT retleri sırasında ACK/DLQ oluşmadı ve kaynak PEL korundu. Gerçek başarılı PostgreSQL COMMIT veya Redis EVAL/XACK sonrasında test adaptörü yanıtı düşürdüğünde bağımsız sorgular sunucu sonucunu ayırdı. Retry sonunda özgün observation, tek hata/audit etkisi ve doğru DLQ/PEL durumu korundu. Karma batch’te geçerli kayıt kaldı, FK’si olmayan kayıt ve hatalı envelope karantinaya gitti.
- Ürün kodu değiştirilmedi. İlk sentetik fixture’ın provenance alan adı düzeltildi. İlk worker kesintisi denemesinde test taşıyıcısı OCI exec başlangıç hatası verdi. Taze sentetik stream’de alt süreç beklenen çıkış koduyla kapandı ve yeni worker PEL’i geri aldı. İlk deneme kayıtları ham kanıtta duruyor. Değişen ürün kodu olmadığı için hedefli mock pytest, Ruff ve mypy yeniden çalıştırılmadı. Önceki 22 PASS tarihsel kanıttır. [Phase 4R regresyonu](V1_REDIS_IDENTITY_REGRESSION_EVIDENCE.md)

## Kalan G4 işleri

Phase 4T’nin kapattığı kapsam izole gerçek persister, R9C benzeri worker ACL/Lua, iki kimlik vakası, PostgreSQL 17.6 migration ve hedefli crash/replay sınırıdır. Redis AOF kabulü bu koşudaki geçici depoda ayrı süreç restore ve restart’ını kapsar. Docker/host güç kaybından sonra kalıcı volume kurtarma, Docker PostgreSQL 17.6 için ayrı instance dump/restore, yönetimli DLQ replay ve detector/correlator incident/evidence zinciri **NOT RUN**. Canlı geçiş ve canlı veri bütünlüğü kabulü ayrı yetki gerektirir.

Sonraki en küçük G4 kabulü, yeni izole PostgreSQL 17.6 kaynak ve restore instance’ı ile sentetik `0012` dump/restore sonrası şema, rol, sequence ve exact satır mutabakatıdır. Yeni kapsam yalnız sahipliği doğrulanmış QA kaynaklarına ayrılmalı. [Yürütme planı](V1_REAL_SERVICE_ACCEPTANCE_EXECUTION_PLAN.md)

Temizlik, başlangıç/son envanteri ve korunan dosya SHA-256 kanıtı kaynak raporunda. [QA kaynakları ve koruma](V1_PHASE_4T_QA_RESOURCE_AND_PROTECTION.md)
