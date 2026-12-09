# AğNöbet — Sanal Lab Sağlamlaştırma, Kaynak Bütünlüğü ve SOC İyileştirme Raporu

Tarih: 2026-12-08 · Kapsam: yalnızca kod düzeltmeleri, offline testler ve arayüz.
Bu çalışmada **hiçbir fiziksel ya da sanal yakalama başlatılmadı**, loopback lab taraması tekrar çalıştırılmadı, saldırı/flood üretilmedi.
Tüm doğrulama sentetik paketlerle (bellekte üretilip doğrudan boru hattına verilen) ve sahte (mock) yakalama süreçleriyle yapıldı.
Rapor gerçek IP, bağdaştırıcı GUID'i, port veya bağlanabilir uç nokta kimliği içermez.

---

## 1. Kaynak ayrımı düzeltildi mi?

**Evet.** Beş kaynak artık uçtan uca ayrı tutuluyor: `live` (yetkili fiziksel), `lab_live` (izole sanal lab), `offline_replay`, `lab_simulation`, `research`.

| Katman | Değişiklik |
|---|---|
| Yakalama (`capture.py`) | Yeni `capture_source()`; lab oturumunda `lab_live`, aksi halde `live`. `status()` artık `captureSource` döndürüyor; boşta `None` (kaynak iddiası yok). `reset()` önceki oturumun DDoS gölge dedektörünü temizliyor. |
| Dedektör / sinyal (`live_ids.py`) | Boru hattı yalnızca `live`, `lab_live`, `offline_replay`, `lab_simulation` kabul ediyor; bilinmeyen kaynakta `ValueError`. |
| Alarm (`live_alerts.py`) | `ALERT_SOURCES = live / lab_live / offline_replay`. `research`, `lab_simulation`, boş, `None`, `LIVE`, `physical` → `rejected_source`; canlı sayaçlara hiç dokunmuyor. |
| SOC sözleşmesi (`soc_contract.py`) | `SOURCES` içine `lab_live` eklendi. Yeni yetenek durumu `lab_research_shadow`. `lab_live` olay, `verified_live` istense bile `lab_research_shadow` olarak işaretleniyor. Bilinmeyen kaynak reddediliyor. |
| Olay / kanıt / API | Lab alarmından doğan sinyal ve olay `origin = lab_live`; kanıt zinciri `virtual_lab_capture`. |
| Arayüz | Ayrıştırıcılar (`parseIdsStatus`, `readDdosShadow`, orbital ayrıştırıcısı) tanımadıkları kaynağı reddediyor veya `null` kabul ediyor; hiçbir belirsiz kaynak "canlı" olarak gösterilmiyor. |

Yeni test dosyası `deploy/professional-live/test_source_integrity.py` (9 test) şunları kanıtlıyor:
- Lab, replay ve bilinmeyen kaynaklar canlı sayaçlara, canlı sinyal özetine ve canlı olay özetine girmiyor (`live.total == 0`).
- Uçtan uca API görünümünde lab alarmı `lab_live` kalıyor; ham lab adresleri çıktıda yok.

## 2. DDoS lab pencereleri doğru etiketleniyor mu?

**Evet, gerçek bir hata düzeltildi.**

- **Bulunan hata:** `flow_features` açıkken lab oturumunun DDoS Gölge Modu pencereleri `live` olarak etiketleniyordu. Gölge dedektörü `self.lab` belirlenmeden ve sabit `source="live"` ile oluşturuluyordu.
- **Düzeltme:** Dedektör artık oturum başında `capture_source()` ile oluşturuluyor. `ddos_relative_window.py` kaynağı doğruluyor (`live`, `lab_live`, `offline_replay`).
- **Özet alanları:**
  - `capabilityStatus` sırasıyla `live_research_shadow`, `lab_research_shadow` veya `offline_research` oluyor.
  - Yeni `physicalNetwork` alanı yalnızca `live` için `true`.
- **Gölge Modu hiçbir koşulda alarm veya olay üretmiyor:** `alertsGenerated: 0`, `incidentsGenerated: 0`. Bu, testlerde her kaynak için doğrulanıyor.
- **Ardışık oturum testi:** Önce fiziksel, sonra lab oturumu açılınca lab oturumu fiziksel etiketi devralmıyor.
- **Eski kodda başarısızlık:** Test, eski kodda başarısız olduğu kontrol edilerek eklendi.

Arayüzde `SANAL LAB · FİZİKSEL DEĞİL` etiketi gösteriliyor. `readDdosShadow` lab penceresini "canlı" olarak, canlı pencereyi de "lab" olarak okumayı reddediyor.

> Not: Kaynak ağaçta `flow_features` kapalı (CICIDS değerlendirme dosyası yok). Bu yüzden DDoS gölge yolu yalnızca sentetik/mock testlerle doğrulandı, canlı veya lab oturumunda **çalıştırılmadı**.

## 3. Alarm ve kanıt bütünlüğü

Önceki görevde düzeltilen iki hata (kanıt örneği penceresi ve birleştirme tutarlılığı) tüm dedektörlere yayılan testlerle korunuyor. Yeni dosya `test_evidence_integrity.py` (18 test):

- **Örneklerin kendi penceresinde kalması:**
  - Altı senaryoda trafik bir sonraki pencereye taşacak şekilde sürdürülüyor: dikey ve yatay port taraması, SSH kaba kuvvet, DNS tünelleme, beacon, tek kaynaklı flood.
  - Her örneğin zamanı ve paket indeksi sinyalin `window` ve `packetIndexRange` sınırları içinde.
  - Etiketli senaryo PCAP'i de aynı şekilde kontrol ediliyor.
- **Birleştirme (merge):**
  - Orta → yüksek yükseltmesinde alarm tek ve tutarlı bir temsilci pencere taşıyor: severity, confidence, window, metrics, conditions, reason, evidence hep yüksek pencereden geliyor.
  - `firstSeen` ilk, `lastSeen` son pencereden geliyor; `occurrences = 2`, `evidenceRefs` her iki pencereyi sırayla içeriyor.
  - Düşük şiddet yüksek şiddeti bozmuyor.
- **Sıra dışı pencere:** `lastSeen` geriye gitmiyor.
- **Dedup ve cooldown:**
  - Aynı kanıt `duplicate_evidence` sonucunu veriyor ve sayaç artmıyor.
  - Cooldown içinde `merged`, dışında yeni alarm (`alerted`).
- **Örnek bütçesi:** `EVIDENCE_SAMPLES` aşılmıyor.

Dürüst not: Eski örnekleyici ile bu testlerin yalnızca **port taraması (dikey/yatay) ve senaryo PCAP** durumları başarısız oluyordu. 5 sn tolerans penceresi (grace) sadece PortScan'de var. Grace = 0 olan diğer dedektörlerde sızıntı yoktu; o testler gerileme bekçisi (invariant) olarak duruyor.

## 4. Yüksek / orta seviye testleri

Deterministik PortScan eşik testleri eklendi (eşikler değiştirilmedi: `MIN_PORTS = 20`, `HIGH = 100`):

| Yoklanan port | Beklenen | Sonuç |
|---|---|---|
| 19 | alarm yok | PASS |
| 20 | medium | PASS |
| 99 | medium | PASS |
| 100 | high | PASS |
| 400 | high | PASS |

- Güven değeri genişlikle birlikte monoton artıyor ve en fazla 0.95.
- %20 yanıtlı (8/40) yoklama hâlâ orta seviye; 9/40 bastırılıyor.
- Yatay taramada 19 → yok, 20/99 → medium, 100 → high.

**Önemli:** Yüksek seviye **yalnızca deterministik offline testlerde** doğrulandı. Önceki izole lab kabulünde canlı olarak yalnızca orta seviye gözlendi. Yüksek seviyenin canlı/lab ortamında kabul edildiği **iddia edilmiyor**.

## 5. Detections ve yakalama ekranları düzeltildi mi?

**Evet.**

- **Detections:**
  - Yeni `OriginBadge`: `lab_live` için "Sanal lab (izole)", `live` için "Canlı IDS", `offline_replay` için "Offline replay" rozeti. Sentetik lab kayıtları eski Laboratuvar rozetini koruyor; türetilmiş kayıtlar rozetsiz.
  - Özet satırına sıfırdan büyükse kaynak bazlı sayılar eklendi (`summary-origin-*`).
  - Sinyal detayında kaynağı açıklayan not var: lab_live için "Fiziksel ağ değildir; canlı tespit sayılmaz".
- **Incidents:** Aynı rozet kuralı liste ve detay görünümünde; özet satırında kaynak dökümü.
- **Canlı Ağ kartı:**
  - Fiziksel bağdaştırıcı ile izole sanal lab yakalaması ayrı etiketli: `capture-scope` çipi, `ids-capture-source` ("Fiziksel bağdaştırıcı" / "Sanal lab (izole)" / "Offline replay").
  - Lab penceresinde DDoS kartı `lab_live` ile okunuyor.
- **`stopped` çevirisi:** Yakalama kartı ham `stopped` yerine yerelleştirilmiş durum gösteriyor (TR "Durduruldu", EN "Stopped"). Etiket "Canlı yakalama" → "Yakalama", çünkü kaynak lab da olabilir.
- **Kart taşması:**
  - Metin değerli kartlar `is-text` sınıfıyla daha küçük yazı ve satır kaydırma kullanıyor.
  - Izgara `sm:grid-cols-2 xl:grid-cols-4` oldu.
- **Gerçek alarmlar ve araştırma gözlemleri ayrı:**
  - Gölge gözlemleri "Shadow observations (not alerts)" bölümünde.
  - Bildirimler yalnızca `live` kaynaklı yeni alarmlarda tetikleniyor; lab_live bildirim üretmiyor.
- **Sahte kart yok:** Boş durumda dürüst boş durum gösteriliyor; yer tutucu alarm üretilmiyor.

## 6. Orbital lab topolojisi

- **0 düğüm nedeni:** Canlı/lab/replay sinyallerinin motor olayı yok, yalnızca `evidence_rows` (maskeli örnekler) var. `visualization_observations` sadece `self.events` okuyordu.
- **Düzeltme:** Bir olay (incident) seçildiğinde o olaya bağlı alarm örnekleri gözlem olarak ekleniyor:
  - Uçlar maskeli (`src_class`/`dst_class = masked`).
  - Kaynak etiketli (`origin = lab_live`), `is_synthetic = false`.
  - Çalıştırma ve sensör kimlikleri deterministik UUID; rastgele değil.
  - Şiddet, sensör, protokol ve zaman filtreleri uygulanıyor.
- **Genel (olaysız) topoloji:** Canlı veya lab satırı karıştırılmıyor.
- **Coğrafya:** `unavailable`. Rastgele coğrafi yerleşim yok, sahte düğüm yok, 3B yeniden tasarım yok.
- **Arayüz:**
  - Alarm örnekleri ayrı bir kanıt satırı (`orbital-alert-sample`) olarak gösteriliyor.
  - Kapsam notu (`orbital-alert-scope`) var, kaynaklar etiketli listeleniyor.
  - Ayrıştırıcı, maskeli satırı yalnızca alarm kanıtıysa ve iki ucu da maskeliyse kabul ediyor.
- **Sıfır durumu:** Olay seçilmemişse ve gözlem yoksa açıkça gösteriliyor.

Test: `test_orbital_shows_lab_incident_evidence_masked_and_source_labelled` ve `orbital.test.ts` içindeki "live and lab alert samples" testleri.

## 7. Offline üretim derlemesi

**Düzeltildi.**

- **Sorun:** `next/font/google` derleme sırasında JetBrains Mono, Outfit ve Poppins'i indirmeye çalışıyordu; internetsiz derleme başarısız oluyordu.
- **Çözüm:** Fontlar yerel olarak barındırılıyor. Yeni dosya indirilmedi.
  - Projenin yerel derleme önbelleğinde (`.next/dev/static/media`) zaten bulunan, değiştirilmemiş latin ve latin-ext WOFF2 alt kümeleri `src/app/fonts/` altına kopyalandı. Bu 12 dosya toplam yaklaşık 150 KB; hepsinin `wOF2` imzası kontrol edildi.
  - `src/app/fonts.css`, `next/font`'un ürettiği `@font-face` tanımlarını aynı `unicode-range` değerleriyle ve ölçü ayarlı yedek fontlarla (`Poppins Fallback` vb.) yeniden kuruyor.
  - CSS değişken adları (`--font-poppins`, `--font-outfit`, `--font-jetbrains`) aynı kaldı; tipografi korunuyor.
  - `layout.tsx` içinden `next/font/google` kaldırıldı.
- **Lisans:** Üç font da SIL Open Font License 1.1. `src/app/fonts/FONTS-LICENSE.md` telif ve lisans bilgisini veriyor. Proje dışına dağıtımdan önce OFL tam metninin (`OFL.txt`) bu klasöre eklenmesi gerekiyor; çevrimdışı bir kopyası bulunamadığı için eklenmedi.
- **Doğrulama:**
  - `HTTPS_PROXY` / `HTTP_PROXY` kapalı bir porta yönlendirilerek `next build` çalıştırıldı (yeni `.next-phase5c-<12hex>` dizini). Derleme başarılı (çıkış 0) oldu.
  - Çıktıda `fonts.googleapis` / `fonts.gstatic` referansı yok; 12 woff2 paketlendi.
  - CSP `font-src 'self'` ile uyumlu.
  - Derleme dizini sonradan silindi.
- **Sınır:** Bu, makineyi tamamen ağdan ayırmakla aynı şey değil. Ancak derleme yolunda Google Fonts bağımlılığı artık bulunmuyor.

## 8. Test sonuçları

| Test | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`) | **149 passed** (önceki 122 + 27 yeni) |
| Vitest (tümü) | **37 dosya, 605 test passed** |
| TypeScript `tsc --noEmit` | temiz |
| ESLint `--max-warnings=0` | temiz |
| Next.js production build (proxy kapalı) | başarılı |
| `graphify update .` | güncellendi |

Bu görevde eklenen frontend testleri:
- **Detections:** `lab_live` rozeti ve özet dökümü; `summary-origin-live` yok.
- **Incidents:** `lab_live` rozeti; sentetik lab rozetiyle karışmıyor.
- **Canlı IDS:**
  - Yakalama kaynağı "Sanal lab (izole)"; "Fiziksel" ifadesi yok.
  - `stopped` → "Durduruldu".
  - Bilinmeyen kaynak (`physical`) reddediliyor.
- **DDoS Gölge:** lab_live ayrıştırma ve çapraz kaynak reddi; `SANAL LAB · FİZİKSEL DEĞİL` etiketi; 0 alarm / 0 olay.
- **Orbital:** maskeli alarm örnekleri.

RBAC/CSRF: mevcut testler (analist yeniden oynatma göremiyor; durum değişikliği `X-CSRF-Token` ve `expected_version` gönderiyor; 409 çakışması üzerine yazmıyor) değişmeden geçiyor. TR/EN sözlük eşitliği `dictionaries.test.ts` ile doğrulanıyor.

## 9. Kalan gerçek lab doğrulama ihtiyaçları (ayrı izin gerektirir)

1. **Yüksek seviye PortScan:** izole lab'da en az 100 port yoklamasıyla canlı yüksek seviye kabulü (şu an yalnızca deterministik test).
2. **DDoS Gölge Modu:** `flow_features` açık bir lab oturumunda pencerelerin `lab_live` ve `lab_research_shadow` olarak üretildiğinin canlı gözlemi. Bunun için değerlendirme verisi ve özelliğin açılması onay gerektirir.
3. **Diğer dedektörler** (auth, DNS, beacon, outbound, flood): izole lab'da canlı kabul; şu an yalnızca sentetik ve PCAP.
4. **Tarayıcıda görsel kontrol:** Orbital lab topolojisi ve yeni rozetler gerçek bir lab olayı üzerinde bir kez görsel olarak kontrol edilmeli (bu görevde tarayıcıda çalıştırılmadı).
5. **Dağıtım öncesi OFL metni:** `OFL.txt` eklenmeli.

## 10. Durum tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | Kaynak ayrımı (capture → frontend) | PASS |
| 2 | DDoS lab pencereleri `lab_live`, 0 alarm / 0 olay | PASS (sentetik/mock) |
| 3 | Lab, research ve bilinmeyen kaynak canlı sayaca girmiyor | PASS |
| 4 | Kanıt örnekleri kendi penceresinde (tüm dedektörler) | PASS |
| 5 | Merge tutarlılığı, firstSeen/lastSeen, dedup, cooldown | PASS |
| 6 | PortScan medium/high eşikleri (deterministik) | PASS |
| 7 | PortScan high canlı/lab kabulü | NOT RUN (izin gerekiyor) |
| 8 | Detections / Incidents `lab_live` rozeti | PASS |
| 9 | Canlı Ağ kartı fiziksel ve lab ayrımı, `stopped` çevirisi, taşma | PASS (birim testi; tarayıcıda görsel kontrol NOT RUN) |
| 10 | Orbital maskeli, kaynak etiketli lab topolojisi | PASS (birim testi) |
| 11 | Offline production build (Google Fonts kaldırıldı) | PASS |
| 12 | Backend 149 / Vitest 605 / tsc / ESLint | PASS |
| 13 | DDoS Gölge canlı/lab oturumu | NOT RUN (`flow_features` kapalı) |
| 14 | OFL tam metni paketlendi | BLOCKED (çevrimdışı kopya yok) |
| 15 | Yeni tarama, yakalama, flood, ZIP, commit/push | Yapılmadı (kural gereği) |

Değiştirilen ana dosyalar:
- **Backend:** `capture.py`, `ddos_relative_window.py`, `soc_contract.py`, `soc_engine.py`, `live_alerts.py`, `live_ids.py`; testler `test_source_integrity.py`, `test_evidence_integrity.py`, `test_soc_engine_and_api.py`.
- **Frontend:**
  - `layout.tsx`, `fonts.css`, `fonts/`
  - `detections/*`, `incidents/*`, `orbital/*`, `windows-live/*`
  - `lib/orbital.ts`, `lib/live-ids.ts`, `lib/ddos-shadow.ts`, `lib/detections.ts`
  - TR/EN sözlükler
