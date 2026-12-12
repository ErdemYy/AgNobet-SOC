# AğNöbet — Faz 4J-R: Lisans Uyumlu Sürüm ve Demo Kit Kapanışı

## Künye

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Taban:** `58dd7d48`
- **Kapsam:** Faz 4J değişiklikleri ve bu fazın değişiklikleri tek checkpoint commit'inde. Commit hash'i §8'de.
- **Üretilmeyenler:** Yeni Windows ZIP/EXE veya APK üretilmedi. Paket yalnız stage klasörüne hazırlandı.
- **Push:** Yapılmadı.
- **Kanıt klasörü:** `docs/evidence/phase4jr-license-release/`. Faz 4J kanıtları (`phase4j-final-polish/`) değiştirilmedi.
- **Maskeleme:** Ev dizini her yerde `<home>` olarak yazıldı.

## Kararlar

Kullanıcı kararları:

1. CIC-IDS2017 için **seçenek (b)**: Üç CIC PCAP'i yeni Windows paketine ve USB Demo Kit'e **dahil edilmez**.
2. Kaynak sürüm **1.3.0-rc.3** olarak kalır.
3. Zeek sürüm metni düzeltilir:
   - güncel doğrulanmış motor **9.0.2**;
   - tarihsel kayıtlı analizler **9.0.1**.

## Özet

| Konu | Sonuç |
|---|---|
| CIC PCAP'leri pakette | **Yok.** Allowlist'ten çıkarıldı. Stage'de yalnız 2 proje PCAP'i var. |
| Pakete girerse | İki bağımsız kontrol paketlemeyi durduruyor: politika taraması ve arşiv öncesi hash kontrolü. CIC dosyaları herhangi bir ad, yol veya uzantıyla tanınıyor. |
| Demo Studio kataloğu | 5 kayıt korunuyor; 3 CIC kaydı "Dağıtıma dahil değil" etiketiyle yalnız metadata olarak gösteriliyor. |
| Replay düğmeleri | CIC replay'leri pasif, TR/EN açıklama gösteriliyor. API 409 `replay_not_distributed` döndürüyor. |
| Demo Studio sağlığı | Zorunlu 2 proje kaydı ile isteğe bağlı harici kayıtlar ayrı değerlendiriliyor; yanıltıcı FAIL yok. |
| Sürüm | 1.3.0-rc.3 tek kaynaktan okunuyor: Hakkında, altbilgi, health ve `RELEASE.json`. |
| Zeek | Ana sayfa "Zeek 9.0.2" diyor. 9.0.1 yalnız kayıtlı analizlerin motoru olarak geçiyor. |
| USB Kit | Yeniden oluşturuldu: 40 dosya, yalnız 2 proje PCAP'i. `verify-kit` 0 sorun, gizlilik taraması 0 bulgu. |
| Testler | Backend 642 PASS / 17 SKIP (yönetici) ve 640 PASS / 19 SKIP (normal token). Vitest 685 PASS. tsc ve ESLint 0. |
| Kabul koşusu | Salt okunur stage kurulumu **23/23 PASS**. |

---

## 1. Lisans kararı

- **Yayıncının durumu:** Yayıncının sayfası (UNB CIC, 2026-12-12'de okundu) atıf istiyor. Yeniden dağıtım, yeniden yayımlama veya yansılama hakkında hiçbir şart belirtmiyor.
- **Karar:** Kullanıcı seçenek (b)'yi seçti. CIC-IDS2017 PCAP baytları, üreticiden izin alınmadıkça hiçbir AğNöbet dağıtımına girmez.
- **Kapsam:** Yeni Windows paketi ve USB Demo Kit.
- **Önceki paketler:**
  - rc1 ve rc2 paketleri talimat gereği **değiştirilmedi**.
  - Hash'leri doğrulandı: rc1 `554f9212…a44f2`, rc2 `6ab14b30…5bae7`.
  - İkisi de bu üç kesiti içeriyor. **Bu paketler yeniden dağıtılmamalıdır.**
- **Korunan bilgiler:**
  - Katalog kayıtları: kimlik, SHA-256, boyut, paket sayısı ve kaynak.
  - Atıf metni.
  - CIC'den türetilmiş geçmiş araştırma sonuçları: PortScan araştırma modeli ve değerlendirmesi, `cicids2017-evaluation.json`, DDoS genişletilmiş pencere istatistikleri (`ddos_friday_extended.json`).
  - Bunlar silinmedi. Gerçek motor çıktısı veya canlı tespit olarak da sunulmuyor.

## 2. Çıkarılan dosyalar ve paket kapıları

| Dosya | SHA-256 | Bayt | Yeni pakette | USB Kit'te |
|---|---|---:|---|---|
| `app/showcase/portscan.pcap` (cicids2017-portscan) | `6c529ee4…3e84` | 146.412 | **Yok** | Yok (metadata) |
| `app/showcase/dos.pcap` (cicids2017-dos) | `8fa08805…f4` | 27.574 | **Yok** | Yok (metadata) |
| `app/showcase/ddos.pcap` (cicids2017-ddos) | `c9890ffa…d974` | 1.224.534 | **Yok** | Yok (metadata) |

### Kod değişiklikleri

- **`package_policy.py`:**
  - Üç CIC girdisi `ALLOWED_PCAPS`'tan çıkarıldı; allowlist'te yalnız iki proje kaydı kaldı.
  - Yeni `WITHHELD_PCAPS` tablosu CIC dosyalarını tam boyut ve SHA-256 ile tanır. Yol, ad veya uzantı ne olursa olsun `pcap_redistribution_withheld` hatası verir ve paketleme durur.
- **`build.py`:**
  - `--showcase` artık yalnız şunları kopyalar: katalog (`index.json`), PortScan araştırma modeli ve raporu, türetilmiş DDoS pencere JSON'u.
  - PCAP kopyalanmaz. Showcase klasöründe herhangi bir `*.pcap*` dosyası varsa paketleme durur.
  - `archive()` ZIP dosyası oluşturulmadan önce manifest hash'lerini CIC pinleriyle karşılaştırır. Bu, politika taramasından bağımsız ikinci kontroldür.
- **Demo kit:** Kitin yeniden dağıtım kararı uygulamanın kataloğuna bağlandı. İkisi ayrışırsa kit oluşturma durur.

### Gerçek stage üzerinde doğrulama (ZIP yok)
- **Stage sonucu:**
  - Politika PASS; 3.448 dosya (rc3 4J stage'inden 3 eksik).
  - PCAP'ler yalnız `app/fixtures/agnobet-lab-fixture.pcap` ve `app/fixtures/agnobet-detection-scenarios.pcap`.
  - `app/showcase/` içeriği: `index.json`, `portscan.json`, `portscan.txt`, `ddos_friday_extended.json`.
- **Negatif test:** Gerçek CIC baytları stage'e geçici olarak üç farklı yola kondu: `app/showcase/portscan.pcap`, `app/web/public/dos-renamed.bin`, `app/docs/ddos.txt`.
  - **Politika taraması:** 3 × `pcap_redistribution_withheld`.
  - **Arşiv kontrolü (tarama devre dışı bırakılsa bile):** `Withheld CIC-IDS2017 excerpt in package: [...]`.
  - ZIP oluşmadı.
  - Dosyalar silindi; temizlik sonrası tarama yeniden PASS verdi.
  - Kanıt: `negative-cic.json`.

## 3. Demo Studio ve replay davranışı

### Katalog
- Her kayıtta `distribution` (`packaged` / `not_distributed`) ve `required` alanları var.
- **CIC kayıtları:** hash, kaynak ve atıf korunuyor.
  - TR: "Dağıtıma dahil değil" etiketi ve açıklaması.
  - EN: "Not distributed" etiketi ve açıklaması.
  - Analiz düğmesi yok; zaten Suricata/Zeek kaydı değiller.
- **Lisans metni:** "Atıf zorunlu; yayıncı yeniden dağıtım şartı belirtmiyor."

### Sağlık
- **"Proje kayıtları (zorunlu)":** Yalnız iki proje kaydına bakar. Biri eksikse FAIL verir.
- **"Harici kayıtlar (isteğe bağlı)":** Ayrı bir satır.
  - Her zaman *İsteğe bağlı* olarak işaretli; sağlık sonucunu bozmaz.
  - "3 CIC-IDS2017 kaydı dağıtıma dahil değil; bu beklenen durumdur" notu gösterir.

### Replay
- **Canlı Ağ İzleme → Offline replay (yönetici):**
  - PORTSCAN/DOS/DDOS düğmeleri pasif ve TR/EN not gösteriliyor.
  - `GET /windows/ids` yanıtında `replayAvailable` alanı var.
  - `POST /windows/ids/replay` → **409 `replay_not_distributed`**.
- **Yapay Zekâ Laboratuvarı → Offline replay:**
  - Katalog ve geçmiş değerlendirme görünüyor. Üç CIC vakası pasif; dosyası olan "DDoS genişletilmiş pencere" vakası etkin.
  - `POST /windows/replay` → **409**.
- **Readiness:** `offline_replay_excerpts_not_distributed` bir kısıt olarak raporlanıyor; uyarı değil.
- **Kullanıcının kendi dosyası:**
  - Mevcut güvenli PCAP yükleme yolu değişmedi: boyut, ad ve magic kontrolleri, disk şifreleme kapısı, RBAC ve CSRF.
  - Kaynak checkout'ta kullanıcı kendi izinli kopyasını `stage_showcase.py` ile yerel olarak ekleyebilir. Bu durumda kayıt "mevcut" görünür ama yine "dağıtıma dahil değil" etiketini taşır.

### Sunum akışı
- **Değişiklik:** PortScan adımı artık CIC replay'ine dayanmıyor.
- **Yeni adım:** Demo Studio → A, senaryo 01–02 (dikey/yatay port taraması) ve **Tespitler**.
- **Kaynak:** Projenin kendi sentetik kaydının (`agnobet-detection-scenarios.pcap`) kayıtlı analizi. Paket bu analizi SOC'ye yüklüyor.
- **Etiketler:** `lab_simulation` ve "kayıtlı analiz". Gerçek saldırı veya canlı tespit olarak sunulmuyor.

## 4. Sürüm ve Zeek metinleri

- **Sürüm:** 1.3.0-rc.3 olarak kaldı. Tek kaynak `apps/web/package.json`. Kabul koşusunda okunan değerler:

  | Yer | Değer |
  |---|---|
  | `RELEASE.json` | `1.3.0-rc.3` |
  | health `version` | `1.3.0-rc.3` |
  | Hakkında satırı (TR/EN) | `ui = api = 1.3.0-rc.3` |
  | Altbilgi TR | "Sürüm 1.3.0-rc.3" |
  | Altbilgi EN | "Build 1.3.0-rc.3" |

- **Zeek, ana sayfa:**
  - "MOTORLAR / ENGINES" artık "Suricata 8.0.8 · Zeek 9.0.2".
  - SSS metni 9.0.2'yi güncel doğrulanmış motor olarak anlatıyor. 9.0.1'in yalnız arşivdeki kayıtlı analizlerin motoru olduğunu ayrıca belirtiyor (TR/EN).
- **Zeek, diğer yerler:** Demo Studio ve Sensörler zaten 9.0.2 pinini, kayıtlı koşular ise 9.0.1'i gösteriyordu; değişmedi.
- **Zeek testi:** `landing-engines.test.ts` iki dilde de 9.0.2'yi arar. 9.0.1 geçen her cümlede "kayıtlı/recorded" ifadesini zorunlu tutar.

## 5. Testler

| Test | Sonuç |
|---|---|
| Backend pytest — yönetici (Git Bash) | **642 PASS, 17 SKIP** |
| Backend pytest — normal token (`runas /trustlevel:0x20000`) | **640 PASS, 19 SKIP** |
| Vitest | **685 PASS** (46 dosya) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `--max-warnings=0` | 0 uyarı |
| Paket politikası testleri | 56 → **64 PASS** (8 yeni test) |
| Demo Studio, readiness/showcase, live IDS | PASS |
| Faz 4I negatifleri N1–N5 (yeni stage) | 5/5 PASS |
| CIC stage negatif testi | PASS (2 kapı da durdu, ZIP yok) |
| Stage sır taraması | 1 bulgu: `password_assignment`. Bu, i18n çevirisindeki `password:"Password"` etiketi; rc2 ve 4J'deki bilinen yanlış pozitif. |
| **Faz 4J-R kabul koşusu (salt okunur kurulum)** | **23/23 PASS** |

### Yeni testler
- **CIC baytları reddediliyor:** 5 farklı yol veya uzantıda.
- **Gerçek CIC dosyalarıyla negatif test:** Yerel kopya varsa çalışıyor.
- **Allowlist girdileri kaldırıldı:** Eski showcase yolları allowlist'te yok.
- **Arşiv kontrolü bağımsız:** Politika taraması atlansa bile arşiv aşamasında duruyor.
- **Katalog ve paket uyumu:** Uygulama kataloğu ile paket politikası arasındaki tutarlılık sınanıyor.
- **Demo Studio sağlığı:**
  - zorunlu ve isteğe bağlı kayıtlar ayrı değerlendiriliyor;
  - zorunlu kayıt eksikse FAIL;
  - kullanıcının kendi CIC kopyası Suricata/Zeek'e gönderilmiyor.
- **Showcase ve replay:**
  - katalog dosyası olmayan vakaları koruyor;
  - replay 409 döndürüyor;
  - readiness kısıtı raporlanıyor.
- **Arayüz (TR/EN):**
  - kayıt notu;
  - isteğe bağlı sağlık satırı;
  - iki replay panelindeki pasif düğmeler ve not;
  - eski API uyumluluğu;
  - bozuk `replayAvailable` alanının reddi.

### Kabul koşusu
- **Hazırlık:** Yeni Next derlemesi, stage, salt okunur kopya ve yeni test profili. Süreç izleyici `Win32_ProcessStartTrace` modunda çalıştı. Mevcut profillere dokunulmadı.
- **Yeni kontroller:**
  - `LICENSE-two-packaged-three-not-distributed`: kurulumda CIC baytı 0; PCAP'ler yalnız 2 proje dosyası.
  - `DEMO-health-required-ok-optional-separate`
  - `LICENSE-cic-replays-refused-not-live`: 4 × 409; canlı ve replay alarm sayısı 0.
  - `UI-cic-not-distributed-notes-and-disabled-replays-tr-en`
  - `ZEEK-landing-9.0.2-current-9.0.1-recorded-only-tr-en`
- **Korunan 4J kontrolleri:**
  - sürüm;
  - salt okunur kurulumda kurulum klasörü değişikliği `[]`;
  - başlangıçta keşif yok;
  - açık Yenile'de `tshark` 1 kez;
  - temiz kapanış, çıkış kodu 0;
  - Suricata/Zeek/WSL/Docker süreci yok.
- **Ölçümler:** Başlangıç 11,4 sn; boşta yaklaşık 159 MiB; 56 ekran.
- **Gözlemler:**
  - Tek konsol hatası, kapanış sonrası yoklamadan gelen `ERR_CONNECTION_REFUSED`; önceki koşularla aynı.
  - Yenile sırasında izleyici 1 tshark, onun dumpcap alt süreci ve 1 `dumpcap -L` gördü (4J'de 2 `dumpcap -L`). Çok kısa süren süreçler WMI olayından kaçabilir; değişmeyen sonuç tek `tshark -D`.
  - Ana sayfadaki SSS bölümü kapalı olduğu için 9.0.1 cümlesi ekranda okunmadı. Metnin doğruluğunu birim testi kapsıyor.

### Açıkça atlananlar
- **17 SKIP:** `real_engines_not_requested`. Gerçek Suricata/Zeek/WSL başlatmak yasaktı.
- **Normal token'da +2 SKIP:**
  - sembolik bağlantı için Geliştirici Modu gerekiyor;
  - SeRestorePrivilege token'da yok.
- **Kabulde çalıştırılmayanlar:**
  - `DEMO-analyze-recording`: gerçek motorları başlatır;
  - `DEMO-pcap-upload`: yeni PCAP girdisi gerektirir.
- **Bu fazda yalnız yönetici (Git Bash) ve normal token koşuldu.** Faz 4J'de PowerShell yönetici bağlamı da koşulmuştu.

## 6. USB Kit doğrulaması

- **Yeni kit:** `<home>\AgNobet-Phase4JR-20261212\AGNOBET-DEMO-KIT\`.
- **Eski kit:** Faz 4J kiti yerinde korundu ve yeniden doğrulandı: 40/40, 0 sorun.
- **İçerik:**
  - 40 dosya; yalnız `agnobet-lab-fixture.pcap` ve `agnobet-detection-scenarios.pcap`.
  - `RECORDINGS.json` 5 kaydı içeriyor; 3 CIC kaydı metadata olarak (`includedInKit: false`, `redistribution: not_verified`).
  - Kitte "yeniden dağıtım serbest" iddiası yok.
- **Kontroller:**
  - Kit taraması: 42 dosya, 0 bulgu.
  - `verify-kit.ps1`: 40 doğrulandı, 0 sorun, iki PCAP pini OK.
  - Faz 4I sır ve kişisel veri tarayıcısı: 0 bulgu.
  - PDF'ler (sunum rehberi ve ayrıntılı rehber) yazıldı.
- **Bozulmuş kopya testi:**
  - Değişiklikler: bir belge değiştirildi; `pcap/` klasörüne gerçek bir CIC kesiti eklendi.
  - Sonuç: `DEGISTI`, `LISTEDE YOK` ve `IZINSIZ PCAP`; 3 sorun; çıkış kodu 1.
- **Güncellenen belgeler:**
  - Sunum rehberi: PortScan adımı sentetik kayda taşındı; ön kontrol ve sorun giderme güncellendi.
  - Demo Studio kullanımı.
  - Gerçek ve kayıtlı analiz farkı.
  - Lisans ve veri kaynakları.
  - README TR/EN.
  - Ayrıntılı rehber.
- **Kitteki eski kanıtlar:** `evidence/` klasörü rc2 kabulünün kanıtlarını taşır. rc2 paketi CIC içerir; kit bu paketi dağıtmaz, yalnız hash'ini ve kabul kanıtını taşır. Nihai pakette bu klasör yeni paketin kanıtlarına çevrilmeli (§9).

## 7. Güvenlik sınırları

| Sınır | Durum |
|---|---|
| Suricata, Zeek, WSL ve Docker | Hiçbiri çalıştırılmadı. Süreç izleyici de tüm koşu boyunca görmedi. |
| Ağ yakalama ve PortScan | Yapılmadı. Yalnız açık Yenile'de adaptör listelendi. |
| BitLocker, Npcap ve sistem ACL'leri | Değiştirilmedi. Yazma yasağı yalnız test kopyasına kondu ve test sonrası kaldırıldı. |
| Mevcut AğNöbet profilleri ve Faz 4C profili | Dokunulmadı. Kabul koşusu yeni bir test profili kullandı. |
| AFET360 ve S projeleri | Dokunulmadı. |
| rc1 ve rc2 arşivleri | Değişmedi (hash'ler doğrulandı). |
| Yeni ZIP/EXE/APK | Üretilmedi. |
| Commit'e girmeyenler | PCAP, ZIP, token, gerçek profil ve `.claude/launch.json`. |

## 8. Checkpoint

- **Commit:** `fix(release): enforce CIC licensing and close phase 4J`
- **İçerik:** Faz 4J ve 4J-R kod, test, belge, rapor ve maskelenmiş kanıtları.
- **Commit hash'i:** Bu rapor commit'in içinde yer aldığı için kendi hash'ini içeremez. Hash, `git log -1 --format=%H` ile alınabilir ve kullanıcıya ayrıca bildirildi.

## 9. Kalan engeller ve nihai paket için adımlar

1. **rc1 ve rc2 CIC kesitlerini içeriyor.** Talimat gereği değiştirilmediler; paylaşılmamalı veya yeniden dağıtılmamalılar. Nihai sürüm yeni pakettir.
2. **Türetilmiş CIC çıktıları pakette kalıyor.** PortScan araştırma modeli, değerlendirme JSON'ları ve DDoS pencere istatistikleri ham paket içermiyor, ama CIC'den türetildi. Kullanıcı kararı bunların korunmasıydı. Yayıncıdan yazılı izin alınırsa bu konu tamamen kapanır.
3. **Kitteki `evidence/` klasörü** rc2 kabul kanıtlarını gösteriyor. Nihai paket üretilince `build_demo_kit.py` içindeki `EVIDENCE` listesi yeni kanıt klasörüne çevrilmeli ve kit yeniden oluşturulmalı.
4. **Normal token sınırı:** Bütünlük etiketi Yüksek kaldı. Gerçek bir standart kullanıcı hesabında doğrulama önerilir.
5. **Ana sayfada eski mimari ifadeleri:** "Konteyner yalıtımı" ve "canlı yakalama henüz yok" gibi ifadeler bu fazın kapsamı (Zeek sürümü) dışında kaldı. Nihai sürümden önce gözden geçirilmeli.

### Nihai Windows sürümü için önerilen adımlar
1. Temiz bir ortamda Next derlemesi, ardından `build.py --archive-name Agnobet-SOC-Delivery-v1.3.0-rc3-Windows.zip` (veya nihai etiket). Politika ve arşiv kontrolleri CIC dosyalarını kendiliğinden durdurur.
2. `phase4jr_acceptance.cjs` betiğini çıkarılmış paket üzerinde salt okunur kurulumda çalıştırın. Ardından Faz 4I negatif testleri, temiz kurulum doğrulaması ve sır taraması.
3. Demo kiti yeni paketin kanıtlarıyla yeniden oluşturun, `verify-kit.ps1` çalıştırın ve kiti USB'ye kopyalayın.
4. `SUNUM-REHBERI-TR` akışını internet bağlantısı olmadan bir kez prova edin.
