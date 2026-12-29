# AGENTS.md — AğNöbet ajan çalışma kuralları

Bu depo bir mezuniyet projesidir (v1.6.0, `main`) ve AğNöbet 2.0 olarak `v2/foundation` dalında geliştirilmektedir. Bu dosya kodlama ajanları (Claude Code ve diğerleri) içindir.

## Önce oku
1. `PROJECT_STATE.md` — şu anki durum
2. `HANDOFF.md` — son oturumun bıraktığı yer
3. `TASKS.md` — sıradaki işler
4. `docs/v2/` — mimari, sözleşmeler, güvenlik, tasarım, ML planı
5. `apps/web/AGENTS.md` — Next.js 16 sürümü standart değil; kod yazmadan önce `node_modules/next/dist/docs` oku

## Değişmez kurallar
* `main` dalına doğrudan commit veya otomatik merge yok. Birinci dönem projesi korunur.
* Sahte API, rastgele istatistik, uydurma saldırı, uydurma test sonucu veya model başarı oranı yok. Tasarım fixture'ı yalnız testlerde veya **DEMO** etiketiyle.
* Veri kaynakları ayrı: `real_live`, `isolated_lab`, `offline_replay`, `research`. Tek sayaçta karıştırılmaz.
* Güvenlik mekanizmaları (CSP, CSRF, RBAC, denetim, Host izin listesi, canlı yakalama yetkilendirmesi) gerekçesiz kaldırılmaz. Ayrıntı: `docs/v2/SECURITY_REQUIREMENTS.md`.
* Otomatik ağ engelleme varsayılan kapalı; müdahale için RBAC + onay + kapsam + denetim + geri alma.
* LLM karar vermez, eylem başlatmaz; yalnız atıflı açıklama üretir.
* Doğrulanmamış ML modeli gölge modda kalır (`docs/v2/ML_VALIDATION_PLAN.md`).
* Yetkisiz ağlarda tarama/yakalama/müdahale yok.
* Yeni bağımlılık: uyumluluk, lisans, güvenlik, boyut kontrolü + gerekçe.
* Her değişiklikten sonra ilgili testler; başarısız veya çalıştırılamayan testler dürüstçe raporlanır. Fiziksel ağ/Npcap testleri yapılmadıysa yapılmış gibi yazılmaz.
* `USER_VISUAL_ACCEPTED` ve `PRODUCTION_READY` kararlarını yalnız kullanıcı verir.

## Komutlar
```
pnpm --filter web typecheck
pnpm --filter web lint
pnpm --filter web test
pnpm --filter web build
node scripts/v2_contrast.mjs
cd deploy/professional-live && python -m pytest . -o addopts="--import-mode=prepend"
```
E2E (`pnpm --filter web e2e`) ve ana API pytest PostgreSQL/Redis gerektirir (Docker).

## Kod haritası
`graphify-out/graph.json` varsa önce `graphify query "<soru>"`; kod değişikliğinden sonra `graphify update .`.
