# AğNöbet v1.0.0-rc.1 — Test matrisi ve checkpoint

## Regresyon

| Koşu | Benzersiz test | Geçti | Fail | Skip |
| --- | ---: | ---: | ---: | ---: |
| Pytest · 7 paket/uygulama ve 5 script test dosyası | 753 | 750 | 0 | 3 |
| Vitest · 33 dosya | 568 | 568 | 0 | 0 |
| Playwright · 13 spec dosyası | 187 | 187 | 0 | 0 |

TypeScript, ESLint, Next.js production build, mypy (167 kaynak), Ruff ve Ruff format denetimi geçti. İlk tam koşuda 44 Python fail, bir Vitest fail ve dört Playwright fail görüldü. İlk ve son koşular ayrı kayıtlar olarak saklandı. Son pytest skip’leri Windows symlink izni ve opt-in CISA KEV/Abuse.ch Feodo ağ kontrolleri.

Axe 4.11.1, 68 sayfa görünümünde sıfır otomatik ihlal raporladı. Klavye/focus etkileşim koşusu, Orbital ölçümü ve 140,9 saniye uzun oturum geçti. Ayrıntılı ölçüler ve test sınırları teslim raporunda. [Faz 4B raporu](V1_PHASE_4B_REPORT.md)

| Alan | Doğrulanan kapsam |
| --- | --- |
| Python API ve sensör | Authentication, CSRF, RBAC, audit, sensor registry, trust, heartbeat ve sentetik loopback mTLS. |
| İşleme | PCAP, stream, idempotency, detektör, korelasyon, vaka, risk ve Orbital API. |
| Araştırma | Intel fikstürleri, ML registry/inference, SHAP, drift ve anomaly. |
| Web | SSR ve route protection, TR/EN, loading/empty/error/retry, anonim/analist/admin izinleri, UTC filtreleri, dar/geniş ekran. |
| Playwright | Login/logout, SOC navigasyon ve kanıt zinciri, vaka yaşam döngüsü, sensör işlemleri, araştırma ekranları, audit/kullanıcı yönetimi, Orbital 3B/statik ve context loss/restore. |
| İzole kurulum ve recovery | 7 Edge smoke, ilk ve ikinci başlangıç, readiness 503 → 200, 0011 → 0012 ve rollback, Redis A–F ve AOF ACL tanılaması. Smoke sayısı ana E2E toplamına eklenmedi. |
| Sınır | Fiziksel mobil GPU, manuel ekran okuyucu, bağımsız Windows hostu ve elektrik kaybı bu koşuda sınanmadı. |

## Checkpoint sırası

İlk beş grubun tam yolları ve commit mesajları Faz 3B listesinde, altıncı grup Faz 4A planında. Her yol ilk geçtiği grupta kalır. Aşağıdaki Faz 4B listesinde de geçen ortak dosyalar son hâlleriyle ilk gruplarına dahil edilir. [Gruplar 1–5](V1_RELEASE_READINESS_CHECKLIST.md#tam-yol-izin-listeleri) · [Grup 6](V1_RELEASE_CANDIDATE_PLAN.md#checkpoint-planı)

1. Faz 1C performans/UTC/başlatıcı, 26 yol.
2. Faz 2A sensör operasyonları, 19 yol.
3. Faz 2B araştırma ML, 16 yol.
4. Faz 3A Yörünge ve ortak kanıt geçişleri, 15 yol.
5. Faz 3B ürün genelinde UX, 11 yol.
6. Faz 4A yerel kurulum ve kurtarma, 7 yol.
7. Faz 4B için önceki 94 yola eklenen benzersiz yollar. Önerilen mesaj `build(v1): integrate rc1 and verify recovery`.
8. Faz 4C Redis kurtarma ve sabit imaj doğrulaması. Önerilen mesaj `fix(v1): verify Redis AOF recovery with R9C ACL`. [Faz 4C raporu](V1_PHASE_4C_REPORT.md)

Toplam 107 benzersiz yol vardır. Önceki 94 yolun 89’u Faz 4A kaynak paketiyle bayt düzeyinde eşleşti. Beş ortak dosya hedefli olarak güncellendi, 13 yol eklendi. Tam gruplandırma ve başlangıç HEAD doğrulaması dış kanıtta `checkpoint-plan.json` dosyasındadır.

Ayrı kullanıcı onayı alındığında değişiklik, hash ve secret taraması aynı HEAD üzerinde yeniden karşılaştırılmalı. Onaylı sıra ile entegre ağaç farklıysa ara gruplar için ilgili bağımlılık ve smoke testleri tekrar çalıştırılmalı. Bu fazda index boş bırakıldı.

## Faz 4B tam yol izin listesi

```text
apps/api/pyproject.toml
apps/api/src/agnobet_api/__init__.py
apps/api/src/agnobet_api/lab_pki.py
apps/api/tests/test_config.py
apps/web/e2e/auth.spec.ts
apps/web/e2e/detections.spec.ts
apps/web/e2e/orbital.spec.ts
apps/web/package.json
apps/web/src/components/orbital/orbital-scene.tsx
apps/web/src/components/overview/overview-view.test.tsx
apps/web/src/lib/env.ts
docs/reports/V1_PHASE_4B_REPORT.md
docs/reports/V1_RC1_OPEN_ISSUES.md
docs/reports/V1_RC1_TEST_MATRIX.md
docs/runbooks/V1_LOCAL_INSTALL.md
docs/runbooks/V1_LOCAL_RECOVERY.md
scripts/v1_local_release.py
uv.lock
```

## Faz 4C tam yol izin listesi

Faz 4B’de doğrulanan 107 yol, Faz 4C’nin dört ilave yoluyla 111 benzersiz yola çıkar. Beş ortak yol güncellendi. Ayrı bir Faz 4C commit’i incelenecekse önceki gruplar için RC1’in doğrulanmış dosya sürümleri, Faz 4C için aşağıdaki yolların son sürümleri esas alınır. İşlem ayrı kullanıcı onayı gerektirir.

```text
docs/reports/V1_PHASE_4C_REPORT.md
docs/reports/V1_RC1_TEST_MATRIX.md
docs/reports/V1_REDIS_RECOVERY_MATRIX.md
docs/runbooks/V1_LOCAL_RECOVERY.md
scripts/test_v1_local_release.py
scripts/v1_local_acceptance.py
scripts/v1_local_rehearsal.py
scripts/v1_local_release.py
scripts/v1_redis_recovery.py
```
