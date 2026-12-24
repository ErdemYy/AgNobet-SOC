# V2-01C — Modül sayfaları: kurtarma ve tamamlama · Teslim raporu

| | |
|---|---|
| Dal | `v2/foundation` (push yok, `main`'e merge yok) |
| Başlangıç SHA | `5ca9108` (son tasarım commit'i `69bea9a`) |
| Kapsam | Tehditler, Dedektör kataloğu, Olaylar, Olay detayı, veri dürüstlüğü, fixture güvenliği |
| Codex çalışma alanı | `AgNobet-SOC-Codex` / `v2/detection-research` — dokunulmadı |

**TECHNICAL_STATUS: PARTIAL** (Docker gerektiren testler koşulamadı) · **VISUAL_STATUS: REVIEW_REQUIRED** · **PRODUCTION_STATUS: NOT_APPROVED**

## 1. Kurtarma

Ana çalışma ağacı temizdi; yarım kalan iş commit edilmemiş olarak `.claude/worktrees/affectionate-yalow-760043` içindeydi. Önce yedeği alındı, sonra aynı yerde devam edildi. `reset`, `clean`, zorunlu `checkout` ve `stash` kullanılmadı.

Önceki oturumdan olduğu gibi korunanlar: `soc.css` renk token'ları, Tehditler ve Olaylar listelerinin `cc-*` taşıması, `ui/cc-module.tsx` bileşenleri. Önceki oturumun test sonucu (761 test) doğrulama sayılmadı; aşağıdaki her sonuç son kod üzerindedir.

## 2. Tasarım

* **Filtreler:** Tehditler'de Önem, Dedektör, Kaynak IP; Olaylar'da Durum, Önem, Atanan, Sıralama görünür. Kalanlar "Diğer filtreler" altında. Derin bağlantı bunlardan birini ayarlarsa bölüm açık gelir ve etkin sayıyı gösterir.
* **Derin bağlantı:** `/detections` artık tüm köken değerlerini kabul ediyor (önceden `live`, `lab_live`, `offline_replay` sessizce yok sayılıyordu). Uygula ve Sıfırla adres çubuğunu güncelliyor.
* **Dedektör kataloğu:** `cc-*` kartları; durum ve sayaçlar görünür, teknik ayrıntılar kapalı gelir.
* **Olay detayı:** tek dosya başlığında önem → durum → risk → kanıt gücü → varlık → karar; ardından risk, sinyaller, kanıt, zaman çizelgesi. Bölüm bağlantıları eklendi. Kanıt tablosunda harf harf kırılan SHA sütunu ve kırpılan hedef adres düzeltildi. İki sütunlu düzen artık 1440 px'ten başlıyor.
* **Mobil kart yüksekliği (390 px, aynı satırlar):** Olaylar 253–272 px → 197–198 px; Tehditler 264–304 px → 172–195 px.
* **Komuta Merkezi:** yeniden tasarlanmadı. Yalnız etiketler, 360 px'teki 12 px yatay taşma ve büyük trafik değerinin hücreden taşması düzeltildi.
* Dokunmatik cihazlarda denetlenen düğme, filtre ve bölüm bağlantıları ≥ 44 px.

## 3. Veri dürüstlüğü

| Konu | Önce | Şimdi |
|---|---|---|
| DEMO kökeni | "Gerçek kayıtlardan", "Canlı IDS" | "Demo kaydı", "Demo oynatımı (canlı değil)" |
| DEMO üst çubuğu | "Canlı izleme" (yeşil) | "Demo oynatımı" (yeşil değil) |
| DEMO `/live` | "GERÇEK CANLI AĞ" | "DEMO OYNATIMI", fiziksel gözlem olmadığı yazılı |
| Paket kaybı | "Veri kaybı yok" | "Paket kaybı ölçülmüyor" |
| Analiz türü | tek kutuda karışık | "Kural tabanlı", "Araştırma modeli (gölge)", "LLM etkin değil" ayrı |

DEMO metinleri `i18n/demo-profile.ts` içindedir; diğer derlemeler sözlükleri değişmeden kullanır (birim testi).

### Fixture yalıtımı
* `scripts/v2_fixture_api.py` (yeni): kendi geçici profilini oluşturur, durunca siler. Profil yolu parametresi yoktur; kurulu profile yöneltilemez.
* `scripts/v2_fixture_proxy.mjs`: upstream yalnız `127.0.0.1`. API, geçici profildeki rastgele anahtarı kanıtlayamazsa proxy başlamaz ve hiçbir isteği iletmez.
* İletilen yazmalar yalnız giriş ve çıkış; diğer her yazma 403.
* Derleme kilidi (`lib/data-profile.ts`): DEMO derlemesi yalnız fixture proxy'sini, normal derleme ise fixture proxy'si dışındaki API'yi kabul eder; aksi halde build durur.

## 4. Testler (son kod üzerinde)

| Kontrol | Sonuç |
|---|---|
| `tsc --noEmit`, ESLint (`--max-warnings=0`) | PASS |
| Vitest | **55 dosya / 774 test PASS** |
| Fixture araçları (`scripts/test_v2_fixture_tools.py`) | 6/6 PASS (markersız profil, uzak upstream, kanıtsız API reddi) |
| Production build: standart, Windows gerçek, Windows DEMO | 3/3 PASS |
| Karışık profil derlemesi (DEMO + gerçek API portu) | Beklendiği gibi reddedildi |
| Fixture sızıntı taraması (üç derleme çıktısı) | 0 eşleşme |
| Kontrast (`scripts/v2_contrast.mjs`) | 23/23 PASS |
| Tarayıcı, DEMO derlemesi (Chromium) | 87/87 PASS |
| Tarayıcı, gerçek (boş) Windows derlemesi | 52/52 PASS |

Tarayıcı denetimi şunları kapsar: 360–1920 px arası 7 boyut ile dokunmatik telefon ve tablet öykünmesinde yatay taşma, taşan metin ve başlığın sabit üst çubuğun altında kalmaması; bölüm bağlantılarının hizası; tehdit ve olay filtreleri; derin bağlantılar; boş, yükleniyor ve hata durumları; klavye sırası, odak halkası, pencere odağı; DEMO/gerçek metin ayrımı; proxy'nin yazmaları reddetmesi; oturumsuz erişimin girişe yönlenmesi (API 401) ve analistin kullanıcı yönetimine girememesi.

Denetim sırasında bulunup düzeltilenler: kanıt tablosu kırılması, 360 px taşması, tablette 44 px altı düğmeler, trafik hücresi taşması, ilk yanıt gelmeden gösterilen kırmızı "Durum alınamadı" (artık "Durum alınıyor").

### Koşulamayanlar
* **Playwright E2E ve ana API pytest:** Docker daemon kapalı; izinsiz başlatılmadı. `e2e/detections.spec.ts` yeni filtre bölümüne göre güncellendi ama **çalıştırılmadı**.
* Tarayıcı denetimi, kurulu Playwright kütüphanesiyle yazılmış geçici bir betikle yapıldı; depoya eklenmedi.
* Fiziksel Android tablet ve ekran okuyucu ile deneme yapılmadı; tablet sonuçları tarayıcı öykünmesidir.

## 5. Bilinen sınırlar
* DEMO'da dedektör kataloğu sayaçları boş yerel API'den gelir; bu yüzden listede 5 demo sinyal varken katalogda 0 görünür.
* DEMO'da olay yazma işlemleri kapalı olduğundan analist işlemleri paneli "işlem yok" gösterir. Panelin dolu hali yalnız birim testleriyle doğrulandı.
* Windows API'si dedektör yapılandırmasını analiste de döndürüyor. İçerik yalnız sabit `mode` metni, eşik değeri yok; ancak ekran başlığı "yalnızca yönetici" diyor. Sunucu davranışı bu fazda değiştirilmedi (TASKS.md).
* `soc.css` içinde birkaç eski sabit renk kaldı (avatar, `.lns` canlı stüdyo bloğu).

## 6. Ekran görüntüleri (`docs/v2/screenshots/v2-01c/`, production build)

| Ekran | Dosya |
|---|---|
| Komuta Merkezi | `b-demo-command-center-1440x900.jpg`, `a-empty-command-center-1440x900.jpg` |
| Tehditler | `b-demo-threats-1440x900.jpg`, `a-empty-threats-1440x900.jpg` |
| Dedektör kataloğu | `b-demo-detector-catalog-1440x900.jpg` |
| Olaylar | `b-demo-incidents-1440x900.jpg`, `a-empty-incidents-1440x900.jpg` |
| Olay detayları | `b-demo-incident-detail-1440x900.jpg`, `b-demo-incident-detail-full-1440x900.jpg`, `b-demo-incident-evidence-1440x900.jpg` |
| Mobil Tehditler | `b-demo-threats-touch-390x844.jpg`, `b-demo-threats-cards-390x844.jpg` |
| Mobil Olaylar | `b-demo-incidents-touch-390x844.jpg`, `b-demo-incidents-cards-390x844.jpg`, `b-demo-incident-detail-touch-390x844.jpg` |
| Android tablet (yatay, öykünme) | `b-demo-{command-center,threats,incidents,incident-detail}-touch-tablet-1280x800.jpg` |
| DEMO canlı stüdyo | `b-demo-live-studio-1440x900.jpg` |

`a-empty` = Windows gerçek profil (boş), `b-demo` = DEMO fixture.
