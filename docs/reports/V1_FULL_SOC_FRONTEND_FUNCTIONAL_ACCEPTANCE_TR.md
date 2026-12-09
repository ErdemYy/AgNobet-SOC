# AğNöbet — Full SOC frontend işlevsel kabulü

8 Aralık 2026 · Codex'ten Claude CLI'ye devredilen frontend çalışması

**Sonuç: PASS.** Desteklenen bütün SOC frontend işlemleri gerçek Windows SOC backend'ine karşı, izole geçici profilde uçtan uca geçti: 10/10 senaryo, 0 sayfa hatası, 0 harici istek, 3 çözünürlükte 10 ekranda yatay taşma yok. Codex'in değişiklikleri korundu. Claude üç hatayı düzeltti. Backend tarafında üç bulgu [Antigravity devir notuna](V1_FULL_SOC_FRONTEND_ANTIGRAVITY_HANDOFF_TR.md) yazıldı. Mevcut Windows ZIP yeni frontend'i içermiyor, bu yüzden yeniden paketleme gerekiyor.

## 1. Codex'ten devralınan değişiklikler

Codex'in son durum mesajlarındaki her madde koddan ve gerçek API'den doğrulandı.

| Codex maddesi | Doğrulama | Sonuç |
| --- | --- | --- |
| Olay, sensör, denetim ve Yörünge ekranları API'ye bağlı | Gerçek API ile listeleme, filtre, detay, işlem ve geçişler | **Doğru** |
| Uzun DDoS replay, Shadow Mode durumları, yetenek rozetleri | `replay-panel.tsx`, `ddos-shadow-card.tsx`, `capability-badge.tsx`, `lib/ddos-shadow.ts`; gerçek `POST /windows/replay` | **Doğru** |
| Uzun replay girdisi ve pencere SHA-256 değerleri katalogla eşleşiyor | `input.sha256 = cases.ddos_friday_extended.sha256 = cedee367…200b`; tepe penceresi SHA-256 panoya tam kopyalandı | **Doğru** |
| `sensor_conflict` açıklaması düzeltildi | Windows API'de doğru, ana API'de yanlış davranıyordu | **Kısmen doğru → düzeltildi** (bkz. 2.1) |
| API'si olmayan laboratuvar kontrolleri gizlendi | Sensör işlemleri paneli, operasyon sağlığı paneli ve uzak sensör lab yetenekleri Windows profilinde gizli; yerlerine açıklama var | **Doğru** |
| Testler sürerken limit doldu | Codex'in QA betiği (`%TEMP%\agnobet-full-soc-frontend-qa.cjs`) 12. ekran görüntüsünden sonra durmuştu; 13 ve 14 eksikti | **Tamamlandı** |

Codex'in tamamladığı diğer işler korundu: `/live` ve `/model-lab` rotaları ve oturum korumasındaki yeri, Windows menü bağlantıları, Windows `note_added` zaman çizelgesi biçimi, kanıt SHA-256 kopyalama, sensör kaydetme geri bildirimi, Windows denetim önekleri (`incident`, `replay`, `capture`), Windows sensör durum nedenleri ve hata çevirileri, Yörünge küre görünümündeki `DEMO` etiketi, standalone build çıktısı.

## 2. Claude tarafından tamamlanan işler

### 2.1 `sensor_conflict` profil ayrımı (hata düzeltmesi)

İki API aynı kodu farklı anlamda kullanıyor:

| API | Eski `expected_updated_at` | Ad çakışması |
| --- | --- | --- |
| Ana API (`apps/api/.../sensors.py`) | `409 sensor_changed` | `409 sensor_conflict` |
| Windows API (`soc_engine.py`) | `409 sensor_conflict` | `409 sensor_exists` |

Codex'in düzeltmesi düzenlemedeki her `sensor_conflict` yanıtını "kayıt değişti" olarak açıklıyordu. Bu, ana API'de bir ad çakışmasını yanlış açıklardı. Yeni `isStaleSensorUpdate()` yardımcı fonksiyonu `sensor_conflict` yanıtını yalnız Windows profilinde eski sürüm olarak yorumluyor. Sensör formu ve listedeki etkinleştir/devre dışı bırak işlemi bu fonksiyonu kullanıyor. Gerçek API'de iki durum da doğrulandı: eski sürüm `sensor_conflict` → "Düzenleme sırasında sensör değişti…", yinelenen ad `sensor_exists` → "Bu adla kayıtlı bir sensör zaten var."

### 2.2 İstihbarat ekranında Windows'ta geçersiz CLI önerisi (hata düzeltmesi)

Windows API istihbarat uçlarına boş salt-okunur yanıt veriyor. Boş durum metinleri yine de `uv run agnobet-intel refresh --all` komutunu öneriyordu. Bu komut Windows paketinde yok. Windows profilinde metin artık kaynak yenilemenin bu profilde desteklenmediğini söylüyor. Ana profildeki metin değişmedi.

### 2.3 Replay hedef penceresi tablosu

Uzun replay penceresinde API `protocol_packets` alanını döndürmüyor (bkz. B1). Protokol sütunu boş kalıyordu. Artık açıklama ipucuyla `—` gösteriliyor. Tablo başlığı gösterilen pencere sayısını içeriyor. API uzun replay'de son 12 pencereyi döndürüyor.

### 2.4 Kabulün tamamlanması

Codex'in betiği temel alındı ve genişletildi: analist RBAC arayüzü, CSRF token ve Origin reddi, sensör eski sürüm ve yinelenen ad mesajlarının arayüzde görünmesi, dört replay düğmesi, `evaluationState` / `capabilityStatus` / `detectionSource` eşlemesi, `/ml` ve `/intelligence` boş durumları, üç çözünürlükte 10 ekran taraması. Betikteki Yörünge çağrısı `limit` parametresi olmadan 200 gözlem alıyordu. Frontend `limit=500` kullandığı için betik de buna göre düzeltildi. Ürün hatası değildi.

## 3. Değişen dosyalar (Claude)

| Dosya | Değişiklik |
| --- | --- |
| [lib/sensors.ts](../../apps/web/src/lib/sensors.ts) | `isStaleSensorUpdate()` |
| [lib/sensors-conflict.test.ts](../../apps/web/src/lib/sensors-conflict.test.ts) | Yeni: iki profil için 3 test |
| [sensors/sensor-form.tsx](../../apps/web/src/components/sensors/sensor-form.tsx) | Profil duyarlı çakışma açıklaması |
| [sensors/sensors-view.tsx](../../apps/web/src/components/sensors/sensors-view.tsx) | Profil duyarlı çakışma açıklaması |
| [windows-live/ddos-shadow-card.tsx](../../apps/web/src/components/windows-live/ddos-shadow-card.tsx) | Boş protokol hücresi, pencere sayısı |
| [i18n/dictionaries/intel-tr.ts](../../apps/web/src/i18n/dictionaries/intel-tr.ts), [intel-en.ts](../../apps/web/src/i18n/dictionaries/intel-en.ts) | Windows profilinde CLI önerisi yok |
| [docs/evidence/full-soc-frontend/](../evidence/full-soc-frontend/) | 20 ekran görüntüsü ve `qa-result.json` |
| Bu rapor ve [Antigravity devir notu](V1_FULL_SOC_FRONTEND_ANTIGRAVITY_HANDOFF_TR.md) | Yeni |

Backend, PCAP, model, Suricata/Zeek, Docker/WSL, veritabanı ve paketleme kaynaklarına dokunulmadı. Commit veya push yapılmadı.

## 4. Ekran bazında çalışan gerçek işlevler

| Ekran | Gerçek API ile doğrulanan işlev |
| --- | --- |
| Genel Bakış | 861 gözlem, 8 sinyal sayaçları; TR/EN |
| Canlı Ağ İzleme | Boşta durum, `ddosShadow.evaluationState`, `live_research_shadow` rozeti, kapasite ve vektör/sn sayaçları. Yeni canlı yakalama başlatılmadı; betik `/windows/live/*` yazma isteklerini engelledi. |
| Telemetri | `engine=zeek` filtresi, imleçli sayfalama, olay detayı |
| Tespitler | Dedektör ve önem filtresi, sinyal detayı, kanıta ve ilgili olaya geçiş |
| Olaylar | Önem filtresi, liste |
| Olay Detayı | Durum geçişi, not ekleme, aynı `client_request_id` ile idempotent not (`created: false`), disposition, severity, ikinci istemci sonrası `409 incident_conflict` ve yeniden yükleyip başarılı kayıt, zaman çizelgesi |
| Kanıt | Kanıt zinciri, PCAP SHA-256'nın panoya tam kopyalanması |
| Model Lab | 4 replay düğmesi; uzun replay: 12 ısınma, 69 değerlendirme, 64 aday, `maxScore 5,6976`, eşik 3,1596, `alertsGenerated 0`, `incidentsGenerated 0`, `shadowMode true`, `evaluationState evaluated`, `capabilityStatus offline_research`, 5 geçiş, tepe pencere SHA-256 kopyalama |
| Sensörler | 2 çevrimdışı sensör (`inactive`), kayıt, düzenleme, kaydetme geri bildirimi, eski sürüm ve yinelenen ad mesajları |
| Kullanıcılar | Liste, oluşturma, rol değiştirme |
| Denetim Kaydı | `incident` önekiyle filtre |
| Yörünge | 500 gözlem, 5 sinyal, 5 olay, `geography: unavailable`, 14 düğüm / 160 kenar, uç seçimi ve kanıt detayına geçiş, DEMO kürede 0 coğrafi nokta, statik görünüm ve WebGL'e dönüş |
| İstihbarat / Makine Öğrenmesi | Hatasız boş salt-okunur durum. Desteklenmeyen yazma kontrolü veya CLI önerisi yok. |
| Yetki | Analistte yönetim menüleri ve sensör kayıt formu görünmüyor; `GET /admin/users` → 403 |

**Kaynak ayrımı:** Canlı kart `source: live` ve `live_research_shadow`, replay kartı `source: offline_replay` ve `offline_research`, PortScan matrisi `source: research` olarak ayrı ayrı okunuyor. `lib/ddos-shadow.ts` kaynak uyuşmazlığında kartı göstermiyor ve beklenmeyen bir yetenek durumunu rozetsiz bırakıyor. Skor ve bütün sayılar API'den geliyor; arayüzde sabit skor yok.

## 5. Gerçek API testleri

**Ortam:** Paketteki backend (`windows-full-soc-20261207\extracted\app`, gömülü Python), her koşuda `%TEMP%\agnobet-shadow-qa-*` altında yeni bir geçici profil. Kalıcı kullanıcı profili ve üretim verisi kullanılmadı. Frontend yerel production build (`.next-phase5c-c1a0de120826`, `next start`, 127.0.0.1:47631). Tarayıcı Chrome headless, SwiftShader WebGL.

| Kontrol | Sonuç |
| --- | --- |
| CSRF token yok | `403 csrf_failed` |
| Yanlış Origin | `403 csrf_origin` |
| Analist → `/admin/users`, `/admin/audit`, `POST /admin/sensors` | 403 |
| Olay eski sürüm | `409 incident_conflict`, arayüzde yeniden yükleme |
| Sensör eski sürüm / yinelenen ad | `409 sensor_conflict` / `409 sensor_exists`, doğru Türkçe mesajlar |
| Uzun replay kataloğu | `portscan`, `dos`, `ddos`, `ddos_friday_extended` |
| Tarayıcı | `pageErrors: []`, `external: []` |
| Artık süreç | Koşu sonrası LabServer, `next start` veya headless Chrome süreci yok; 47631/47632 boş |

Tam çıktı: [qa-result.json](../evidence/full-soc-frontend/qa-result.json). Kimlik bilgileri çıktıdan çıkarıldı.

**DDoS skor farkı (5,7293 ↔ 5,6976):** Tepe pencere aynı (`2017-07-07T19:01:55Z`). Fark, paketteki uzun replay girdisinde `protocol_packets` alanı olmamasından geliyor: skordaki `0,50 × proto_drift` terimi sıfırlanıyor (0,0317 = 0,5 × 0,0634). Girdi alan adları da dedektörün okuduğu adlardan farklı. Frontend API değerini gösteriyor. Düzeltme backend verisi işi ve devir notunun B1 maddesinde anlatılıyor.

## 6. TypeScript, build, ESLint ve Vitest

| Kontrol | Sonuç |
| --- | --- |
| `pnpm --dir apps/web exec tsc --noEmit --incremental false` | **PASS** |
| Next.js production build (`NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1`, loopback API) | **PASS**, 17/17 sayfa |
| ESLint, değişen ve yeni 33 frontend TS/TSX dosyası, `--max-warnings=0` | **PASS** |
| Vitest: windows-live, incidents, sensors, admin, overview, orbital | **105/105 PASS** (düzeltmeler öncesi) |
| Vitest: düzeltmelerden sonra sensors, windows-live, incidents, orbital, yeni çakışma testi | **91/91 PASS** |
| Vitest: intelligence ve i18n | **74/74 PASS** |
| Gerçek API uçtan uca kabul | **10/10 PASS** |

Tam Vitest ve Playwright regresyon paketi çalıştırılmadı; görev gereği hedefli testler uygulandı.

## 7. Görsel kabul

[docs/evidence/full-soc-frontend](../evidence/full-soc-frontend/) klasöründe:

| Görsel | Görünüm |
| --- | --- |
| `00-analyst-rbac` | Analist, sensörler salt-okunur · 1366×768 |
| `01-overview` … `11-audit` | Genel bakış, canlı, tespit, telemetri, kanıt, olay, olaylar, sensörler, sensör detayı, kullanıcılar, denetim · 1366×768 |
| `12-extended-replay` | Uzun replay Shadow Mode kartı · 1280×800 TR |
| `13-replay-mobile`, `13b-transitions-mobile` | Model Lab ve geçiş zaman çizelgesi · 375×812 EN |
| `14-orbital` | Gerçek soyut topoloji, uç seçimi ve kanıtlar · 1366×768 |
| `15-incidents-mobile` | Olaylar · 375×812 |
| `16-overview-en-1280` | Genel bakış EN · 1280×800 |
| `17-ml`, `18-intelligence` | Windows profilinde boş salt-okunur durumlar |

Çözünürlük taraması: 1366×768, 1280×800 ve 375×812'de Genel Bakış, Canlı, Telemetri, Tespitler, Olaylar, Sensörler, Kullanıcılar, Denetim, Model Lab ve Yörünge'de sayfa düzeyinde yatay taşma 0.

**Açık not:** Bir ara koşuda 375 px Model Lab ekranında, TR→EN geçişi ve görünüm boyutu değişiminden hemen sonra geçici bir yatay taşma yakalandı. Taşan öğeleri raporlayan teşhisle yapılan sonraki iki koşuda, 3 saniyelik yerleşme beklemesi içinde tekrar etmedi. Kök neden kesinleşmedi. Ekran okuyucu uygulamasıyla manuel test yapılmadı.

## 8. Backend tarafına kalan eksikler

Ayrıntılar ve kabul testleri: [V1_FULL_SOC_FRONTEND_ANTIGRAVITY_HANDOFF_TR.md](V1_FULL_SOC_FRONTEND_ANTIGRAVITY_HANDOFF_TR.md)

1. **B1 · Uzun replay girdisi:** `protocol_packets` yok ve alan adları dedektörle uyumsuz. Tepe skor 5,6976 yerine 5,7293 olmalı ya da fark belgelenmeli.
2. **B2 · Sensör güncellemesi:** 422'de bellek içi kısmi değişiklik, yeniden adlandırmada tekillik ve `hostname` doğrulaması yok, `expected_updated_at` isteğe bağlı, hata kodu ana API'den farklı.
3. **B3 · Kopan bağlantı:** İstemci isteği iptal ettiğinde konsola gereksiz traceback düşüyor.

Kapsam dışı kalanlar: İstihbarat ve `/ml` uçları Windows profilinde bilinçli olarak boş. Canlı Wi-Fi yakalaması kullanıcı izni olmadan başlatılmadı.

## 9. Windows yeniden paketleme ihtiyacı

**Gerekli.** `windows-full-soc-20261207` paketindeki web derlemesi Codex'in ve Claude'un frontend değişikliklerini içermiyor: paketteki `.next-phase5c-dd056ad12026` derlemesinde `ddos_friday_extended` dizgisi yok, yerel kabul derlemesinde var. Bu çalışmada yeni ZIP üretilmedi.

Antigravity için öneri:

1. B1'e karar verin. Girdi yeniden üretilirse katalog SHA-256 değerini ve beklenen skoru güncelleyin.
2. Web'i `NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1`, `AGNOBET_API_INTERNAL_URL=http://127.0.0.1:47632` ve standalone çıktıyla derleyin.
3. Temiz çıkarımda `acceptance.cjs` ile birlikte bu raporun uçtan uca senaryolarını izole profilde tekrar çalıştırın.
