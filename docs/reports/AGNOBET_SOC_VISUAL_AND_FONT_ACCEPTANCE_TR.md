# AğNöbet — Font Lisansları ve SOC Görsel Kabul Raporu

Tarih: 2026-12-08 · Önceki rapor: `AGNOBET_VIRTUAL_LAB_HARDENING_TR.md`

Bu görevde yeni IDS modeli, dedektör veya büyük özellik eklenmedi.

Güvenlik kapsamı:
- Fiziksel veya sanal yakalama başlatılmadı; `dumpcap` hiç çalışmadı (oturum sonunda süreç sayısı 0).
- PortScan laboratuvar taraması yapılmadı, ağa paket gönderilmedi.
- AFET360, Docker, WSL, PostgreSQL ve Redis süreçlerine dokunulmadı.
- Mevcut modeller ve ZIP'ler değiştirilmedi.
- Yeni ZIP üretilmedi, commit/push yapılmadı.

> **Önemli:** Bu rapordaki ekran görüntüleri **görsel kabul** içindir, **canlı veya lab tespit kabulü değildir.**
> - Lab alarmları, sahte (mock) `dumpcap` süreciyle beslenen, bellekte üretilmiş sentetik loopback paketlerinden (127.77.0.10 → 127.77.0.20) oluştu.
> - Bu paketler gerçek Windows SOC API'sinden (`server.LabServer`) geçti; ağa hiçbir paket çıkmadı.

---

## 1. Font lisanslarının durumu — PASS

### Doğrulama yöntemi

Her WOFF2 dosyasının OpenType `name` tablosu okundu. Okuma, Node'un yerleşik brotli desteğiyle yazılmış küçük bir betikle yapıldı; ek bağımlılık kurulmadı.

| Aile | Dosya | Sürüm (nameID 5) | Telif (nameID 0) | Lisans URL (nameID 14) |
|---|---|---|---|---|
| Poppins | 4 ağırlık × latin/latin-ext (8 dosya) | 4.004 | Copyright 2020 The Poppins Project Authors | scripts.sil.org/OFL |
| Outfit (değişken) | latin, latin-ext | 1.100 (gftools 0.9.27) | Copyright 2021 The Outfit Project Authors | scripts.sil.org/OFL |
| JetBrains Mono (değişken) | latin, latin-ext | 2.211 | Copyright 2020 The JetBrains Mono Project Authors | scripts.sil.org/OFL |

### Kaynak ve lisans kanıtı

- **Lisans türü:** Resmî `google/fonts` deposundaki `METADATA.pb` dosyalarında üç aile için de `license: "OFL"` yazıyor.
- **Upstream depolar ve commit'ler:**
  - googlefonts/Poppins `738d9d69`
  - googlefonts/Outfit-Fonts `90277380`
  - googlefonts/JetBrainsMono `19371302`
- **Lisans metni:**
  - `google/fonts` deposundan (`ofl/<aile>/OFL.txt`) indirildi; uydurulmadı ve değiştirilmedi.
  - Üç metin de "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007" gövdesini içeriyor.
  - Aralarındaki tek fark URL'deki `http`/`https` ve bir satır sonu boşluğu.
  - Her metnin ilk satırı, fontun kendi telif satırıyla birebir aynı.

### Konum ve paketleme

- **Lisans dosyaları:** `apps/web/public/licenses/fonts/` altında `Poppins-OFL.txt`, `Outfit-OFL.txt`, `JetBrainsMono-OFL.txt` (SHA-256'ları upstream ile aynı).
- **Manifest:** Aynı klasördeki `fonts-manifest.json`, 12 dosyanın her biri için sürüm, SHA-256, telif ve lisans dosyasını listeliyor.
- **Paket dahil etme:** `deploy/professional-live/build.py` `public/` klasörünü Windows paketine zaten kopyalıyordu.
- **Yeni koruma:** `check_font_licenses()` eklendi. Lisans ya da manifest eksikse veya metin OFL 1.1 değilse paketleme durduruluyor.
- **Sunum:** Çalışan SOC lisansları `/licenses/fonts/<dosya>` adresinden sunuyor (200, `text/plain`; tarayıcıda doğrulandı).
- **Kaynak notu:** `src/app/fonts/FONTS-LICENSE.md` telif tablosunu, dosya hash'lerini ve upstream kaynağı belgeliyor.
- **Testler:** Yeni `test_font_licenses.py` (3 test):
  - manifest ↔ dosya ↔ hash ↔ telif ↔ OFL eşleşmesi;
  - CSS'in yalnız listelenen yerel fontlara başvurması ve uzak font adresi olmaması;
  - lisans silinince, bozulunca veya manifest yokken paketlemenin reddedilmesi.

Sonuç: Doğrulanamayan font kalmadı. Sistem fontu yedeğine geçmeye gerek olmadı; ölçü ayarlı yedekler (`Poppins Fallback` vb.) zaten tanımlı.

## 2. Görsel kabul ortamı

- **Backend:**
  - Sürücü: `docs/evidence/soc-visual-acceptance/run_visual_profile.py`.
  - Gerçek `LabServer`, 127.0.0.1:47632 üzerinde ve geçici profille çalıştı (profil sonra silindi).
  - Tohum verisi: iki sanal lab oturumu, biri orta (40 port), biri yüksek (150 port). `dumpcap` yerine sahte süreç kullanıldı.
- **Frontend:**
  - İnternetsiz derlenmiş production **standalone** sunucu (`node server.js`, 127.0.0.1:47631).
  - `static/` ve `public/`, `build.py` ile aynı yerleşimle kopyalandı.
- **Giriş:** Yalnız bu oturum için üretilen tek kullanımlık bir test parolasıyla yapıldı; geçici profille birlikte silindi.
- **Offline replay:** Showcase PCAP kataloğu kaynak ağaçta yok, bu yüzden `offline_replay` tohumlanamadı (`invalid_input`). Ekranlarda Offline Replay sayısı 0.
- **Görüntü boyutları:** 1366×768, 1280×800, 375×812. Dil: TR ve EN.

## 3. Görsel kabul sonuçları

| Ekran | Kontrol | Sonuç |
|---|---|---|
| Live Network | Kapsam çipi "İzole sanal laboratuvar · Npcap loopback · fiziksel ağ değil"; durum "Durduruldu" / "Stopped" | PASS |
| Live Network | Kart başlığı "LIVE · Yakalama durumu" idi, oysa oturum lab'dı | **FAIL → düzeltildi:** artık "SANAL LAB · Yakalama durumu" / "VIRTUAL LAB · Capture status"; fiziksel yakalamada "LIVE" kalıyor |
| Live Network (IDS) | Sekmeler Canlı 0 / Sanal lab 2 / Offline replay 0; lab alarmları yalnız "Sanal lab" sekmesinde; "Fiziksel ağ değildir; asla canlı sayılmaz" notu | PASS |
| Live Network (IDS) | Bildirim yalnız canlı alarmda; lab alarmı bildirim üretmedi | PASS |
| Live Network | 375 px'te IDS kaynak sekmeleri sayfayı 27 px taşırıyordu (scrollWidth 402) | **FAIL → düzeltildi:** sekmeler satır kaydırıyor (scrollWidth 375) |
| Live Network | DDoS Shadow kartı: "API bu işlem için Shadow Mode özeti döndürmedi" | PASS (dürüst durum; `flow_features` kapalı) |
| Detections | Özet "8 Laboratuvar · 0 Gerçek · 2 Sanal lab (izole)"; canlı sayısı yok; satırlarda "Sanal lab (izole)" rozeti | PASS |
| Detection detayı | Rozet ve "Fiziksel ağ değildir; canlı tespit sayılmaz" notu; koşullar 150 ≥ 20, payload 0 ≤ 0,2 | PASS |
| Incidents | Özet "2 Sanal lab (izole)"; satır rozetleri; sentetik kayıtlar Laboratuvar rozetini koruyor | PASS |
| Incident Details | Rozet; kanıt zinciri "İzole sanal lab yakalaması → Paket başlığı → Sanal lab sinyali → Sanal lab alarmı → Olay"; 8/8 maskeli örnek, kayıt `virtual-lab-ring-buffer:<satır>` | PASS |
| Orbital | 0 düğüm sorunu yok: 2 maskeli uç, 8 ilişki, 8 gözlem; kapsam notu "Sanal lab (izole, fiziksel değil)"; seçili ilişkide maskeli örnek kanıt; coğrafya yok | PASS |
| Orbital | Sayfada ham sanal lab adresi yok. Görülen `10.30.0.x` adresleri olay seçicideki sentetik `lab_simulation` kayıtlarına ait | PASS |
| Model Lab | Modeller "UNVERIFIED · artifact_unavailable" (kaynak ağaçta model dosyası yok); canlı model ve DDoS sınıflandırması "engelli" olarak açıkça yazıyor | PASS (dürüst durum) |
| TR/EN | Tüm ekranlar iki dilde; ham `stopped` yazısı yok | PASS |
| Taşma | 6 ekran × 3 boyutta yatay sayfa taşması: düzeltmeden sonra yok | PASS |
| Fontlar | Poppins, Outfit, JetBrains Mono `/_next/static/media`'dan yüklendi; Google'a istek yok | PASS |

### Konsol hataları

Uygulama kaynaklı JavaScript hatası yok. Kaynak yükleme hataları şunlar:

- **`503 /health/ready`** (her sayfada): Backend bu ortamda kısıtlı modda (Suricata/Zeek kapalı, disk kotası doğrulanmadı). Üst bardaki "KISITLI / DEGRADED" rozetiyle tutarlı; beklenen durum.
- **`404 /api/v1/windows/replay`** (Model Lab): Showcase kataloğu kaynak ağaçta yok; arayüz "Önceki replay kanıtı yüklenemedi" uyarısını gösteriyor. Paketlenmiş sürümde katalog bulunur.
- **`ERR_CONNECTION_REFUSED`, `401`, bir kez `500`:** Yalnız bu çalışma sırasında backend'i yeniden başlattığım anlarda görüldü. Sunucular ayakta ve oturum geçerliyken tekrarlanmadı. `500`'ün kesin kaynağı belirlenemedi; yeniden başlatma penceresine denk geliyor.

### Küçük gözlemler (düzeltilmedi, kozmetik)

- Detections tablosunda maskeli uç etiketleri dar sütunda kelime ortasından kırılıyor ("c9 f4a852").
- Orbital alt başlığı her modda "Tarihsel / çevrimdışı gözlemler" diyor. Lab olayı seçildiğinde altındaki kapsam notu bunu düzeltiyor.
- IDS kartının başlığı "Canlı IDS alarmları" olarak kalıyor. Sanal lab sekmesinde altındaki not kaynağı açıkça belirtiyor.
- EN arayüzde tarih alanı yer tutucusu "gg.aa.yyyy". Bu, tarayıcının yerel ayarından gelen yerel `<input type="datetime-local">` davranışı.
- Aynı lab hedefine iki ayrı oturum iki ayrı alarm (orta ve yüksek) üretti. Nedeni, uç maskelerinin oturuma özgü olması ve dedup anahtarının farklılaşması; tasarım gereği. Aynı oturum içindeki birleştirme birim testlerinde doğrulanıyor.

## 4. Ekran görüntüleri

Klasör: `docs/evidence/soc-visual-acceptance/screenshots/` (20 dosya, maskeli ve sentetik veri)

| # | Dosya | İçerik |
|---|---|---|
| 01 | `01-live-capture-sanal-lab-durduruldu-tr-1366.jpg` | SANAL LAB başlığı, Durduruldu, kapsam çipi (düzeltme sonrası) |
| 02 | `02-live-ids-sekmeler-canli0-sanallab2-tr-1366.jpg` | Canlı 0 / Sanal lab 2 ayrımı |
| 03 | `03-live-ids-lab-alarm-kartlari-tr-1366.jpg` | Yüksek ve orta lab alarm kartları |
| 04–06 | `04-detections-…`, `05-…`, `06-…` | Detections özet, rozetler, detay notu |
| 07–09 | `07-incidents-…`, `08-…`, `09-…` | Incidents özet, detay, kanıt zinciri |
| 10–12 | `10-orbital-…`, `11-…`, `12-…` | Orbital kapsam, maskeli uçlar, örnek kanıt |
| 13 | `13-model-lab-durumlar-tr-1366.jpg` | Model Lab durumları |
| 14–17 | EN 1366 ve 1280×800 | Detections, Incident, Orbital, Model Lab |
| 18–20 | EN 375×812 | Live (düzeltme sonrası), Incident, Orbital |

Not: 02–13 ilk derlemeden alındı. Düzeltmeler yalnız yakalama kartı başlığını ve 375 px sekme kaydırmasını değiştirdi; bunlar 01 ve 18'de yeniden doğrulandı.

## 5. Test sonuçları

| Test | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`) | **152 passed** (149 + 3 font lisansı testi) |
| Vitest | **37 dosya, 607 test passed** (+2 yakalama başlığı testi: TR/EN lab, fiziksel LIVE) |
| TypeScript `tsc --noEmit` | temiz |
| ESLint `--max-warnings=0` | temiz |
| İnternetsiz production build (proxy kapalı porta yönlendirildi) | iki kez başarılı (düzeltme öncesi ve sonrası). Çıktıda Google Fonts referansı yok; 12 woff2 paketlendi. Derleme dizinleri silindi |
| Standalone sunucuda lisans dosyası erişimi | 200, OFL 1.1 |
| `graphify update .` | güncellendi |

Bu görevde değişen dosyalar:
- **Font ve lisans:**
  - `apps/web/public/licenses/fonts/*` (yeni)
  - `apps/web/src/app/fonts/FONTS-LICENSE.md`, `apps/web/src/app/fonts.css` (yorum)
  - `deploy/professional-live/build.py`, `deploy/professional-live/test_font_licenses.py` (yeni)
- **Arayüz düzeltmeleri:**
  - `apps/web/src/components/windows-live/live-network.tsx` (yakalama başlığı)
  - `apps/web/src/components/windows-live/live-alerts.tsx` (sekme kaydırma)
  - `ddos-shadow.test.tsx` (2 test)
- **Kanıt:** `docs/evidence/soc-visual-acceptance/run_visual_profile.py` (yeni) ve ekran görüntüleri.

## 6. Gerçek lab kabulünden ayrı kalan konular

Bunlar kod veya görsel düzeyde kapatılamaz; ayrı izin gerektirir.

1. **Yüksek seviye PortScan:** Gerçek izole lab oturumunda canlı kabul. Bu görevde yalnız sentetik ve mock ile gösterildi.
2. **DDoS Gölge Modu:** `flow_features` açık gerçek bir lab oturumunda `lab_research_shadow` pencerelerinin gözlenmesi. Kaynak ağaçta CICIDS değerlendirme dosyası yok.
3. **Offline replay ve Model Lab:** Paketlenmiş showcase PCAP'leri ve model dosyalarıyla kontrol. Kaynak ağaçta yoklar; mevcut modellere ve ZIP'lere dokunulmadı.
4. **Diğer dedektörler** (auth, DNS, beacon, outbound, flood): İzole lab'da canlı kabul.
5. **Paket testi:** `build.py stage` ile gerçek bir paket hazırlanıp lisans korumasının uçtan uca çalıştırılması. ZIP üretilmediği için yapılmadı; koruma birim testiyle doğrulandı.

## 7. PASS / FAIL / BLOCKED tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | Font kaynak ve sürüm doğrulaması (name tablosu ve google/fonts METADATA) | PASS |
| 2 | Lisans OFL 1.1 doğrulaması | PASS |
| 3 | Resmî OFL metinleri eklendi, değiştirilmedi | PASS |
| 4 | Lisansların pakete dahil edilmesi ve eksikse paketlemenin durması | PASS (birim testi; gerçek paket NOT RUN) |
| 5 | Live Network `live` / `lab_live` ayrımı | PASS (başlık hatası düzeltildi) |
| 6 | "Sanal lab (izole)" rozetleri (Detections, Incidents, detaylar) | PASS |
| 7 | "Durduruldu" / "Stopped" çevirisi | PASS |
| 8 | Shadow Mode durumları (alarm değil; özet yoksa açıkça belirtiliyor) | PASS |
| 9 | Lab alarm ve olay kanıtları (maskeli örnekler, zincir) | PASS |
| 10 | Orbital maskeli örnekler, 0 düğüm sorunu yok | PASS |
| 11 | Model Lab dürüst durumlar | PASS |
| 12 | TR/EN | PASS |
| 13 | 1366×768 / 1280×800 / 375×812 taşma | PASS (375 px sekme taşması düzeltildi) |
| 14 | Konsol: uygulama JS hatası yok | PASS (503 health ve 404 replay ortamdan kaynaklı, yukarıda açıklandı) |
| 15 | Offline replay görsel kontrolü | BLOCKED (showcase kataloğu kaynak ağaçta yok) |
| 16 | DDoS Shadow canlı/lab pencere görünümü | BLOCKED (`flow_features` kapalı) |
| 17 | Backend 152 / Vitest 607 / tsc / ESLint / offline build | PASS |
| 18 | Yeni yakalama, tarama, ZIP, commit/push | Yapılmadı (kural gereği) |
