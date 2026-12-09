# AğNöbet — Model Lab Bellek Kaynağı ve Tarayıcı Replay Kabul Raporu

Tarih: 2026-12-09 · Önceki rapor: `AGNOBET_SAFE_CONTINUATION_ACCEPTANCE_TR.md`

## Özet

| Soru | Cevap |
|---|---|
| Güncel RAM durumu | 15.610 MiB fiziksel RAM. Kullanılabilir bellek ölçüm boyunca 577 → 1.797 → ~3.000 → **4.690 MiB** arasında değişti (sonuncusu görev sonunda). Commit: 23.542 MiB sınırın 21.699 MiB'ı kullanılıyordu (boş 1.842 MiB); görev sonunda boş commit **4.318 MiB**. |
| Bellek kısıtının nedeni | Başka bir projenin (`C:\Proje\S`, Tauri masaüstü uygulaması) **Rust release derlemesi**. Tek bir `rustc.exe` süreci yaklaşık **2,1 GiB** tutuyordu. Opera GX, Claude ve Antigravity birlikte ~4,7 GiB çalışma kümesiyle buna eklendi. Derleme kendiliğinden bitince kullanılabilir bellek 4,7 GiB'a çıktı. |
| Model Lab tarayıcı replay'i | **PASS**. Uzun DDoS replay'i izole profilde tarayıcıdan çalıştırıldı; ekrandaki 11 alan API ile birebir eşleşti. |
| Güvenlik eşiği | **Değiştirilmedi, atlanmadı.** 2 GiB host rezervi ve 1 GiB commit rezervi aynen duruyor; yeni bir testle sabitlendi. |
| PortScan sanal lab RAM uygunluğu | Görev sonunda **uygun** (4.690 MiB, eşik 2.144 MiB). Ancak bellek başka projelerin işine göre dalgalanıyor; test başında yeniden ölçülmeli (bölüm 6). |

## Güvenlik kapsamı

- Wi-Fi yakalaması, PortScan taraması, flood ya da laboratuvar saldırısı başlatılmadı. Test profilinde yakalama durumu baştan sona `idle` kaldı; `dumpcap`/`tshark` sayısı 0.
- Hiçbir kullanıcı süreci kapatılmadı ya da durdurulmadı: AFET360, Rust/cargo, Opera, Antigravity, Node, Python, WSL dahil. Yalnız bu görevde başlatılan test süreçleri kapatıldı (bölüm 5).
- RAM eşiği değiştirilmedi.
- Commit/push yapılmadı, yeni ZIP üretilmedi.
- Ölçümler salt-okunurdu: `GetPerformanceInfo` (kapının kendi `windows_budget.snapshot` işlevi), `Win32_Process`, `Get-Process`.

---

## 1. RAM ve commit ölçümü

Ölçüm, Model Lab kapısının kullandığı işlevle (`windows_budget.snapshot`) yapıldı. Böylece raporlanan değer, kapının gördüğü değerle aynı.

| Ölçüm | İlk okuma | Görev sonu |
|---|---|---|
| Fiziksel RAM | 15.610 MiB | 15.610 MiB |
| Kullanılabilir RAM | **1.797 MiB** | **4.690 MiB** |
| Commit kullanımı / sınır | 21.699 / 23.542 MiB | — |
| Boş commit | 1.842 MiB | 4.318 MiB |
| Sistem önbelleği | 1.731 MiB | — |
| Çekirdek belleği | 3.772 MiB | — |
| Süreç sayısı | 327 | — |

Önceki görevde (aynı gün) tarayıcı replay'i sırasında kullanılabilir RAM **577 MiB** idi.

Bir dakikalık örnekleme (10 sn aralıkla 7 okuma, `rustc` hâlâ çalışırken): kullanılabilir RAM 2.881–3.066 MiB, boş commit 3.254–3.372 MiB. Kısıt anlıktı ve başka projelerin iş yüküne bağlıydı.

### Kapının tam koşulu (koddan)

| İşlem | Kullanılabilir RAM | Boş commit |
|---|---|---|
| Soğuk Model Lab işçisi (`model_runtime.MEMORY_MIB = 256`) | ≥ 2 GiB + 256 MiB = **2.304 MiB** | ≥ 1 GiB + 256 MiB = **1.280 MiB** |
| Sıcak işçi (zaten çalışıyorsa) | ≥ 2.048 MiB | ≥ 1.024 MiB |
| IDS replay (`reserve(64)`) | ≥ **2.112 MiB** | ≥ 1.088 MiB |
| Yakalama / sanal lab oturumu başlatma (`reserve(96)`) | ≥ **2.144 MiB** | ≥ 1.120 MiB |

İlk okumada (1.797 MiB) soğuk işçi, IDS replay ve lab oturumu kapıdan **geçemezdi**. Görev sonunda (4.690 MiB) üçü de geçer.

## 2. Süreç sınıflandırması (ilk okuma, çalışma kümesi toplamı)

### Kullanıcıya ait projeler ve uygulamalar

| Süreç ailesi | Adet | Çalışma kümesi | Özel bellek | Kaynak |
|---|---|---|---|---|
| `rustc.exe` | 1 | **2.131 MiB** | 2.179 MiB | `C:\Proje\S` · `pnpm → tauri build --no-bundle → cargo → rustc` (crate `s-desktop`, release). **Asıl tüketici.** |
| `opera.exe` (Opera GX) | 17 | 1.971 MiB | 1.437 MiB | Tarayıcı; en büyük sekme ~683 MiB |
| `claude.exe` | 11 | 1.895 MiB | 2.155 MiB | Claude masaüstü uygulaması + Claude Code oturumları |
| `Antigravity.exe` + `language_server.exe` | 11 | 1.061 MiB | 997 MiB | Antigravity IDE |
| `python.exe` (AFET360) | 2 | ~103 MiB | ~552 MiB | `AFET360\scripts\wildfire_packages.py run-recovery` (uzun süren iş) |
| `node.exe` | 12 | 435 MiB | 1.178 MiB | MCP sunucuları (desktop-commander, pdf), `Documents\İz` vite preview (4173/4179), Antigravity doğrulama betiği, Tauri CLI |
| `python.exe` (graphify MCP, uv) | 8 | ~95 MiB | ~450 MiB | graphify ve diğer MCP araçları |
| Taskmgr | 1 | 194 MiB | 136 MiB | Görev Yöneticisi açık |

### Sistem servisleri

| Süreç | Çalışma kümesi | Not |
|---|---|---|
| `svchost.exe` (101 adet) | 1.397 MiB | Windows servisleri |
| `MsMpEng.exe` | 372 MiB | Microsoft Defender |
| `Memory Compression` | 238 MiB | Windows bellek sıkıştırma |
| `explorer.exe`, `dwm.exe`, `SearchHost.exe`, `StartMenuExperienceHost.exe` | ~430 MiB | Kabuk |
| `msedgewebview2.exe` (6) | 272 MiB | WebView |
| `tailscaled.exe` (2) | 141 MiB | Tailscale |
| `wslservice.exe` | 17 MiB | WSL servisi; çalışan `vmmem`/Docker yok |

### AğNöbet test süreçleri

- İlk okumada çalışan AğNöbet süreci **yoktu** (önceki görevin süreçleri kapatılmıştı).
- Bu görevde başlatılanlar ve ölçülen tepe değerleri:
  - API (`LabServer`): 33 MiB
  - Model işçisi: tepe 23 MiB
  - Web sunucusu (`node server.js`): tepe 121 MiB
  - Bunlara bir tarayıcı sekmesi eklenir.
- Uzun DDoS replay'inin kendisi hafif bir iş (3,72 ms). 2 GiB rezerv, işçinin değil, **makinenin geri kalanının** korunması için konmuş.

## 3. Bellek yetersizliğinin doğru bildirilmesi — PASS

**Backend:** Yeni test `test_low_memory_refuses_replay_before_spawning_a_worker` (`deploy/professional-live/test_readiness_and_showcase.py`) şunları doğruluyor:

- **Eşik sabit:** `HOST_RESERVE == 2 GiB` ve `MEMORY_MIB == 256`. Eşik değişirse test kırılır.
- **Eşiğin 50 MiB üzerindeyken:**
  - Uzun replay `RuntimeFailure("model_resource_pressure")` ile, `stage == "admission"` aşamasında reddediliyor.
  - İşçi süreci **hiç başlatılmıyor** (`process is None`, durum `cold`).
  - IDS replay rezervi de reddediliyor.
- **Eşiğin 100 MiB üzerindeyken:** 64 MiB'lık IDS replay kabul ediliyor, 256 MiB'lık soğuk işçi reddediliyor. Kapılar birbirinden ayrı ve doğru.
- **HTTP eşlemesi:** Sunucu bu durumu `503 {"error": "model_resource_pressure", "stage": "admission"}` olarak döndürüyor. Önceki görevde tarayıcıda gerçek düşük bellekle (577 MiB) gözlendi.

**Frontend:** `replay-catalog.test.tsx` (4 test geçti) şunu doğruluyor: `model_resource_pressure` gelince ekranda genel "Kayıt çalıştırılamadı" yazmıyor. Onun yerine "Replay başlatılmadı: Windows bellek rezervi yetersiz (güvenlik kapısı)" uyarısı çıkıyor.

## 4. Model Lab tarayıcı replay'i — PASS

### Ortam

- **API:** Gerçek `LabServer`, yalnız `127.0.0.1:47632`, yeni geçici profil.
  - Seed yok, yakalama rızası yok, sahte ya da gerçek `dumpcap` yok.
  - Yakalama durumu `idle`.
- **Web:** İnternetsiz derlenmiş Windows-live standalone sunucu, `127.0.0.1:47631`. Derlemede proxy kapalı bir porta (`127.0.0.1:9`) yönlendirildi.
- **Giriş:** Bu profile özel, tek kullanımlık bir test parolası. Parola sonra silindi.
- **Replay öncesi bellek:** 2.829 MiB kullanılabilir, 2.767 MiB boş commit. Kapı geçildi, eşik atlanmadı.

### API ↔ ekran karşılaştırması

"CICIDS2017 Cuma DDoS Uzun Gölge Replay" düğmesine tıklandı.

| Alan | API (`GET /windows/replay` → `evidence`) | Ekranda | Eşleşme |
|---|---|---|---|
| Kaynak | `offline_replay` · `socEvent.detectionSource = offline_replay` | "OFFLINE REPLAY · Çevrimdışı araştırma", `data-source=offline_replay` | ✔ |
| Zaman | `2026-12-09T12:31:51.828885+00:00` | aynı | ✔ |
| Paket | 207.738 | "207.738 paket" | ✔ |
| Durum | `SHADOW_CANDIDATE_OBSERVED` | aynı | ✔ |
| Isınma | 12 | "12 / 12" | ✔ |
| Değerlendirilen pencere | 69 | 69 | ✔ |
| Eşik üstü aday | 64 | 64 | ✔ |
| En yüksek skor / eşik | 5,7293 / 3,1596 | 5,7293 / 3,1596 | ✔ |
| Üretilen alarm / olay | 0 / 0 | "Üretilen alarm 0 · Üretilen olay (incident) 0" | ✔ |
| Geçiş kilometre taşı | 5 | "Değerlendirme zaman çizelgesi · 5" | ✔ |
| Hedef pencere satırı | 12 | "gözlemleri · 12" | ✔ |
| Girdi SHA-256 | `92d8453aeeb7…bddfa9` | aynı | ✔ |
| Kaynak artefakt SHA-256 | `d3139f50…551685` | aynı | ✔ |
| Replay kimliği | `c5b6aeec-259d-4a46-b7d3-b0b5587ad24d` | aynı | ✔ |

- Sonuçlar yayımlanmış kanıtla (12 → 69 → 64, maxScore 5,7293) birebir aynı.
- Alarm sayaçları değişmedi: `live` 0, `lab_live` 0, `offline_replay` 0.
- Tarayıcı konsolunda hata yok.

## 5. Kapanış

Yalnız bu görevde başlatılan süreçler, PID ve komut satırı yeniden kontrol edilerek durduruldu:

- web sunucusu `node server.js`
- `isolated_api.py`
- model işçisi
- bunların `timeout` sarmalayıcıları

Son durum:

| Kontrol | Sonuç |
|---|---|
| 47631/47632 dinleyicisi | 0 |
| `model_worker` / `isolated_api` | 0 |
| `dumpcap` / `tshark` | 0 |
| AFET360 Python süreçleri | 2, çalışmaya devam ediyor (dokunulmadı) |
| `rustc` / `cargo` | Bu arada kendiliğinden bitti (dokunulmadı) |

Silinenler:

- Geçici derleme klasörü `apps/web/.next-phase5c-c9e096d825b9` (uzun yol öneki `\\?\` ile)
- Geçici profil
- Test parolası

Önceki görevlere ait diğer `.next-phase5c-*` klasörlerine dokunulmadı.

## 6. Güvenli kaynak önerileri (yalnız öneri — hiçbiri uygulanmadı)

Asıl darboğaz anlık bir derlemeydi; kalıcı bir sızıntı yok. Tarayıcı replay'i ya da PortScan lab kabulü öncesinde:

1. **`C:\Proje\S` Rust/Tauri release derlemesinin bitmesini beklemek** en etkili ve en güvenli seçenek. Tek başına ~2,1 GiB tutuyordu; bitince kullanılabilir bellek 1,8 → 4,7 GiB'a çıktı. Derleme yarıda kesilmemeli.
2. **Opera GX'te kullanılmayan sekmeleri kapatmak** (~2 GiB, 17 süreç; en büyük sekme ~683 MiB). Veri kaybı riski düşük; kaydedilmemiş form ya da indirme olup olmadığına kullanıcı bakmalı.
3. **Antigravity'de kullanılmayan pencereleri kapatmak** (~1 GiB). Açık bir ajan işi ya da kaydedilmemiş dosya varsa önce tamamlanmalı.
4. **Görev Yöneticisi'ni kapatmak** (~194 MiB). Risksiz.
5. **`Documents\İz` vite preview sunucuları** (4173/4179) ve Antigravity'nin `verify-v102.mjs` doğrulama betiği (~100 MiB). Yalnız o projeyle işi bitmişse.
6. **Kapatılmaması önerilenler:**
   - AFET360 `wildfire_packages.py run-recovery` (uzun süren bir kurtarma işi).
   - Defender, svchost ve Windows kabuğu.
   - Tailscale (ağ erişimi).
   - Claude uygulaması (bu oturum).

**Pratik hedef:** Test başında kullanılabilir RAM ≥ **2,5–3 GiB**. Bu, 2.304 MiB işçi eşiğinin ve 2.144 MiB lab eşiğinin üzerinde, başka bir projenin dalgalanmasına da pay bırakır.

## 7. PortScan sanal laboratuvarı için RAM uygunluğu

| Gereksinim | Değer | Görev sonu durumu |
|---|---|---|
| Lab oturumu başlatma kapısı (`reserve(96)`) | ≥ 2.144 MiB kullanılabilir, ≥ 1.120 MiB boş commit | 4.690 / 4.318 MiB → **UYGUN** |
| Aynı oturumda Model Lab replay | ≥ 2.304 / 1.280 MiB | **UYGUN** |
| Önerilen güvenlik payı | ≥ 2,5–3 GiB kullanılabilir | **UYGUN** |
| İlk okuma (rustc derlerken) | 1.797 MiB | **UYGUN DEĞİL** (kapı reddederdi) |

**Sonuç:** RAM şu an PortScan lab kabulüne uygun. Ancak bellek başka projelerin işine göre birkaç dakika içinde 1,8 GiB ile 4,7 GiB arasında değişti. Bu yüzden lab oturumundan hemen önce `windows_budget.snapshot` ile yeniden ölçülmeli. Kapı zaten bu ölçümü otomatik yapıyor ve yetersizse oturumu başlatmıyor.

Gerçek lab kabulü için ayrıca açık yazılı izin gerekiyor. Kapsam ve sınırlar `AGNOBET_SAFE_CONTINUATION_ACCEPTANCE_TR.md` bölüm 7'de.

## 8. Test sonuçları

| Test | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`) | **159 passed** (önceki 158 + 1 yeni düşük bellek testi) |
| Vitest `replay-catalog.test.tsx` (bellek kapısı UI) | 4 passed |
| İnternetsiz Windows-live production build | başarılı |
| Tarayıcı uzun replay (izole profil) | PASS · 14/14 alan API ile eşleşti |
| `graphify update .` | güncellendi |

Değişen dosya: `deploy/professional-live/test_readiness_and_showcase.py` (+1 test). Ürün kodu ve eşikler değişmedi.

## 9. PASS / BLOCKED tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | RAM, commit ve süreç incelemesi (salt-okunur) | PASS |
| 2 | Süreç sınıflandırması | PASS |
| 3 | Kullanıcı süreçlerine dokunulmaması | PASS |
| 4 | RAM eşiğinin korunması | PASS (testle sabitlendi) |
| 5 | Bellek yetersizliğinin API ve arayüzde doğru bildirilmesi | PASS |
| 6 | Model Lab uzun replay'i tarayıcıdan, API ile karşılaştırmalı | **PASS** |
| 7 | Yalnız bu görevin süreçlerinin kapatılması | PASS |
| 8 | Yeni yakalama, tarama, flood, lab saldırısı, ZIP, commit/push | Yapılmadı |
