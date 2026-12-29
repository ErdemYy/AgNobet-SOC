# MASTER-14D · MASTER-12 ile birleştirme notu

28 Aralık 2026. **Birleştirme yapılmadı.** İki dalın ucu karşılaştırıldı ve git'in deneme birleştirmesi (`merge-tree`, hiçbir dala yazmaz) çalıştırıldı.

| | MASTER-14D | MASTER-12 |
|---|---|---|
| Dal | `master-14d/ai-improvements` | `master-12/device-inventory` |
| Uç | bu belgenin commit'i | `82e2d41` |
| Ortak ata | `36543c5` | `36543c5` |

## Hazır mı?

**Kod olarak evet; karar ve son test sizde.** Yalnız iki dosya çakışıyor, ikisinde de iki tarafın satırları birlikte kalır. Birleşmiş kod hiç derlenmedi veya test edilmedi; bu yapılmadan "hazır" sayılmamalıdır.

| Dosya | Çözüm |
|---|---|
| `deploy/professional-live/build.py`, `RUNTIME_MODULES` | `ai_research.py`, `ai_replay.py`, `ai_replay_run.py`, `ai_replay_worker.py` **ve** `device_memory.py`, `router_clients.py`, `network_watch.py`, `device_kinds.py` |
| `deploy/professional-live/server.py`, `ON_THE_PC` | Tek listede: `TRIALS + "/run"`, `TRIALS + "/cancel"`, `PLAYBACK + "/start"`, `PLAYBACK + "/control"`, `"/ml/shadow/research/start"`, `DEVICES + "/settings"`, `DEVICES + "/forget"` |

`apps/web/src/app/akis.css` kendiliğinden birleşiyor (MASTER-12 "Devices", 14D "replay" bölümü). Öteki ortak dosya yok.

**`ON_THE_PC` güvenlik listesidir.** Bir satır unutulursa tablet, bilgisayarda yapılması gereken bir işi yapabilir. Birleştirmeden sonra tablet oynatma, araştırma izni ve cihaz hafızası isteklerinin hepsinde 403 almalı.

## Adımlar

1. Temiz bir çalışma kopyasında ikisini birleştirin, yukarıdaki iki çakışmayı çözün.
2. Önce: `test_ai_replay`, `test_ai_research`, `test_ai_shadow_runtime`, `test_network_environments`, `test_network_inventory`, `test_device_memory`, `test_tablet_link`, `test_build_runtime_modules`.
3. Sonra bütün takımlar: Windows sunucusu, araştırma, servisler, Vitest, TypeScript, ESLint, iki Playwright takımı.
4. `graphify update .`, yeni sürüm numarası ve yeni paket. MASTER-12'nin arayüzü sunucusuyla birlikte paketlenmelidir.
5. **Araştırma kanıtı yenilenmeli:** `server.py` ve paket değiştiği için `research_permit tests` yeni pakette bir kez daha koşulmalı.

MASTER-12'nin kendi notu: `MASTER_12_INTEGRATION_HANDOFF.md` (o dalda).

## Sözleşmeler

- Yeni: `agnobet-replay-v1`; `GET /api/v1/ml/replay`, `POST …/start`, `POST …/control`. Var olan bir sözleşme değişmedi.
- Araştırma izninin on bir koşulu ve sınırları aynı. `ai_explain.py` değiştiği için rc.11'e ait kanıt bu kodda geçerli sayılmaz; bu bilerek böyledir.
- `PINNED_MODELS` boş; sekiz kuralın kodu ve eşikleri değişmedi.

## Birleştirmeyi ne zaman?

Öneri: 6 Ocak sunumunda **rc.12** kullanın, birleştirmeyi sunumdan sonraya bırakın. Birleşik sürüm yeni bir paket ve baştan bir test turu ister. Cihaz ekranını da göstermek istiyorsanız birleştirme en geç 3 Ocak'ta bitmelidir.
