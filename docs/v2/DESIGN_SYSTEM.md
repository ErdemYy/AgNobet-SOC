# AğNöbet 2.0 — Tasarım Sistemi ("Akış")

MASTER-08, 25 Aralık 2026; MASTER-17 ile yenilendi, 29 Aralık 2026 (lacivert zemin, turkuaz vurgu, tek yüzey biçimi).

Kaynak: `apps/web/src/app`. `globals.css` katmanları şu sırayla alır: `soc.css`, `v2.css` (renk token'ları), `entry.css` (giriş, tanıtım, hata), `akis.css` (kabuk ve ana ekranlar), `surface.css` (ortak yüzey, köşe ve ışık; son söz), `network-map.css` (ağ haritası). Token'lar `.cc-app` kapsamındadır. Açılış sayfası kendi yerleşimini korur.

Görünümün kuralları:

* Her ekranda tek güçlü merkez.
* Bir panel (`.sf`) tek bir cevabı taşır. Liste, form ve metin zeminde durur, ince çizgiyle ayrılır. Panelin içine panel konmaz.
* Turkuaz "akıyor", kehribar "bakılması gerekir", kırmızı yalnız ciddi durum demektir.
* Renk hiçbir zaman tek başına bilgi vermez; aynı şeyi bir söz de söyler.

## 1. Renk

| Token | Değer | Kullanım |
|---|---|---|
| `--color-bg` | `#090e1a` | Sayfa zemini |
| `--color-surface` | `#0f1628` | Menü, panel, diyalog |
| `--color-surface-2` | `#121b2e` | Yükseltilmiş yüzey |
| `--color-fg` | `#eef3fb` | Ana metin |
| `--cc-text-2` | `#adbbd1` | Sütun başlığı, not |
| `--color-muted` | `#94a4be` | İkincil metin |
| `--color-primary` | `#4fe8d8` | Ana düğme, etkin yer, gelen trafik |
| `--soc-link` | `#8df0e6` | Bağlantı |
| `--ak-blue`, `--color-violet` | `#74b6ff` | Giden trafik |
| `--color-success` / `warning` / `danger` | `#5fe3b2` / `#ffc473` / `#ff6b7a` | Durum |
| `--cc-sev-*` | critical `#ff6b7a`, high `#ff9a62`, medium `#ffc473`, low `#74b6ff`, info `#94a4be` | Önem |
| `--ak-line` | `#1c2840` | İnce ayırıcı çizgi |

Yüzey: `--sf` (panel zemini), `--sf-line` (kenar), `--sf-edge` (üst ışık), `--r-control` 10 px, `--r-item` 14 px, `--r-panel` 20 px.

Eski modüllerin `--soc-*` token'ları da bu palete bağlıdır.

## 2. Kontrast (WCAG 2.2) — `node scripts/v2_contrast.mjs`

25 çift ölçülür, hepsi PASS (29 Aralık 2026).

| Çift | Oran | Gereken |
|---|---:|---:|
| Ana metin / zemin | 17,30:1 | 4,5:1 |
| Vurgu / zemin | 12,73:1 | 4,5:1 |
| Ana düğme metni / vurgu | 12,33:1 | 4,5:1 |
| İkincil metin / yükseltilmiş yüzey | 6,80:1 | 4,5:1 |
| Kritik / yüzey (metinlerde en düşük) | 6,55:1 | 4,5:1 |
| Derecesiz nokta / yüzey | 4,24:1 | 3:1 |
| Alan kenarı / alan zemini (en düşük) | 3,53:1 | 3:1 |

## 3. Tipografi

* Yazı tipi Outfit; uygulamanın içinde gelir, internetten alınmaz (`fonts.css`). Yedeği Segoe UI.
* Sayfa başlığı 27–38 px, izleme süresi 46–82 px, durum sözü 20–25 px. Boyutlar pencereye göre değişir.
* Saatler Windows sürümünde bu bilgisayarın saatidir, sunucu sürümünde UTC'dir ve öyle yazar (`lib/clock-zone.ts`). Süre ve sayılar eşit genişlikli rakamla yazılır (`tabular-nums`); değer değişince satır oynamaz.

## 4. Yerleşim

* Üst çubuk 68 px, telefonda 58 px. Ortada altı bölüm: İzleme, Cihazlar, Tehditler, Durum ve kayıtlar, Ölçüm ve analiz, Yönetim (yalnız yönetici). Bölümün sayfaları çubuğun altında sekmedir. 1.200 pikselin altında son üçü **Diğer** menüsüne geçer. Bütün sayfalar Ctrl K ile aranır. Yan menü yok.
* 768 px altında üç yer ve Diğer, 64 px'lik alt çubuğa iner. Süren oturum şeridi onun üstünde durur ve içeriği örtmez.
* İçerik en çok 1.320 px genişler. İzleme ekranı bütün genişliği kullanır.
* Ana ekran bir soruyu cevaplar; ayrıntı sekmede veya katlanan bölümdedir.
* Dokunmatik ekranda her hedef en az 44 px.

## 5. Bileşenler

| Bileşen | Dosya | Not |
|---|---|---|
| `MonitorView` | `akis/monitor-view.tsx` | Durum, süre, tek düğme, özet, uyarı satırı |
| `HomePanels` | `akis/home-panels.tsx` | Düğmenin altındaki beş cevap: trafik, uyarılar, son hareketler, cihazlar, yapay zekâ |
| `TrafficMix` | `live-network/traffic-mix.tsx` | Protokol halkası, yerel/internet payı, en çok konuşulan adresler |
| `ModelRows` | `ml/model-rows.tsx` | Üç model, her biri kendi ölçeği ve eşiğiyle aynı zaman ekseninde |
| `NetBackdrop` | `shell/net-backdrop.tsx` | Giriş ekranının çizilmiş ağı; ölçüm değildir |
| `FlowRing` | `akis/flow-ring.tsx` | Canvas halka: kapalı, geçiş, açık, bilinmiyor. Işığın gücü ölçülen trafikle artar (`flowOf`); alarm çizimi değiştirmez |
| `AppNavigation` | `shell/app-navigation.tsx` | Üst çubuk, Diğer menüsü, telefonda alt çubuk |
| `SessionBar` | `live-network/session-bar.tsx` | 1.024 px altında süren oturum ve durdurma: Trafik ayrıntıları, Güvenli deneme, Cihazlar, Tehditler |
| `Tabs` | `ui/tabs.tsx` | Klavyeyle gezilen sekmeler |
| `DevicesView`, `DeviceMap`, `SourcePanel` | `devices/` | Liste ve harita aynı veriyi gösterir; `null` hiçbir zaman 0 olmaz |
| `AiNow`, `SourcesNow` | `ml/ai-now.tsx`, `sensors/sources-now.tsx` | Sayfanın ilk cümlesi: bugün ne çalışıyor |
| `StatusCell`, `Panel`, `Resource`, `EventsTable` | `command-center/panels.tsx` | Genel durum sayfasında; eksik veri 0 değildir |
| `Topology` | `command-center/topology.tsx` | Genel durum sayfasındaki bağlantı çizimi |
| `ThreatList`, `SignalDrawer` | `command-center/threats.tsx` | Çekmecede odak yönetimi ve Escape |

## 6. Hareket

* Eğri `cubic-bezier(.2, .7, .2, 1)`. Sayfa girişi 280 ms, sekme 220 ms, menü 240 ms, ayrıntı paneli 260 ms.
* Üst çubuktaki düğme süs hareketini durdurur; izlemeyi durdurmaz. Seçim yapılmadıysa sistemin "hareketi azalt" ayarı geçerlidir.
* Çizgiler `lib/smooth-path.ts` ile yumuşar; eğri hiçbir noktada ölçülen değerlerin dışına taşmaz. Eksik ölçüm çizgiyi böler.
* Halka saniyede en çok 30 kez çizilir. Gizli sekmede, ekran dışında ve izleme kapalıyken çizim durur.
* Maliyeti: hareket açıkken İzleme ekranı ana iş parçacığının %5,69'unu, azaltılmışken %2,45'ini kullanır ([ölçüm](../evidence/master-08/performance.json)).

## 7. Yeni bağımlılık yok — gerekçe

Grafik, topoloji ve ikonlar için kütüphane (Recharts, D3, react-flow, lucide) eklenmedi:
* CSP `strict-dynamic` + nonce; bazı grafik kütüphaneleri satır içi stil/eval varsayımları taşıyor.
* Paket boyutu ve çevrimdışı (Windows standalone) dağıtım.
* İhtiyaç küçük: iki seri çizgi grafik, çubuklar, ≤ 24 düğümlü radyal topoloji.
V2-02'de topoloji büyürse (yüzlerce düğüm, kuvvet yerleşimi) lisans/güvenlik/performans karşılaştırmasıyla yeniden değerlendirilecek.

## 8. DEMO verisi kuralı

Uygulama kodu fixture verisi içermez. Tasarım incelemesi için `scripts/v2_fixture_proxy.mjs` yalnız `scripts/v2_fixture_api.py`'nin geçici API'si önünde çalışır ve web derlemesi `NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture` ile yapılır; bu bayrak **DEMO VERİ** etiketlerini açar ve köken/canlılık metinlerini demo karşılıklarıyla değiştirir (`i18n/demo-profile.ts`). Bayraksız derlemede etiket yoktur ve fixture uçları hiç yoktur. Ayrıntı: `V2-01C_REPORT.md` §3.
