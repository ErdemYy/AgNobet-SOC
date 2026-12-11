# AğNöbet — Demo Studio ve USB Demo Kit Final Raporu

- **Durum:** READY FOR REVIEW
- **Başlangıç noktası:** `d042108` (checkpoint/final-completion-phase1)
- **Kayıt durumu:** Commit, push ve ZIP üretimi yapılmadı.

## 1. Özet

Demo Studio, bitirme sunumu için mevcut gerçek altyapının üzerine kurulmuş bir sunum katmanıdır. Bu altyapı şunlardan oluşur:

- Suricata 8.0.8 ve Zeek 9.0.2 çevrimdışı analiz hattı;
- SOC zinciri;
- 4C izinli izole lab API'leri.

Demo Studio'nun ayrı bir analiz motoru, sahte sayaçları veya dekoratif kartları yoktur. Her senaryo durumu çalışma anında iki kaynaktan türetilir:

- SOC'deki gerçek sinyaller;
- SHA-256 ile doğrulanmış kayıtlar.

Bu çalışma sırasında hiçbiri yapılmadı:

- gerçek yakalama başlatılmadı;
- PortScan veya başka saldırı trafiği üretilmedi;
- ham PCAP yazılmadı;
- Suricata, Zeek veya WSL başlatılmadı;
- BitLocker, Npcap, Docker ve WSL yapılandırmasına dokunulmadı;
- lab yayın anahtarları açılmadı;
- AFET360 ve S uygulamalarına dokunulmadı.

## 2. Tamamlanan özellikler

### 2.1 Arka uç: `deploy/professional-live/demo_studio.py`

**Uç noktalar:**

| Uç nokta | Yetki | Açıklama |
|---|---|---|
| `GET /demo/catalog` | analist, yönetici | Senaryolar ve kayıtlar; `internetRequired: false` |
| `GET /demo/health` | analist, yönetici | Motor, bellek, kayıt, kayıtlı sonuç, SOC ve internet durumu |
| `GET /demo/recorded` | analist, yönetici | Hash ile sabitlenmiş kayıtlı sonuçlar; pin uyuşmazsa 404 |
| `POST /demo/recordings/{id}/analyze` | yalnız yönetici | Kit kaydını gerçek motorlarla analiz eder |
| `POST /demo/pcap` | yalnız yönetici | PCAP/PCAPNG yükleme |

- **Senaryo durumu (Hazır / Kısıtlı / Engelli) kanıttan türetilir:**
  - Bir kural sinyali SOC'de yoksa senaryo Engelli olur.
  - Kayıt bu bilgisayarda yoksa veya hash'i uyuşmuyorsa Hazır, Kısıtlı'ya düşer.
  - Shadow Mode dedektörleri Kısıtlı gösterilir.
  - Canlı lab, tüm koşullar sağlanmadıkça Engelli kalır.
- **MITRE eşlemesi:** Yalnızca gerçek sinyallerin taşıdığı tekniklerden gelir.
- **PCAP güvenliği:**
  - En çok 64 MiB kabul edilir.
  - Klasik PCAP (mikro ve nano saniye, her iki bayt sırası) ve PCAPNG yapısı bellekte, kayıt kayıt doğrulanır.
  - Bağlantı türü izin listesinde olmalıdır. Kesik veya bozuk kayıtlar reddedilir.
  - Dosya adı katı bir desenle sınırlıdır; yol ayırıcı ve `..` kabul edilmez. Ad yalnızca görüntüleme içindir.
  - Geçici kopya sabit adla (`upload.pcap`) ve geçici bir dizinde tutulur, iş bitince silinir.
  - Motor kilidi meşgulse 409 döner. Bellek rezervi yetersizse 503 döner.
  - Hatalar güvenli kodlarla döner; yerel yol veya istisna metni sızmaz.
- **Disk şifrelemesi:**
  - Kataloğu bilinmeyen bir PCAP, ancak disk şifrelemesi doğrulandıysa diske yazılır.
  - Doğrulanmadıysa 409 `disk_encryption_not_verified` döner ve **hiçbir bayt yazılmaz**.
  - Kataloglu ve hash ile sabitlenmiş kit kayıtları bu kuraldan muaftır. Bunlar sentetik veya kamu veri setidir.
- **Köken:** Çevrimdışı analiz hiçbir zaman "canlı" sayılmaz.
  - Sentetik kayıtlar `lab_simulation`, yüklemeler `pcap_replay` / `user_pcap` olarak etiketlenir.
  - Yanıtta `liveCounted: false` ve etiket olarak `analysed_now` bulunur.
- **Yinelenen kayıt:** SOC'de zaten bulunan baytlar yeniden analiz edilirse sonuç ayrı bir profil klasörüne yazılır. SOC'de yinelenen kayıt oluşmaz (`bytes_already_in_soc`).
- **Erişim ve denetim:**
  - CSRF, Origin ve oturum denetimleri uygulanır.
  - Yönetici olmayan kullanıcıya 403 döner ve audit'e "denied" yazılır.
  - Her analiz audit'e yazılır (success, failure, denied); kayıtta sha, köken ve SOC'ye yayın bilgisi bulunur.

### 2.2 Ön yüz: `/demo`

- **Sayfa:** `NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1` olmadan sayfa bulunmaz. Mevcut tasarım dili ve kabuk kullanılır; ayrı bir demo uygulaması yoktur. Arayüz TR/EN'dir.
- **Bölümler:**
  - A Senaryo Kütüphanesi
  - B PCAP Analiz Merkezi
  - C Normal Trafik Karşılaştırması
  - D İzole Canlı Laboratuvar
  - E SOC Olay İncelemesi
  - F Sunum Akışı
  - G Demo Sağlık Kontrolü
- **Klavye:** Sekme listesinde ok tuşları, Home ve End çalışır.
- **İzole Canlı Laboratuvar:**
  - 9 koşul gösterilir.
  - Başlatma düğmesi `startEnabled` ve yönetici yetkisi olmadan devre dışıdır.
  - Açık onay kutusu işaretlenmeden diyalog ilerlemez.
  - Başlatma mevcut 4C izin ve spool API'leri üzerinden yapılır; yeni bir yetki yolu açılmadı.
- **Sunum modu:**
  - 9 adım; önceki/sonraki, Esc ve tam ekran desteklenir.
  - Her adım gerçek bir bölüm, senaryo veya kanıt sayfası açar.
  - Canlı lab kabul edilmediyse 8. adım "atlandı" notuyla geçilir.
  - Animasyonlar `motion-safe` ile sınırlıdır.
- **Kayıtlı sonuç yedeği:** Analiz yapılamazsa "Önceden kaydedilmiş analiz" etiketiyle gösterilir. Yeni analiz gibi sunulmaz.

### 2.3 USB Demo Kit

- **Kaynaklar:** `deploy/demo-kit/`. Çıktı: `dist/AGNOBET-DEMO-KIT/` (git tarafından yok sayılır).
- **İçerik:**
  - README-TR ve README-EN;
  - `MANIFEST-SHA256.txt`;
  - `scenarios/`, `pcap/` (`RECORDINGS.json` ve CIC-IDS2017 atıf dosyası), `reports/`, `presentation/` (rehber MD, HTML ve PDF), `fallback/` (kayıtlı sonuç ve pin), `scripts/`.
- **Kayıt meta verisi:** `RECORDINGS.json` her kayıt için şunları belgeler:
  - kaynak ve izin/lisans;
  - SHA-256, boyut, paket sayısı;
  - motor ve beklenen sinyal;
  - gerçek doğrulama sonucu (motor sürümleri, olay ve sinyaller);
  - yanlış pozitif durumu.
- **Betikler:** İkisi de salt okunurdur.
  - `verify-kit.ps1` manifest hash'lerini doğrular.
  - `check-readiness.ps1` sunum bilgisayarını denetler ve hiçbir şey başlatmaz.
- **PCAP baytları varsayılan olarak kopyalanmaz.** `--include-pcap` seçeneği yalnız hash'i doğrulanan kayıtları kopyalar ve kullanıcı izni gerektirir.

### 2.4 Sunum rehberi

`docs/guides/AGNOBET_DEMO_REHBERI_TR.md` ve PDF sürümü (8 sayfa, Segoe UI gömülü, yerel Edge ile üretildi). Rehber şu konuları kapsar:

- amaç, mimari ve teknolojiler;
- Suricata ve Zeek farkı;
- PortScan eşikleri (dikey ≥15 port; yatay 300 sn içinde ≥20 hedef);
- yanlış pozitif;
- SOC süreci;
- kanıt bütünlüğü;
- Shadow Mode;
- demo adımları ve beklenen ekranlar;
- hata durumları;
- 10 olası soru ve kanıtlanabilir cevapları;
- sınırlamalar.

## 3. Kullanılan gerçek veri kaynakları

| Kayıt | Tür | SHA-256 | Boyut | Doğrulama |
|---|---|---|---|---|
| agnobet-lab-fixture.pcap | Sentetik (proje üreteci) | `4ee8eb…f88c` | 3,1 KiB / 36 paket | Suricata 8.0.8 + Zeek 9.0.1: 24 olay, 0 davranış sinyali, 1 kanarya imzası (sid 9000001) |
| detection-scenarios.pcap | Sentetik (proje üreteci) | `30fd99cb…9ed5` | 26,4 MiB / 35.551 paket | Suricata 8.0.8 + Zeek 9.0.1: 837 olay, 7 davranış sinyali |
| CIC-IDS2017 portscan / dos / ddos | Kamu veri seti kesiti (atıflı yeniden dağıtım) | manifestte | 146 KB / 27 KB / 1,2 MB | Yalnız canlı IDS replay kanıtı; Suricata/Zeek çevrimdışı senaryosu olarak sunulmaz |
| UDP/ICMP Shadow değerlendirmesi | Pencere kanıtı (PCAP yok) | `udp-icmp-shadow-eval.json` | — | TP 409, FP 0, TN 7036, FN 0 |

Kayıtlı sonuç dosyası `deploy/professional-live/demo/recorded-results.json` bu iki gerçek motor koşusundan üretildi. SHA-256 değeri `a3b03083…76727` olarak kodda sabitlenmiştir. Dosya, olay kayıtlarının SOC başlıklarını ve dedektörlerini de içerir.

## 4. Senaryo durumları

Durumlar yerel geliştirme sunucusunun API'sinden canlı olarak okundu.

| # | Senaryo | Durum | Gerekçe |
|---|---|---|---|
| 01 | PortScan (dikey) | Hazır | `port_scan.vertical_port_scan` sinyali, T1046 |
| 02 | Yatay PortScan | Hazır | `port_scan.horizontal_port_scan` sinyali, T1046 |
| 03 | DNS anomalileri | Hazır | dns_tunneling ve dga sinyalleri |
| 04 | SSH bağlantı davranışı | Hazır | ssh_connection_burst sinyali; MITRE yok (kanıt yok) |
| 05 | Suricata imza eşleşmesi | Hazır | sid 9000001 lab kanaryası |
| 06 | HTTP Beaconing | Kısıtlı | Çevrimdışı sinyal var; canlı dedektör yalnız Shadow Mode |
| 07 | UDP/ICMP Flood | Kısıtlı | Shadow Mode; kitte PCAP yok |
| 08 | Normal ağ trafiği | Hazır | 24 olay, 0 davranış sinyali |
| 09 | SOC olay yönetimi | Hazır | 7 olay kaydı |
| 10 | İzole gerçek zamanlı PortScan | Engelli | Canlı lab koşulları sağlanmadı (bkz. §8) |

Kit kaydı başka bir bilgisayarda yoksa veya hash'i uyuşmuyorsa 01–05 ve 08 otomatik olarak Kısıtlı'ya düşer. Bu davranış testle doğrulanmıştır.

## 5. Eksik PCAP senaryoları

- **07 UDP/ICMP Flood:** Projede etiketli bir PCAP yok; yalnız pencere değerlendirme kanıtı var.
- **10 İzole canlı PortScan:** Kabul edilmiş bir canlı lab oturumu gerekiyor; henüz yakalama yapılmadı.
- **CIC-IDS2017 kesitleri:** Suricata/Zeek çevrimdışı analiziyle doğrulanmadı; yalnız canlı IDS replay için kullanılıyor.
- **Zeek sürümü:** Paketlenmiş iki koşu Zeek 9.0.1 ile üretildi, güncel pin 9.0.2'dir. Kayıtlı sonuçlar değiştirilmeden gösterilir.

## 6. Testler

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` tam pytest | **441 geçti, 13 atlandı.** Atlananlar gerçek motor ve yakalama testleridir. Demo Studio için 31 yeni test, kit için 4 yeni test eklendi. |
| Vitest (tüm web) | **654/654** (43 dosya). Demo Studio için 15 yeni test eklendi. |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `src` | 0 hata, 0 uyarı |
| `verify-kit.ps1` | 19/19 dosya doğrulandı |

Testlerin kapsadığı alanlar:

- senaryo manifestleri ve durum türetme;
- PCAP/PCAPNG doğrulaması ve ad güvenliği;
- hash ve tamper tespiti;
- çevrimdışı içe aktarma ve köken sınıflandırması;
- şifreleme kapısı ve RAM kapısı;
- engine_busy davranışı;
- kayıtlı sonuç pini;
- canlı lab başlatma kapıları;
- gerçek bir LabServer üzerinde RBAC, CSRF, Origin ve yükleme sözleşmesi;
- audit;
- arayüz gezintisi, TR/EN, onay diyaloğu ve yedek gösterim;
- kit yapısı ve PCAP'in yalnız istekle kopyalanması.

Kök `conftest` gerçek WSL, Docker, Suricata, dumpcap ve manage-bde çalıştırmayı engellemeye devam ediyor.

## 7. Görsel doğrulama ve performans

- **Görsel kontrol:** Arayüz yerel geliştirme sunucusu ve tek kullanımlık bir test profiliyle tarayıcıda incelendi. Adaptör keşfi, yakalama ve motor başlatma yapılmadı. Bulunan üç kusur düzeltildi:
  1. Sunum katmanı yan menü ve başlığın altında kalıyordu. Katman `document.body`'ye taşındı (portal).
  2. 1024 piksel genişlikte senaryo listesi ayrıntı paneliyle çakışıyordu. Liste sütunu daralabilir hale getirildi.
  3. SOC bağlantıları ham yol (`/detections`) gösteriyordu. Artık sayfa adları gösteriliyor.
- **Performans:**
  - Katalog, sağlık ve kayıtlı sonuç tek bir paralel istekte yüklenir.
  - PCAP doğrulaması akışlı değil, bellekte yapılır; 64 MiB sınırı bunu sınırlar.
  - Analiz süresi motorlara bağlıdır. Bu fazda motor başlatılmadığı için yeniden ölçülmedi.
  - Kit oluşturma PDF dahil birkaç saniye sürer.
- **Üretim derlemesi:** BitLocker şifrelemesi sürdüğü için Next.js üretim derlemesi ve Windows ZIP üretilmedi.

## 8. Canlı lab hazırlık durumu

`check-readiness.ps1` ve preflight raporuna göre:

| Koşul | Durum |
|---|---|
| BitLocker Protection On | **Sağlanmadı** (şifreleme sürüyor) |
| Disk şifreleme kabulü | Sağlanmadı |
| İzolasyon attestasyonu | Sağlanmadı |
| Kaynak ayrımı attestasyonu | Sağlanmadı |
| RAM | Sağlandı (ölçüm anında 6020 MiB boş) |
| Npcap ve lab arayüzü | Npcap çalışıyor; lab arayüzü uygulama açılışında keşfedilir. AdminOnly=0 uyarısı preflight raporunda. |
| Motor yayın anahtarı / SOC lab_live anahtarı | Kapalı (bilinçli olarak) |
| Suricata ve Zeek | Hazır (Suricata ikili hash'i eşleşiyor, Zeek dağıtımı kayıtlı) |

Sonuç: Canlı lab **başlatılamaz**. Senaryo 10 Engelli görünür ve sunumda atlanır.

## 9. Çalıştırma ve USB adımları

1. Kiti oluşturun. PCAP baytları dahil edilmez:
   ```powershell
   .venv\Scripts\python.exe deploy\demo-kit\build_demo_kit.py --pdf --force
   ```
2. Yalnız izin verilirse kayıtları dahil edin:
   ```powershell
   .venv\Scripts\python.exe deploy\demo-kit\build_demo_kit.py --pdf --force --include-pcap
   ```
3. `dist\AGNOBET-DEMO-KIT` klasörünü USB'ye kopyalayın.
4. Sunum bilgisayarında `scripts\verify-kit.ps1` ve `scripts\check-readiness.ps1` betiklerini çalıştırın.
5. AğNöbet'i ayrı bir sunum profiliyle başlatın:
   ```powershell
   python launch.py --profile "$env:LOCALAPPDATA\AgNobet\DemoStudio"
   ```
6. Demo Studio → Sunum Akışı → Sunumu başlat.

## 10. Kullanıcı kabul listesi

- [ ] Demo Studio'yu yönetici olarak açın; 10 senaryonun durumunu ve gerekçesini kontrol edin.
- [ ] Senaryo 01 için "Gerçek analiz çalıştır" düğmesine basın. Motorları gerçekten başlatır; RAM uygunsa çalışır.
- [ ] Analist hesabıyla analiz düğmesinin görünmediğini ve API'nin 403 döndüğünü doğrulayın.
- [ ] Bilinmeyen bir PCAP yükleyin. BitLocker doğrulanmadığı sürece "disk şifrelemesi doğrulanmadı" mesajı görünmeli ve dosya yazılmamalıdır.
- [ ] Sunum modunda 9 adımı ve tam ekranı deneyin.
- [ ] Kayıtlı sonuç bölümünün "Önceden kaydedilmiş analiz" etiketini gösterdiğini doğrulayın.
- [ ] USB kitine PCAP kopyalanıp kopyalanmayacağına karar verin (`--include-pcap`).
- [ ] Sunum öncesinde `verify-kit.ps1` ve `check-readiness.ps1` betiklerini çalıştırın.
- [ ] Değişiklikleri inceleyip commit kararını verin.

## 11. Değiştirilen ve eklenen dosyalar

- **Yeni:**
  - `deploy/professional-live/demo_studio.py`, `demo/recorded-results.json`, `test_demo_studio.py`, `test_demo_kit.py`
  - `deploy/demo-kit/` (oluşturucu, README'ler, betikler)
  - `apps/web/src/app/demo/page.tsx`, `components/demo/{demo-studio,presentation,demo-studio.test}.tsx`, `i18n/demo-studio.ts`, `lib/demo-studio.ts`
  - `docs/guides/AGNOBET_DEMO_REHBERI_TR.{md,pdf}`
  - bu rapor
- **Değişen:**
  - `deploy/professional-live/server.py` (demo uçları), `build.py` (paketleme)
  - `apps/web/src/lib/api.ts`, `components/auth/session-provider.tsx` (Blob yükleme, zaman aşımı)
  - `components/shell/site-header.tsx`, `app-navigation.tsx`, `lib/safe-redirect.ts` (`/demo` gezintisi)
- **Yerel geliştirme yapılandırması:** `.claude/launch.json`. Takip edilmeyen bir dosyadır; commit edilmesi gerekmez.

**READY FOR REVIEW**
