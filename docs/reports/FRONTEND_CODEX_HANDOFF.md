# Frontend Codex Handoff — Önceliklendirilmiş AğNöbet SOC Görevleri

Son güncelleme: 7 Aralık 2026

Mevcut Next.js frontend derlemesi (`tsc --noEmit` + `next build`) ve tüm temel SOC ekranları (`/overview`, `/live`, `/telemetry`, `/detections`, `/incidents`, `/incidents/[id]`, `/orbital`, `/sensors`, `/sensors/[id]`, `/admin/users`, `/admin/audit`, `/model-lab`) yeni yerel Windows SOC backend motoruyla (`soc_engine.py` + `server.py`) doğrudan çalışmaktadır.

Antigravity frontend koduna dokunmamıştır. Aşağıdaki görevler, backend'e yeni eklenen uzun DDoS Shadow Mode replay vakası (`ddos_friday_extended`), dinamik ısınma/değerlendirme alanları ve standart yetenek durumu (`capabilityStatus`) rozetlerinin arayüzde görünür kılınması için Codex'e öncelik sırasıyla bırakılmıştır.

---

## P1 (Yüksek Öncelik) — Uzun DDoS Shadow Mode Replay (`ddos_friday_extended`) ve Geçiş Zaman Çizelgesi

- **Dosya yolları:**
  - `apps/web/src/components/windows-live/replay-panel.tsx`
  - `apps/web/src/components/windows-live/ddos-shadow-card.tsx`
  - `apps/web/src/lib/ddos-shadow.ts`
  - `apps/web/src/i18n/ddos-shadow.ts`
- **Backend durumu:** Hazır ve test edildi (`GET /api/v1/windows/replay` + `POST /api/v1/windows/replay` `{ "case": "ddos_friday_extended" }`).
- **Yeni API sözleşmesi:**
  - `GET /api/v1/windows/replay` içindeki `cases` nesnesinde mevcut `portscan`, `dos`, `ddos` anahtarlarına ek olarak doğrulanmış `ddos_friday_extended` anahtarı gelir (`sha256`, `sourceArtifactSha256`, `warmupWindows: 12`, `evaluationWindows: 69`, `windowSeconds: 5`, `name_tr`, `name_en`).
  - `POST /api/v1/windows/replay` yanıtı `ddosShadow` nesnesine ek olarak:
    - `ddosShadow.minWarmupWindows` (sayı, `12`)
    - `ddosShadow.evaluationState`: `"warming_up" | "ready_awaiting_evaluation" | "evaluated"`
    - `ddosShadow.capabilityStatus`: `"live_research_shadow" | "offline_research"`
    - `transitions` (ve `ddosShadow.transitions`): sıralı kilometre taşı dizisi (`first_warmup`, `baseline_ready`, `first_evaluated`, `first_candidate`, `peak_score`; her öğede `sequence`, `milestone`, `timestamp`, `target`, `baselineReadiness`, `abstentionReason`, `score`, `threshold`, `candidate`, `evidenceRef`).
- **Beklenen UI davranışı:**
  1. `cases.ddos_friday_extended` mevcutsa replay panelinde dördüncü düğme olarak göster (TR/EN `name_tr`/`name_en`), mevcut 3 kısa vakayı koru.
  2. `ddosShadow.minWarmupWindows` değerini sabit `12` yerine API'den oku (yoksa `12` yedeğini koru).
  3. `ddosShadow.evaluationState === "ready_awaiting_evaluation"` olduğunda "Baseline hazır — ilk değerlendirme penceresi bekleniyor" mesajını doğrudan bu alandan sür.
  4. `transitions` dizisi doluysa kompakt bir geçiş listesi göster (ilk ısınma → baseline hazır → ilk skor → ilk gölge aday → tepe skor; her satırda gerçek `windowSha256` / `inputSha256` kopyalama desteği).
  5. `alertsGenerated: 0` ve `incidentsGenerated: 0` güvencesi her zaman görünür kalsın.
- **Doğrulama:** `pnpm.cmd --dir apps/web exec tsc --noEmit`, `pnpm.cmd --dir apps/web build`, ilgili Vitest testleri ve `node deploy/professional-live/acceptance.cjs <extracted> <qa>`.

---

## P2 (Orta Öncelik) — Standart Yetenek Durumu (`capabilityStatus`) Rozetleri

- **Dosya yolları:**
  - `apps/web/src/components/windows-live/replay-panel.tsx`
  - `apps/web/src/components/windows-live/model-lab.tsx`
  - `apps/web/src/components/windows-live/live-network.tsx`
- **Backend durumu:** `soc_contract.py` her `socEvent` nesnesine `capabilityStatus` alanını ekler:
  - `verified_live` (Doğrulanmış canlı tespit)
  - `live_research_shadow` (Canlı araştırma / Shadow Mode)
  - `offline_verified` (Çevrimdışı doğrulanmış tespit)
  - `offline_research` (Çevrimdışı araştırma tahmini)
  - `ids_signature` (İmza/IDS kaynaklı bulgu)
  - `demo` (Demo)
  - `unknown` (Yetersiz kanıt / Unknown)
- **Beklenen UI davranışı:**
  - Her kanıt kartında `socEvent.capabilityStatus` alanını yerelleştirilmiş (TR/EN) açık bir rozetle göster.
  - `live_research_shadow`, `offline_research` ve `demo` kaynaklarının canlı üretim alarmı olmadığını görsel olarak net ayır.

---

## P3 (Düşük Öncelik — Mevcut UI Hatasız) — Canlı Akış Kapanış / Kapasite Sayaçları Özeti

- **Dosya yolu:** `apps/web/src/components/windows-live/live-network.tsx`
- **Backend durumu:** `GET /api/v1/windows/live` yanıtındaki `featureBreakdown`, `capacityTelemetry` ve `targetWindows` alanları hazırdır.
- **Beklenen UI davranışı:**
  - `capture-flow-counters` içinde `featureBreakdown.vectorsPerSecond`, `capacityTelemetry.flowTableEvicted` ve `capacityTelemetry.featureCapacityDrops` sayaçlarını mevcut `data-testid` değerlerini bozmadan özetle.
