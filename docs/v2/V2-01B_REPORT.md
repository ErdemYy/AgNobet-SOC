# V2-01B — Premium Frontend Redesign · Teslim raporu

| | |
|---|---|
| Dal | `v2/foundation` (push yok, `main`'e merge yok) |
| Başlangıç SHA | `d8fbb59ec7b323c4ea28b78a4d62f4f857dd58c1` |
| Bitiş SHA | `69bea9ad05fb61f50f0c2f30e9f2103fba247352` (V2-01B commit; SHA notu ayrı belge commit'inde) |
| Referans | Kullanıcının onayladığı Command Center görseli (sohbette paylaşıldı) |
| Codex çalışma alanı | `AgNobet-SOC-Codex` / `v2/detection-research` — dokunulmadı |

## 1. Yapılanlar

### 1.1 Navigasyon (`lib/navigation.ts`, `shell/app-navigation.tsx`)
* 9 bölümlü model: Komuta Merkezi · Ağ İzleme · Tehditler · Olaylar · AI Analisti · Otomasyon · Laboratuvar · Raporlar · Ayarlar.
* **Uygulaması olmayan bölüm gösterilmez.** Otomasyon ve Raporlar'ın henüz hiçbir sayfası yok; boş bölümler listeden düşer. V2-0x faz rozetleri ve "planlandı" öğeleri kaldırıldı.
* Alt modüller gruplu: Ağ İzleme (Canlı trafik*, Telemetri, Yörünge, Sensörler, Klasik genel bakış), Tehditler (Tehdit merkezi, Tehdit istihbaratı), AI Analisti (Makine Öğrenmesi, Model laboratuvarı*), Laboratuvar (Siber laboratuvar*), Ayarlar (Kullanıcılar†, Denetim†, Tablet†). `*` yalnız Windows derlemesi, `†` yalnız yönetici.
* Grup başlığı `button[aria-expanded]`; çocuk bağlantılar kapalıyken de DOM'da (`hidden`), etkin bölüm açık gelir. Mobil çekmecede tüm gruplar açık.
* Tüm rotalar ve RBAC korunur (birim testi: her eski rota hâlâ erişilebilir, analist yönetici rotası görmez).
* Sensör durumu ve API durum göstergesi kenar çubuğu altına taşındı; üst çubuk: başlık, arama, zaman aralığı, (DEMO), veri kaynağı, bildirim, dil.

### 1.2 Komuta Merkezi (`command-center-view.tsx`, `panels.tsx`, `threats.tsx`)
* 6 büyük KPI kartı yerine **tek şerit, 5 hücre**: Trafik (paket/sn + bit/sn), Aktif tehdit (kritik+yüksek, aralık), Açık olay, Gözlemlenen cihaz, Sensör (aktif/toplam + veri kalitesi notu).
* Satır A: **Ağ topolojisi** (ağaç: en yoğun yerel uç merkezde, komşuları altta; canlı uyarı kaynağına dokunan bağlantı kırmızı; fazlası "+n uç → Yörünge haritası") · sağda **Öncelikli tehditler** (önem hapı, başlık, kaynak→hedef, saat; filtre + "Tümünü gör" derin bağlantısı) ve **AI analizi**.
* Satır B: **Trafik aktivitesi** (paket/sn ↔ bit/sn, SVG alan grafiği, eksenler) · **Son olaylar** tablosu (Zaman | Olay | Kaynak; sinyal satırı çekmeceyi açar).
* AI paneli dürüst: "LLM etkin değil" çipi; "İnceleme öneriliyor" kutusu **kural tabanlı** sıralamadır ve bunu açıkça söyler; ML model durumu gerçek `/ml/health`'ten gelir.
* 1920×1080'de panellerin tamamı tek ekranda (yalnız sayfa altbilgisi kıvrımın altında).

### 1.3 Boş/eksik veri durumları
Her hücre ve panel şu durumlardan birini gösterir; **eksik veri asla 0 gösterilmez**:

| Durum | Ne zaman | Gösterim |
|---|---|---|
| Değer | API değer döndü (0 dahil — gerçek sıfır) | sayı |
| İzleme kapalı | canlı API `mode: idle` | "İzleme kapalı" + üstte "İzleme başlatılmadı" bandı |
| Desteklenmiyor | canlı API bu kurulumda yok (404) | "Desteklenmiyor" + geçmiş protokol dağılımı |
| Kısıtlı | 403 | "Yetki kısıtlı" |
| Bağlantı hatası | 5xx / ağ | "Bağlantı hatası" + yeniden dene |
| Veri yok | ör. kayıtlı sensör yok | "Sensör yok" (0/0 değil) |
| Yükleniyor | istek sürüyor | iskelet |

"İzlemeyi başlat" düğmesi **yalnız** canlı API `authorization.canStart: true` dediğinde görünür ve mevcut güvenli akışa (`/live`, yetkilendirme sihirbazı) götürür; kendi başına hiçbir şey başlatmaz. Aksi halde neden yazılır ("Oturumu yalnız yönetici başlatabilir." / yönetici için engel nedeni).

### 1.4 Derin bağlantılar ve filtreler
* `/detections` artık `severity` ve `since` (`YYYY-MM-DDTHH:MM`, UTC, takvim doğrulamalı) parametrelerini kabul eder; Command Center "Tümünü gör" ve "Aktif tehdit" bunları taşır. Geçersiz değer yok sayılır.
* "Açık olay" → `/incidents?status=open` (sayfa zaten destekliyordu; doğrulandı).
* Girişten sonraki varsayılan sayfa **değiştirilmedi** (`/telemetry`): E2E (auth.spec) bunu bekliyor ve Docker kapalı olduğu için doğrulanamıyor → TASKS.md'de açık.

### 1.5 Görsel sistem (`app/v2.css`, yeniden yazıldı)
Koyu lacivert/kömür yüzeyler, tek cyan vurgu, gradyan/parıltı yok; 120–180 ms opaklık/dönüşüm geçişleri, `prefers-reduced-motion` altında kapalı. Ayrıntı: `DESIGN_SYSTEM.md`.

### 1.6 DEMO / TEST FIXTURE profili (yalıtılmış)
* `scripts/v2_fixture_proxy.mjs`: web ile **yerel, atılabilir** Windows-profil API'si arasında durur. Kimlik doğrulama, oturum, CSRF ve tüm yazma istekleri gerçek API'ye aynen gider; fixture okuması da önce gerçek oturumu doğrular (oturumsuz → 401).
* Yalnız şu GET uçları fixture ile yanıtlanır: detections summary/signals/detail, incidents summary/list, sensors, ml/health, live snapshot/stream. Değerler belgeleme adres aralıkları (RFC 5737 `203.0.113.0/24`, özel `10.20.0.0/24`), deterministik seri (rastgele sayı yok), her gövdede `fixture: "AGNOBET_TEST_FIXTURE"` işareti, açıklamalarda `[TEST FIXTURE]`.
* Şekiller uygulamanın kendi birim test fixture'larından türetilir (sözleşme geçerli; canlı anlık görüntü katı `parseSnapshot`'tan geçer).
* Web tarafında yalnız **etiket** bayrağı var: `NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture` üst çubukta ve her panelde **DEMO VERİ** gösterir. Fixture verisi `apps/web/src` içinde yok; iki üretim derlemesinin çıktısında işaret taraması: 0 eşleşme.
* Fixture derlemesi ayrı dizine yazılır (`.next-phase5c-…`, gitignore'da).
* Bilinen karışım: fixture profilinde dedektör kataloğu ve korelatör durumu gerçek (boş) yerel API'den gelir; ekranın tamamı DEMO etiketlidir.

## 2. Testler

| Kontrol | Sonuç |
|---|---|
| `tsc --noEmit` | PASS |
| ESLint (`--max-warnings=0`) | PASS |
| Vitest | **52 dosya / 761 test PASS** (V2-01: 750) |
| Production build (standart) | PASS |
| Production build — profil A (Windows, gerçek boş) | PASS |
| Production build — profil B (Windows, DEMO fixture) | PASS |
| Fixture sızıntı taraması (her iki çıktı) | 0 eşleşme |
| Kontrast (`node scripts/v2_contrast.mjs`, 23 çift) | PASS (en düşük: danger/surface 5.17:1, 3:1 gerekli; metin çiftlerinde en düşük axis 5.72:1) |
| Klavye (tarayıcıda, profil B) | Grup Enter ile açılır (`aria-expanded` false→true), Tab alt bağlantıya geçer; tehdit satırı Enter → çekmece, odak "Kapat"ta; Escape → kapanır, odak satıra döner |
| Yatay taşma 390 px | yok (`scrollWidth == innerWidth`) |
| Dokunma hedefleri | Ana kontroller ≥ 44 px (kaba işaretçide tablo satırları/tehdit satırları büyür); olaylar tablosundaki satır içi metin bağlantılarına 24 px+ isabet alanı (WCAG 2.5.8) eklendi |
| Rol kontrolü (tarayıcı, profil A, analist) | Başlat düğmesi yok, neden yazılı; Ayarlar ve yönetici rotaları yok |
| Playwright E2E | **Çalıştırılmadı** — Docker kapalı (izinsiz başlatılmadı). `auth.spec.ts` yönetici navigasyon kontrolü yeni "Ayarlar" grubunu açacak şekilde güncellendi |
| Ana API pytest | Çalıştırılmadı (Docker). Python değişikliği yok |

Yeni/yeniden yazılan birim testleri: navigasyon (bölüm sırası, gizlenen boş bölümler, gruplama, faz rozeti yok, RBAC, Windows bayrağı), `buildTree` (merkez seçimi, sınıflar, şüpheli kenar, sınır, boş girdi → null), `mergeTimeline` sinyalleri, `axisTicks`, Command Center durumları (desteklenmiyor/izleme kapalı/kısıtlı/hata/sensör yok — hiçbiri 0 değil), başlat düğmesi yalnız `canStart`, `threatsHref`, DEMO etiketi yalnız bayrakla.

## 3. Ekran görüntüleri (`docs/v2/screenshots/v2-01b/`, production build, Next geliştirici göstergesi yok)

| Dosya | Profil | Ekran |
|---|---|---|
| `a-empty-command-center-1920x1080.jpg` | A gerçek boş · yönetici | Komuta Merkezi |
| `a-empty-command-center-1024x768.jpg` | A | Komuta Merkezi |
| `a-empty-command-center-390x844.jpg` | A | Komuta Merkezi (mobil) |
| `a-empty-command-center-analyst-1440x900.jpg` | A · analist | başlatma yetkisi yok |
| `b-fixture-command-center-1920x1080.jpg` | B DEMO | Komuta Merkezi |
| `b-fixture-command-center-1440x900.jpg` | B | Komuta Merkezi |
| `b-fixture-command-center-1280x800.jpg` | B | Komuta Merkezi |
| `b-fixture-command-center-1024x768.jpg` | B | Komuta Merkezi |
| `b-fixture-command-center-800x1280.jpg` | B | tablet dikey |
| `b-fixture-command-center-390x844.jpg` | B | mobil |
| `b-fixture-threats-deeplink-critical-1440x900.jpg` | B | Tehditler `?severity=critical` |
| `b-fixture-incidents-open-1440x900.jpg` | B | Olaylar `?status=open` |

Görüntüler kendi incelememden sonra yeniden alındı. İnceleme sırasında düzeltilenler:
- tablet genişliğinde üst çubuk başlığının kırpılması;
- 3+2 KPI yetimi;
- mobilde not kırpılması;
- "+n uç" etiketinin taşması;
- fixture sensör kipinin sözleşme dışı olması (ekran bunu "Bağlantı hatası" olarak doğru gösterdi);
- 1920×1080'de ~315 px kaydırma (sıkılaştırıldı);
- 1280'de topolojide az düğüm.

## 4. Sınırlar ve açık işler
* **Görsel onay kullanıcıya aittir.** Kendi kendime onay vermedim.
* Tehditler ve Olaylar sayfalarının iç düzeni (özet kartları, filtre formu, tablolar) henüz yeni sisteme taşınmadı; kabuk, renkler ve derin bağlantılar yeni. → TASKS.md V2-01c.
* Klasik "Genel bakış" (`/overview`) Ağ İzleme altında korunuyor.
* Inter yazı tipi kendi barındırılmıyor (Segoe UI Variable devreye girer).
* E2E ve ana API testleri Docker açıkken çalıştırılmalı.
* Yerel tarayıcı doğrulaması Windows'ta yapıldı; Npcap/fiziksel ağ gerektiren canlı yakalama **denenmedi**. Canlı veriler yalnız fixture profilinde görüldü.
* Fixture proxy yalnız tasarım incelemesi içindir; dağıtım paketine girmez.

## 5. Durum

```
TECHNICAL_STATUS: PARTIAL      (birim/tip/lint/build PASS; E2E ve ana API testleri Docker olmadan çalıştırılamadı)
VISUAL_STATUS: REVIEW_REQUIRED
PRODUCTION_STATUS: NOT_APPROVED
```
