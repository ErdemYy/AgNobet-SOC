# AğNöbet — Kafe Wi-Fi Ortamında Güvenli Devam Kabul Raporu

Tarih: 2026-12-09 · Önceki raporlar: `AGNOBET_SOC_VISUAL_AND_FONT_ACCEPTANCE_TR.md`, `AGNOBET_VIRTUAL_LAB_HARDENING_TR.md`, `AGNOBET_VIRTUAL_LAB_PORTSCAN_ACCEPTANCE_TR.md`, `AGNOBET_LIVE_IDS_NEXT_ACCEPTANCE_TR.md`, `AGNOBET_PRODUCT_COMPLETION_TRACKER_TR.md`

## Güvenlik kapsamı

Bilgisayar halka açık bir kafe Wi-Fi ağına bağlıydı. Bu yüzden:

- Fiziksel ya da sanal yakalama başlatılmadı. `dumpcap`/`tshark` hiç çalışmadı (oturum sonunda süreç sayısı 0).
- PortScan taraması yapılmadı. Hiçbir sokete lab adresi bağlanmadı, ağa paket gönderilmedi.
- Ham PCAP okunmadı ve hiçbir veri indirilmedi. Yalnız daha önce doğrulanmış paketteki başlık-kesitleri yeniden kullanıldı.
- Build sırasında proxy kapalı bir porta (`127.0.0.1:9`) yönlendirildi, Next telemetrisi kapatıldı. Tüm sunucular yalnız `127.0.0.1` üzerinde çalıştı.
- AFET360, Docker, WSL ve diğer projelere dokunulmadı.
  - Not: `.venv` yorumlayıcısının ikili dosyası AFET360 klasöründeki `.tools/python` altında duruyor. Bu yalnız Python'u çalıştırmak demek; o projenin hiçbir dosyası değişmedi.
- Mevcut modeller, ZIP'ler, korunan paketler ve önceki testler değiştirilmedi. Yeni ZIP üretilmedi, commit/push yapılmadı.
- Codex, Claude ve Antigravity'nin önceki değişiklikleri korundu. Yalnız aşağıda listelenen dosyalara ek yapıldı.

---

## 1. Düzeltilen problemler

| # | Problem | Kök neden | Düzeltme |
|---|---|---|---|
| 1 | Kaynak ağaçta `GET /api/v1/windows/replay` → **404** | `deploy/professional-live/showcase/` klasörü kaynak ağaçta yok. Bu klasörü yalnız `build.py --showcase` paket içine kopyalıyor. `showcase.catalog()` klasörü bulamayınca `None` dönüyor, sunucu da genel `404 not_found` veriyor. | Yeni `stage_showcase.py` (bölüm 2) kesitleri doğrulanmış paketten bütünlük kontrolüyle kaynak ağaca alıyor. Katalog gerçekten yoksa 404 artık ayırt edilebilir bir kodla dönüyor: `showcase_unavailable`. |
| 2 | Katalog yokken Model Lab replay düğmeleri etkin kalıyordu; tıklanınca genel "Kayıt çalıştırılamadı" uyarısı çıkıyordu | Arayüz 404'ü genel yükleme hatası sayıyordu | `showcase_unavailable` gelince düğmeler devre dışı kalıyor ve nedeni TR/EN açıklanıyor. Gerçek yükleme hatasında eski uyarı korunuyor. |
| 3 | Bellek kapısı replay'i reddettiğinde yine genel "Kayıt çalıştırılamadı" görünüyordu | `503 model_resource_pressure` ayrıştırılmıyordu | "Windows bellek rezervi yetersiz (güvenlik kapısı)" uyarısı eklendi. Kapı gevşetilmedi. |
| 4 | `/health/ready` her durumda **503** dönüyordu ve `database: down`, `redis: down` bildiriyordu | Windows profilinde sabit kodlanmış yanıt vardı. Bu profilde PostgreSQL ve Redis yok, depo yerel JSON. Yanıt hem yanlış bileşen bildiriyordu hem de gerçek bir arızayı gizleyemeyecek kadar anlamsızdı. | Gerçek bir readiness kontrolü yazıldı (bölüm 3). |
| 5 | Bozuk `soc-state.json` sessizce yok sayılıyordu | `_load_persisted` hatayı yutuyordu | Davranış korundu: doğrulanmış çevrimdışı kanıt sunulmaya devam ediyor. Ama `state_load_error` bayrağı tutuluyor ve readiness **503** veriyor. |
| 6 | Durum paneli Windows profilinde "PostgreSQL" ve "Redis" satırlarını gösteriyordu | Etiketler sabitti | Profil kendi deposunu bildirince satır "Yerel SOC kayıt deposu" oluyor. Redis satırı "Bu profilde kullanılmıyor" diyor. |

Değişen dosyalar:

- **Backend:**
  - `deploy/professional-live/server.py`: `readiness()`, `/health/ready`, `showcase_unavailable`
  - `deploy/professional-live/soc_engine.py`: `state_load_error`
  - `deploy/professional-live/stage_showcase.py` (yeni)
  - `deploy/professional-live/test_readiness_and_showcase.py` (yeni, 6 test)
- **Frontend:**
  - `apps/web/src/lib/health.ts`
  - `apps/web/src/components/health/status-pill.tsx`, `status-panel.tsx`
  - `apps/web/src/components/windows-live/replay-panel.tsx`
  - `apps/web/src/i18n/dictionaries/tr.ts`, `en.ts`
  - Yeni testler: `lib/health-restricted.test.ts`, `components/health/status-restricted.test.tsx`, `components/windows-live/replay-catalog.test.tsx` (14 test)
- **Depo:** `.gitignore`. Yeni kayıtlar `deploy/professional-live/showcase/` ve `deploy/professional-live/cicids2017-evaluation.json`. Türetilmiş CICIDS2017 kesitleri git'e girmiyor.

Önceki testler değiştirilmedi. Yeni alanlar (`databaseKind`, `restrictions`) isteğe bağlı tutuldu, böylece eski `toEqual` beklentileri aynen geçiyor.

## 2. Replay API durumu — PASS

### Bütünlük zinciri (`stage_showcase.py`)

**Kaynak paket:** `%LOCALAPPDATA%\AgNobet\professional-soc-live\windows-claude-full-soc-20261208\extracted`. Bu, Ürün Tamamlama belgesinde doğrulanmış temiz çıkarım paketidir.

Her dosya iki bağımsız ölçüyle karşılaştırılıyor:

1. Paketin `WINDOWS_LIVE_MANIFEST.json` kaydı.
2. Kod içine sabitlenmiş SHA-256 değeri (`PINNED`).

Ek olarak:

- Her vaka dosyası, sabitlenmiş `index.json` içinde bildirilen özetle yeniden karşılaştırılıyor.
- Dosyalar geçici bir klasöre yazılıyor, sunucunun kullandığı `catalog()` ile okunuyor ve ancak sonra atomik `os.replace` ile yerine konuyor. Hedef klasör zaten varsa işlem reddediliyor (`showcase_exists`).

Testlerle doğrulanan ret durumları:

- Manifest ile uyuşmayan dosya → `manifest_mismatch`
- Manifesti de tutarlı biçimde değiştirilmiş sahte paket → `pin_mismatch`

Kopyalanan dosyalar (toplam ≈1,6 MB, yalnız 128 B başlık kesitleri):

| Dosya | SHA-256 (ilk 12) |
|---|---|
| `index.json` | `c0d3de8a9886` |
| `portscan.pcap` / `dos.pcap` / `ddos.pcap` | `6c529ee4a0e8` / `8fa088058222` / `c9890ffa24ff` |
| `ddos_friday_extended.json` | `92d8453aeeb7` |
| `portscan.json` / `portscan.txt` (model) | `70651740befc` / `94e6a3c87bce` (`PIN`) |
| `cicids2017-evaluation.json` (build.py'nin showcase için zorunlu tuttuğu akış sayaçları) | `1a09524120a5` |

### Gerçek `LabServer` üzerinden API sonuçları

Test yalnız loopback üzerinde, geçici profille ve gerçek HTTP ile yapıldı.

| Çağrı | Sonuç |
|---|---|
| `GET /windows/replay` | 200. Vakalar: `portscan`, `dos`, `ddos`, `ddos_friday_extended` |
| `POST` portscan | 200 · `offline_replay` · LightGBM · **995/997** PortScan benzeri akış · `alerts: 0` (önceki kabulle aynı) |
| `POST` dos / ddos | 200 · `offline_replay` · gözlem penceresi · `alerts: 0` |
| `POST` ddos_friday_extended | 200 · `offline_replay` · **12 ısınma → 69 değerlendirme → 64 gölge aday · maxScore 5,7293** · `alerts: 0` (yayımlanan kanıtla birebir) |
| `GET /windows/replay` (sonra) | Son kanıt `ddos_friday_extended` |
| `POST /windows/ids/replay` portscan | 200 · `source: offline_replay` · `liveCounted: false` · 1 sinyal · 1 **high** `portscan_behavior` alarmı |
| Alarm sayaçları | `live` 0 · `lab_live` 0 · `offline_replay` 1 |
| Analist `POST /windows/ids/replay` | 403 (RBAC) |
| Oturumsuz `GET /windows/replay` | 401 |
| Olay kaynakları | `lab_simulation`, `offline_replay` (canlı yok) |

Tüm replay sonuçları ve `socEvent.detectionSource` alanı `offline_replay` olarak kaldı.

**Tarayıcıda:** Model Lab'de katalog ve uzun DDoS düğmesi göründü. Replay ise bu sırada makinede yalnız **577 MiB** boş RAM olduğu için `503 model_resource_pressure` ile reddedildi. Bu bir hata değil, mevcut güvenlik kapısı: işçi kabulü 2 GiB host rezervi istiyor. Arayüz bu durumda artık nedeni açıkça yazıyor. Aynı replay, bellek uygunken gerçek HTTP testinde başarıyla çalıştı (yukarıdaki tablo).

## 3. Health / readiness durumu — PASS

Yeni `/health/ready` sözleşmesi geriye dönük uyumlu: `status` ve `checks.database|redis` alanları korundu, isteğe bağlı alanlar eklendi.

| Durum | HTTP | Gövde | Arayüz |
|---|---|---|---|
| Beklenen kısıtlı mod (depo okunur ve yazılır) | **200** | `status: ready`, `mode: restricted`, `database: up (local_json_store)`, `redis: not_used`, `restrictions[...]` | **Kısıtlı mod / Restricted mode** + "bu bir arıza değildir" açıklaması + kapalı yeteneklerin listesi |
| Gerçek arıza (profil yazılamıyor veya kalıcı durum okunamıyor) | **503** | `status: not_ready`, `database: down` | **Hizmet sorunu / Service problem** |
| `200` + `not_ready` | — | — | Hiçbir zaman "kısıtlı" sayılmıyor → hizmet sorunu |
| PostgreSQL/Redis profili (`apps/api`) | Değişmedi | — | Eski davranış aynen korunuyor |

**Neden her durumda 200 değil:** 200 yalnız depo kontrolü gerçekten geçtiğinde dönüyor. Gerçek arıza testlerle 503'e bağlı:

- `test_unreadable_state_is_a_real_fault`
- `test_corrupt_persisted_state_flags_load_error`

**Bildirilen kısıtlama kodları:**

- `suricata_live_engine_blocked`, `zeek_live_engine_blocked`: `live_ids` kapısından okunuyor
- `production_ids_blocked`
- `offline_replay_catalog_unavailable` veya `offline_replay_catalog_invalid`
- `flow_features_unavailable`

Kodlar istemcide `^[a-z0-9_]{1,64}$` ve en fazla 32 öğeyle doğrulanıyor. Bozuk yük bağlantı yok sayılıyor. Kimliksiz uç nokta yol, port ya da sır göstermiyor (test edildi).

**Tarayıcıda:** Tüm `/health/ready` istekleri 200 döndü. Rozet "Kısıtlı mod" gösterdi. Panelde "API Hazır · Yerel SOC kayıt deposu Hazır · Redis Bu profilde kullanılmıyor" satırları ve 3 kapalı yetenek listelendi. Önceki görsel kabulde her sayfada görülen 503 konsol hatası artık yok.

**Not:** TR'de "Kısıtlı" etiketi önceden 503 durumunu anlatıyordu. Bu etiket artık beklenen kısıtlı moda ait. 503 için "Hizmet sorunu" kullanılıyor.

## 4. SOC entegrasyon sonuçları

| Bileşen | Doğrulama | Sonuç |
|---|---|---|
| PortScan `live_candidate` | Tek alarm verebilen dar kural, eşikler `MIN_PORTS 20` / `HIGH 100` (testte sabit), sınır, birleştirme, kanıt penceresi testleri | PASS |
| DDoS Shadow Mode | Uzun replay 12/69/64/5,7293 · 0 alarm/olay · `research_shadow_only`; `test_ddos_relative_window`, `test_ddos_extended_lineage` | PASS |
| Lab/live kaynak ayrımı | `test_source_integrity` (9), `test_virtual_lab` (8); API'de `live` 0 / `lab_live` 2 (sentetik profil) / `offline_replay` ayrı | PASS |
| Tespit → olay → kanıt zinciri | `test_live_ids` (22), `test_evidence_integrity` (18); offline_replay alarmı olay açtı | PASS |
| Orbital maskeli ilişkiler | Vitest orbital testleri; tarayıcıda 375 px taşma yok | PASS |
| Font lisansları | `test_font_licenses` (3); build'de Google Fonts referansı yok, 12 woff2 paketlendi | PASS |
| TR/EN | `dictionaries.test.ts` tip eşitliği; yeni sağlık ve replay metinleri iki dilde test edildi | PASS |
| Mobil düzen (375×812) | `/live`, `/detections`, `/incidents`, `/orbital`, `/model-lab`, `/overview`: `scrollWidth == 375` | PASS |
| Windows backend API | Gerçek HTTP: oturum, CSRF/Origin, RBAC 403, oturumsuz 401, olay/sensör/görselleştirme/ML uç noktaları 200 | PASS |

Mevcut profesyonel arayüz yeniden tasarlanmadı. Yalnız durum paneline bir liste ve replay paneline iki uyarı eklendi.

## 5. Test sonuçları

| Test | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`, `PYTHONPATH=../professor-demo`) | **158 passed** (önceki 152 + 6 yeni) |
| Vitest | **40 dosya, 621 test passed** (önceki 607 + 14 yeni) |
| TypeScript `tsc --noEmit` | temiz |
| ESLint `--max-warnings=0` | temiz |
| İnternetsiz production build (proxy `127.0.0.1:9`, telemetri kapalı) | başarılı · iki varyant (standart ve `NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1` standalone) · uzak font referansı yok |
| API entegrasyonu (gerçek `LabServer`, loopback HTTP) | PASS (bölüm 2) |
| Offline replay (4 vaka + IDS replay) | PASS · sonuçlar `offline_replay` |
| Servis sağlığı (backend + tarayıcı) | PASS (bölüm 3) |
| Kaynak etiketleri | PASS |
| DDoS Shadow Mode | PASS |
| Orbital | PASS |
| Güvenli kapanış | PASS (aşağıda) |
| `graphify update .` | güncellendi |

**Ortam notu:** `test_worker_recovery.py`, `windows_budget` modülünü `deploy/professor-demo/` klasöründen alıyor. pytest `PYTHONPATH` olmadan çalıştırılırsa toplama aşamasında hata veriyor. Önceki raporlar da bu yolla çalıştırılmış; kod hatası değil.

### Güvenli kapanış

Test sunucuları (API `127.0.0.1:47632`, web `127.0.0.1:47631`) kapatıldı. Arka plan görevi sonlandırıldığında alt süreçler açık kalmıştı. Bunlar PID ve komut satırıyla doğrulanıp tek tek durduruldu.

Son durum:

- Dinleyen port: 0
- `model_worker`: 0
- `dumpcap`/`tshark`: 0

Temizlenenler:

- Bu görevin geçici derleme klasörü `.next-phase5c-853ca4ad1594`. Windows uzun yol sınırı nedeniyle `\\?\` önekiyle silindi.
- Geçici profil ve tek kullanımlık UI test parolası.

Önceki görevlere ait diğer `.next-phase5c-*` klasörlerine dokunulmadı.

## 6. Fiziksel ağdan tamamen bağımsız laboratuvar durumu — PASS (salt-okunur)

Tüm kontroller salt-okunurdu: rota ve arayüz sorgusu. Hiç soket açılmadı.

| Kontrol | Sonuç |
|---|---|
| `virtual_lab.verify_isolation()` (127.77.0.10 ve .20) | `passed: true` · rota `127.0.0.0/8` → `Loopback Pseudo-Interface 1` (index 1) · `nextHop 0.0.0.0` · forwarding `Disabled` |
| 127.77.* adresi taşıyan fiziksel/sanal adaptör | 0 |
| IP yönlendirme açık arayüz | 0 |
| Varsayılan rota | `0.0.0.0/0` → Wi-Fi. 127/8 için en uzun önek eşleşmesi loopback olduğundan lab trafiği bu rotaya düşemez. |
| Npcap servisi | Running (loopback yakalama mümkün, ama başlatılmadı) |
| Güvenlik duvarı | Domain/Private/Public açık |
| 127.77.* üzerinde dinleyici veya bağlantı | 0 / 0 |
| Kod sınırları | Lab ağı `127.77.0.0/24`. Prob yalnız TCP connect: ≤100 port, ≤25 deneme/s, ≤60 s. Lab rızası yalnız lab adaptörünü bağlar. İzolasyon kontrolü loopback dışı her rotada kapalı kalır (`test_isolation_check_fails_closed_on_any_non_loopback_route`). |

**Sentetik ve veri içi alarm/kanıt doğrulaması:** Tamamı bellekte üretilmiş baytlarla yapıldı, ağ kullanılmadı.

- **PortScan önem sınırları (`test_portscan_severity_boundaries`):** Eşiğin altında alarm yok, eşikte medium, 100 portta high.
- **Önem yükseltme:** Önce medium sonra high gelen pencere, tek ve tutarlı bir high alarma birleşiyor.
- **Kanıt sınırları:** Örnekler yalnız kendi penceresinden geliyor ve kanıt bütçesini aşmıyor.
- **Bastırma kuralları:** Yinelenen kanıt, cooldown ve yanlış pozitif bastırma çalışıyor.
- **Tatbikat:** Güvenlik duvarı arkasındaki Windows hostuna yönelik tatbikat sentetik baytlarla yapıldı; negatif kontroller sessiz kaldı.
- **Görsel profil:** Sahte `dumpcap` ve sentetik loopback paketleriyle 1 medium + 1 high `lab_live` alarmı üretti. Bu bir lab tespit kabulü değildir.

## 7. Sonraki canlı test için izin gereksinimleri

Güncel kodla yeniden gerçek sanal lab PortScan kabulü için **kullanıcının yazılı ve açık izni** gerekir. İzin şunları içermeli:

1. **Kapsam:** Yalnız `AGNOBET-VIRTUAL-LAB-LOOPBACK` adaptörü ve `127.77.0.0/24`. Tarayıcı 127.77.0.10, hedef 127.77.0.20. Fiziksel adaptör, Wi-Fi ve başka bir host yok.
2. **Amaç ve süre:** `portscan_lab` amaçlı tek oturum. TCP connect, en fazla 100 port, en fazla 25 deneme/s, en fazla 60 s. Pozitif koşu + negatif kontroller (N1 benign, N2 yavaş portlar).
3. **Ön koşullar (oturum başında yeniden kontrol edilir):**
   - `verify_isolation()` PASS.
   - Npcap loopback ve DLT_NULL kullanılabilir.
   - Güvenlik duvarı açık.
   - Kaynak bütçesi: işçi için host RAM rezervi ≥2 GiB. Bugün yalnız 577 MiB boştu; test öncesi bellek boşaltılmalı.
4. **Ağ ortamı:** Lab trafiği loopback içinde kaldığından kafe ağına çıkmaz. Yine de en temiz kabul için:
   - Wi-Fi bağlantısının kesilmesi ya da güvenilir bir ağda yapılması önerilir.
   - Bu tercih izin metninde açıkça yazılmalı.
5. **Kayıt ve kanıt:** Yalnız maskeli örnekler ve sayaçlar saklanır. Ham paket repoya girmez. Sonuç `lab_live` olarak etiketlenir ve canlı sayaçlara girmez.
6. **Ayrı izin gerektiren işler (bu kabule dahil değil):**
   - Fiziksel Wi-Fi yakalaması.
   - Uzun benign ölçüm (≥300 pencere / v2 ledger, 4 koşulda ≥8 saat). Kafe gibi paylaşımlı ağlarda yapılıp yapılmayacağı ayrıca belirtilmeli.
   - DDoS/flood laboratuvarı.
   - Docker/WSL Suricata-Zeek pilotu.

## 8. PASS / FAIL / BLOCKED tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | Mevcut değişiklikler korundu | PASS |
| 2 | `/windows/replay` 404 kök nedeni ve entegrasyon | PASS (bütünlük kontrollü yeniden kullanım) |
| 3 | Replay sonuçlarının `offline_replay` kalması | PASS |
| 4 | `/health/ready`: kısıtlı mod ile gerçek arıza ayrımı | PASS |
| 5 | Frontend servis sağlığı gösterimi (TR/EN) | PASS |
| 6 | SOC entegrasyonu (9 bileşen) | PASS |
| 7 | Loopback lab izolasyonu (salt-okunur) | PASS |
| 8 | Sentetik high/medium alarm ve kanıt kuralları | PASS |
| 9 | Tarayıcıda replay çalıştırma | BLOCKED (bellek kapısı: 577 MiB boş). API testinde PASS. |
| 10 | Gerçek sanal lab PortScan kabulü | NOT RUN (izin gerekiyor, bölüm 7) |
| 11 | Yeni yakalama, tarama, indirme, ZIP, commit/push | Yapılmadı (kural gereği) |
