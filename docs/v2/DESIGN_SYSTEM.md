# AğNöbet 2.0 — Tasarım Sistemi (Cyber Command Center)

Kaynak: `apps/web/src/app/v2.css` (`globals.css` içinden içe aktarılır). Token'lar `.cc-app` kapsamındadır ve oturum açılmış bütün modüllerde geçerlidir. UI-03'ten beri giriş, tanıtım, 404 ve hata ekranları da bu kapsamı kullanır (`entry.css`); açılış sayfası kendi yerleşimini korur, renkleri `globals.css` üzerinden aynıdır.

## 1. Renk token'ları (V2-01B)

Tailwind token'ları (`--color-*`) `.cc-app` içinde yeniden tanımlanır; böylece eski modüller de aynı paleti alır. Ek token'lar `--cc-*`.

| Token | Değer | Kullanım |
|---|---|---|
| `--color-bg` | `#070c14` | Sayfa zemini |
| `--color-surface` | `#0c1520` | Paneller, durum şeridi |
| `--color-surface-2` | `#111c2a` | Yükseltilmiş yüzey |
| kenar çubuğu | `#09111b` | Navigasyon zemini |
| `--color-fg` | `#eef3f8` | Birincil metin |
| `--color-muted` | `#93a1b5` | İkincil metin |
| `--color-primary` | `#37c6df` | Tek vurgu: değerler, etkin öğe, odak, grafik |
| `--cc-primary-soft` | `rgb(55 198 223 / .11)` | Etkin navigasyon / seçili zemin |
| `--color-success` / `warning` / `danger` | `#36ba88` / `#e8ad53` / `#e75665` | Durum |
| `--cc-sev-*` | critical `#e75665`, high `#ee8a4f`, medium `#e8ad53`, low `#6aa7e8`, info `#93a1b5` | Önem noktaları |
| DEMO | metin `#f5cd8f`, kenar `rgb(232 173 83 / .45)` | Yalnız fixture profili |

Önem asla yalnız renkle verilmez: hap ve tablolarda metin etiketi vardır. Gradyan, neon, parıltı kullanılmaz.

## 2. Kontrast (WCAG 2.2) — `node scripts/v2_contrast.mjs`

23 çift ölçülür, hepsi PASS. Metin çiftlerinde en düşük: eksen etiketi `#8191a7`/surface **5.72:1**; ikincil metin `#93a1b5`/surface 7.00:1; vurgu `#37c6df`/surface 9.01:1; birincil düğme metni `#04141a`/primary 9.20:1. Durum işaretleri (3:1 gerekli): danger/surface 5.17:1.

## 3. Tipografi

* Metin: `"Inter", "Segoe UI Variable Text", "Segoe UI", system-ui`. Inter kendi barındırılmıyor (V2-08).
* Sayısal/teknik: mono + `tabular-nums` (saatler, IP'ler, uç etiketleri).
* Ölçek: 11–12 (eksen, ince not) · 13 (tablo başlığı, meta) · 14 (gövde, tablo) · 15 (navigasyon, hücre etiketi) · 17 (panel başlığı) · 28 (durum değeri, sayfa başlığı; mobilde 24).

## 4. Yerleşim

* Kenar çubuğu 232 px (ray 72 px), üst çubuk 64 px. ≤1023 px kenar çubuğu çekmece olur.
* Komuta Merkezi: başlık → (izleme bandı) → **durum şeridi** (5 hücre) → satır A `1.55fr | 1fr` (topoloji | tehditler + AI) → satır B `1.15fr | 1fr` (trafik | son olaylar).
* Satırlar **container query** ile kırılır: içerik ≥ 960 px iki sütun, altı tek sütun. Durum şeridi: 5 sütun; ≤860 px ikonlar gizlenir; ≤600 px 2 sütun (son hücre tam genişlik).
* Üst çubuk: <1280 veri kaynağı yalnız nokta (metin ekran okuyucuda), <1024 zaman aralığı sayfa başlığına iner, <768 arama gizlenir, <640 dil seçimi çekmeceye taşınır.
* Dokunma: kaba işaretçide filtre, segment ve tablo satırları ≥ 44 px.

## 5. Bileşenler

| Bileşen | Dosya | Not |
|---|---|---|
| `StatusCell` | `command-center/panels.tsx` | `Metric`: değer · yükleniyor · durum (`idle`, `unavailable`, `unsupported`, `error`, `restricted`) — eksik veri hiçbir zaman 0 değildir |
| `Panel` | aynı | başlık, araçlar, "Tümünü gör" bağlantısı, fixture profilinde DEMO çipi |
| `Resource` | aynı | yükleniyor / kısıtlı / desteklenmiyor / hata + yeniden dene |
| `TopologyTree` | aynı | `buildTree` (lib/command-center.ts): merkez + komşular, şüpheli kenar kırmızı, "+n uç" Yörünge'ye; düğümler `aria-pressed` düğmeler |
| `TrafficChart` | aynı | paket/sn ↔ bit/sn segment, HTML eksenler, SVG alan; `role="img"` + metin özeti |
| `EventsTable` | aynı | sinyal (çekmece), olay (bağlantı), canlı oturum kayıtları |
| `ThreatList` / `SignalDrawer` | `threats.tsx` | kompakt satır; modal çekmece, odak yönetimi, Escape |
| `SensorStatus`, `DemoBadge`, `DataSourceBadge` | `shell/topbar-tools.tsx` | sensör sayısı okunamazsa "bilinmiyor", 0 değil |
| Navigasyon | `shell/app-navigation.tsx` | grup = `button[aria-expanded]` + `ul[hidden]`; ray kipinde ikon bağlantı |

## 6. Hareket

120 ms (renk/zemin) ve 180 ms (chevron, açılır pencere) — yalnız opaklık/dönüşüm/renk. `prefers-reduced-motion: reduce` altında iskelet, dönen yenile simgesi, çekmece ve geçişler kapanır.

## 7. Yeni bağımlılık yok — gerekçe

Grafik, topoloji ve ikonlar için kütüphane (Recharts, D3, react-flow, lucide) eklenmedi:
* CSP `strict-dynamic` + nonce; bazı grafik kütüphaneleri satır içi stil/eval varsayımları taşıyor.
* Paket boyutu ve çevrimdışı (Windows standalone) dağıtım.
* İhtiyaç küçük: iki seri çizgi grafik, çubuklar, ≤ 24 düğümlü radyal topoloji.
V2-02'de topoloji büyürse (yüzlerce düğüm, kuvvet yerleşimi) lisans/güvenlik/performans karşılaştırmasıyla yeniden değerlendirilecek.

## 8. DEMO verisi kuralı

Uygulama kodu fixture verisi içermez. Tasarım incelemesi için `scripts/v2_fixture_proxy.mjs` yalnız `scripts/v2_fixture_api.py`'nin geçici API'si önünde çalışır ve web derlemesi `NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture` ile yapılır; bu bayrak **DEMO VERİ** etiketlerini açar ve köken/canlılık metinlerini demo karşılıklarıyla değiştirir (`i18n/demo-profile.ts`). Bayraksız derlemede etiket yoktur ve fixture uçları hiç yoktur. Ayrıntı: `V2-01C_REPORT.md` §3.
