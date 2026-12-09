# AĞNÖBET — Nihai Windows Release Candidate

Tarih: 9 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` · Önceki kabul: `AGNOBET_FINAL_WINDOWS_PACKAGE_ACCEPTANCE_TR.md` (v1.2.3)

**Sonuç:** Nihai teslim adayı **v1.2.4**. Bu turda yalnız son teslim engelleri kapatıldı:

- Offline replay alarm kartındaki yanıltıcı "Canlı aday" rozeti kaldırıldı.
- Kaynak ayrımı testlerle kilitlendi.
- v1.2.2 kapanışı kanıtlarla incelendi.

Paket temiz çıkarıldı ve kurulum klasöründen çalıştırıldı. Son denemede tüm kabul kontrolleri geçti:

- Başlatıcı kabulü: 32/32
- Tarayıcı/API turu: 14/14
- Bozuk durum dosyası: 1/1
- Durma nedeni doğrulaması: 2/2

Aynı paketle önceki iki denemenin üç turu, bu makinedeki geçici kaynak durumları yüzünden başarısız oldu (§4). Bunlar gizlenmedi.

---

## 1. Son ZIP

| | |
|---|---|
| Yol | `%LOCALAPPDATA%\AgNobet\professional-soc-live\windows-delivery-rc-20261209\delivery\Agnobet-SOC-Delivery-v1.2.4-Windows.zip` |
| SHA-256 | `71c5f94634f1fe580e5300cbcab370e1da0044716486b2011367d71b4f553614` (`.sha256` dosyası: OK) |
| Boyut | 105.936.687 bayt · 3.408 dosya + manifest · açılmış 288.836.543 bayt |
| Web | `1.0.0-rc.2`, dağıtım dizini `.next-phase5c-f1c0f2a00003`; `/api` ve `/health` → `http://127.0.0.1:47632` |
| Çalışma zamanı | Gömülü Python 3.12.10, Node v26.13.1. Model ve kanıt girdileri v1.2.3 ile aynı. |

**Eski paketler korundu, hiçbiri silinmedi.** v1.2 (`REJECTED-DO-NOT-DELIVER.txt`) ile v1.2.1, v1.2.2 ve v1.2.3 (`SUPERSEDED.txt`) kendi klasörlerinde duruyor. v1.2.3'ün notu v1.2.4'ü gösteriyor.

## 2. Commit

- Commit, sır taraması ve diff kontrolünden sonra `checkpoint/final-completion-phase1` dalına atıldı (hash'i bu raporu içeren commit'in kendisidir: `git log -1 -- docs/reports/AGNOBET_FINAL_RELEASE_CANDIDATE_TR.md`).
- **Push yapılmadı.**
- Kimlik yalnız bu commit için `git -c user.name/-c user.email` ile verildi; global ve repo yapılandırması değişmedi.
- Commit'e alınanlar:
  - kaynak kod ve testler;
  - raporlar;
  - `docs/evidence/windows-package-phase2/` altındaki betikler, JSON kanıtlar ve seçilmiş ekran görüntüleri.
- Commit'e **alınmayanlar:** ZIP'ler, `clean-install`, `qa-*` test profilleri ve parolalar (başlatıcının stdout'u hiçbir yere kaydedilmedi).
- Sürüm notu: ZIP, commit'ten hemen önceki çalışma ağacından üretildi. Paketlenen 21 Python modülü kaynakla bayt bayt aynı (`sourceMismatch: []`). Web derlemesi commit'e giren `live-alerts.tsx` ile yapıldı. Paket içeriğini etkileyen tüm değişiklikler bu commit'te.

## 3. Düzeltilen hata: offline replay kartında "Canlı aday" rozeti

**Sorun:**
- Alarm kartı, dedektörün doğrulama kapısını (`gate: live_candidate` → "Canlı aday" / "Live candidate") kaynak rozetiyle aynı satırda ve aynı biçimde gösteriyordu.
- `offline_replay` veya `lab_live` bir alarmda bu, alarmın canlı olduğu biçiminde okunabiliyordu.
- Sayaçlar ve güvenlik sınırları zaten doğruydu; sorun yalnız arayüzdeydi.

**Düzeltme** (`apps/web/src/components/windows-live/live-alerts.tsx`):
- Kartın ilk rozeti artık kaynağı açıkça adlandırıyor:

  | Kaynak | TR | EN |
  |---|---|---|
  | `live` | Canlı · fiziksel ağ | Live · physical network |
  | `lab_live` | Sanal lab · canlı sayılmaz | Virtual lab · not live |
  | `offline_replay` | Offline replay · canlı sayılmaz | Offline replay · not live |

- Yalnız fiziksel `live` kaynak canlı (primary) renk tonunu alıyor.
- Dedektör kapısı rozet olmaktan çıktı; "Dedektör doğrulama kapısı" / "Detector validation gate" başlıklı ayrı bir detay alanına taşındı.
- Research ve shadow ayrımı değişmedi:
  - `research_only` ve `shadow_ready` dedektörler alarm üretemez (parser bunları reddeder).
  - Shadow gözlemleri ayrı bir "Shadow gözlemleri (alarm değil)" listesinde.
  - Dedektör kapıları tablosu ayrı bir bölümde.

**Testlerin bulduğu ikinci hata:** zaten seçili olan kaynak sekmesine tıklamak listeyi boşaltıyordu. Kaynak değişmediği için yeniden yükleme de tetiklenmiyor, liste bir sonraki yoklamaya (3 s) kadar "yükleniyor" durumunda kalıyordu. Artık liste yalnız kaynak değiştiğinde sıfırlanıyor.

**Kaynak sayaçları ve canlı alarm sınırları değişmedi:**
- Backend'de kod değişikliği yok.
- Yalnız `portscan_behavior` dedektörü `liveAlert` yetkisine sahip.
- DDoS `shadow_ready`; CTU-13, Suricata ve Zeek `blocked`.

## 4. Test sonuçları

| Test | Sonuç |
|---|---|
| Web birim/bileşen testleri (`vitest run`) | **627/627 PASS** (40 dosya) |
| Yeni frontend regresyonu: 3 kaynak × TR/EN kart etiketi, ton, kapı alanı | 6/6 PASS (yukarıdakilere dahil) |
| Web `tsc --noEmit`, ESLint (değişen dosyalar) | PASS / PASS |
| Backend (`deploy/professional-live`, pytest) | **202/202 PASS** |
| Yeni backend regresyonu (`test_live_ids.py`): replay alarmı `offline_replay`; `live` ve `lab_live` listeleri boş; `live` sayacı 0; kapı alanı dedektörün kapısı; `liveVerified=false` | PASS |
| Temiz çıkarma (`verify_clean_install.py`) | PASS: 0 hash uyumsuzluğu, kaynakla bayt bayt aynı; kurulum dışından yüklenen modül 0 |
| Paketlenmiş başlatıcı durma nedeni (`verify_stop_reason.py`, gömülü Python ile) | PASS: web çökmesi ve kaynak kapısı nedenleri stderr'e yazılıyor |
| Başlatıcı kabulü (`acceptance.cjs`) | **32/32 PASS** (3. deneme) |
| Faz 2 tarayıcı/API turu (`phase2_acceptance.cjs`) | **14/14 PASS** (2. deneme) |
| Bozuk durum testi (`--corrupt-only`) | PASS (her iki denemede) |
| Sır taraması (gitleaks 8.30.0, `--redact`) | PASS: commit'e giren dosyalarda 0 bulgu; paket içeriğinde 41 bilinen yanlış pozitif (§6) |

**Aynı v1.2.4 paketiyle başarısız denemeler** (kanıtlar `docs/evidence/windows-package-phase2/failed-attempts/` altında):

1. **Deneme 1:** başlatmadan önce sistemde yalnız 2.940 MiB boş RAM vardı; bu makinede başka bir işin `rustc` derlemesi yaklaşık 2,2 GiB kullanıyordu.
   - Başlatıcı kabulü, Model Lab'in RAM kabul kapısında durdu (`503 model_resource_pressure`).
   - Faz 2 turu sırasında uygulama başlatıcının kaynak güvenlik kapısıyla kendini durdurdu. stderr kaydı: `AgNobet durduruldu / stopped: resource safety gate: Windows bellek rezervi azaldı…`.
   - Bu iki durma, kapıların tasarlandığı gibi çalıştığını gösteriyor. Eşikler değiştirilmedi.
2. **Deneme 2** (boş RAM 5.882 MiB):
   - Faz 2 turu ve bozuk durum testi geçti.
   - Başlatıcı kabulü, bağdaştırıcı keşfinde `discovery_failed` ile durdu. Hemen ardından aynı paketin `capture.discover()` fonksiyonu doğrudan iki kez çağrıldı; ikisi de başarılı oldu (5–6 s).
   - Olası neden, keşfin alt komutlarından birinin (`PowerShell` bağdaştırıcı sorgusu veya `tshark -D`) yük altında 8 s zaman aşımını aşması. **Bu kanıtlanmadı**, çünkü `capture.py` istisnanın türünü kaydetmiyor.
3. **Deneme 3:** başlatıcı kabulü 32/32 geçti.

## 5. v1.2.2 beklenmedik kapanışı: inceleme sonucu

- **Mevcut kanıtla kesin neden belirlenemedi.**
- **Gözlenenler:**
  - Son ekran görüntüsü 17:38:53.67'de alındı. 47631'e gönderilen kapatma isteği 17:38:53.92'de `ECONNREFUSED` aldı.
  - Windows Application ve System günlüklerinde 17:37–17:40 arasında kayıt yok: çökme, WER, kaynak tükenmesi veya CrashDumps.
  - O sürüm durma nedenini yazdırmıyordu.
  - Ölçülen son bellek örneği (boş RAM 3.219 MiB, commit 2.004 MiB) eşiklerin üstündeydi, ancak durma anında ölçüm yoktu.
- **Koddaki olası yollar:**
  - RAM/commit/disk kapısı (`keep_running`);
  - ~6 s süren %95 üstü CPU (`Sustained CPU pressure`);
  - web sunucusunun (node) çökmesi;
  - `/windows/shutdown` isteği (test bu isteği o ana kadar göndermemişti).
- **Destekleyen ama kanıtlamayan gözlem:** v1.2.4 deneme 1'de, aynı test akışında, bellek baskısı altında başlatıcı nedenini yazarak durdu ("resource safety gate"). v1.2.2'deki durmanın da benzer olması *olasıdır*; bu, gerçek neden olarak sunulmamaktadır.
- **v1.2.3 ve sonrasında durma nedenleri kaydediliyor:**
  - `launch.py` `stopped()` fonksiyonu; birim testi `test_launch_monitor.py`.
  - v1.2.4 paketindeki başlatıcıyla `verify_stop_reason.py` doğrulaması.
  - Gerçek bir durmada stderr'e yazıldığı da deneme 1'de görüldü.

## 6. Güvenlik

- **gitleaks, commit'e giren 86 dosya** (değişen ve yeni dosyalar): **0 bulgu**.
- **gitleaks, v1.2.4 paket içeriği:** 41 bulgu, v1.2.1–v1.2.3 ile aynı yanlış pozitifler:
  - 36'sı manifestteki dosya SHA-256 değerleri;
  - 5'i Next.js'in derleme sırasında ürettiği önizleme ve server-action anahtarları. Dil seçimi server action'ı için gereklidirler; kullanıcı veya hizmet kimlik bilgisi değillerdir.
  - Gerçek sır bulunmadı.
- **Kanıt JSON'ları** parola, oturum çerezi ve CSRF belirteci için tarandı: yok. Başlatıcının stdout'u (tek seferlik parolalar) hiçbir dosyaya yazılmadı.
- **Kapsam dışı tutulanlar:** fiziksel Wi-Fi yakalama, aktif tarama, yeni PortScan ve DDoS/flood yapılmadı. Keşif adımı yalnız bağdaştırıcıları listeler.
- **Diğer projeler ve süreçler:** AFET360, S ve diğer projelere dokunulmadı; `rustc` dahil başka işlere ait hiçbir süreç durdurulmadı. Yalnız bu görevin başlattığı süreçler kapandı; sonunda kurulum yolundan süreç kalmadı, 47631/47632 dinlemiyor.
- **Değişmeyenler:** RAM eşikleri (2048 / 1024 / 256 MiB) değiştirilmedi; kullanıcının kalıcı profiline dokunulmadı.

## 7. Kalan riskler

1. **Bellek baskısı:**
   - Başlatıcı, boş RAM 2.048 MiB veya boş commit 1.024 MiB altına düşünce uygulamayı güvenli biçimde durdurur. Model Lab ise ek kabul kapısına sahiptir.
   - Demo makinesinde ağır başka işler (derleme, çok sekmeli tarayıcı) varsa uygulama demo sırasında kapanabilir.
   - Davranış doğru, ancak sunum açısından risk.
2. **Bağdaştırıcı keşfi:**
   - Yük altında `discovery_failed` görülebilir (§4, deneme 2). Kalıcı değil; durum yenilenince düzeliyor.
   - Kök neden kanıtlanmadı. İstisna türünün kaydedilmesi sonraki bir iyileştirme olabilir.
3. **Durma mesajının kodlaması:** başlatıcı çıktısı bir dosyaya veya boruya yönlendirildiğinde Türkçe karakterler bozuk görünebilir ("azald�"), çünkü Windows'ta yönlendirilen stderr sistem kod sayfasıyla yazılıyor. Normal konsol penceresinde etkisi yok.
4. **Test edilmeyenler:**
   - Paketle canlı PortScan ve fiziksel yakalama bu turda test edilmedi (talimat).
   - Medium/High PortScan için önceki kanıtlar geçerli: `docs/evidence/portscan-lab-final`, `portscan-high-live`, `portscan-merge-live`. İlgili `live_ids.py`, `live_alerts.py` ve `capture.py` değişmedi.
5. **Bilinçli ürün kısıtları:** Suricata/Zeek canlı motorları, üretim IDS'i ve CTU-13 Botnet `blocked`; DDoS yalnız shadow. Bunlar arayüzde açıkça yazıyor.
6. **Statik Next.js anahtarları:** server-action anahtarları paket içinde statik. Yalnız loopback üzerinde çalışan, tek kullanıcılı kurulumda risk düşük.

## 8. Son demo hazırlığı

1. ZIP'i yeni bir klasöre çıkarın ve SHA-256 değerini `.sha256` dosyasıyla doğrulayın.
2. Demodan önce ağır işleri kapatın ve boş RAM'in **en az ~3,5 GiB** olduğundan emin olun. Bu aralık testlerde sorunsuzdu.
3. `Agnobet-Professional-SOC.cmd` ile başlatın. Konsolda gösterilen tek seferlik admin/analist parolalarını yalnız ekrandan kullanın.
4. **Önerilen akış:**
   - Genel Bakış (gerçek veri: 861 telemetri, 8 sinyal, 8 olay)
   - Canlı İzleme → Canlı IDS → `CANLI 0 / SANAL LAB 0`
   - Yönetici olarak **Offline replay → PORTSCAN.** Kart "Offline replay · canlı sayılmaz" rozetiyle görünür; canlı sayaç 0'da kalır.
   - Olay ayrıntısı ve kanıt zinciri
   - Model Lab (offline replay, araştırma etiketleri)
   - Orbital
   - TR/EN geçişi
5. **Söylenmemesi gerekenler:** DDoS ve Botnet canlı tespit edilmiyor (shadow / blocked). Offline replay ve sanal lab alarmları canlı değildir. Coğrafya verisi yok ve uydurulmadı.
6. Uygulama kendiliğinden kapanırsa konsoldaki `AgNobet durduruldu / stopped: …` satırı nedeni gösterir. Bellek kapısıysa yer açıp yeniden başlatın.
7. Kapatmak için arayüzdeki kapatma işlemini veya konsolda Ctrl+C kullanın.

Kanıtlar: `docs/evidence/windows-package-phase2/`

- `phase2-browser/` · `launcher-acceptance/` · `failed-attempts/`
- `verify-clean-install.json` · `verify-stop-reason.json` · `gitleaks-package-v1.2.4-redacted.json`
