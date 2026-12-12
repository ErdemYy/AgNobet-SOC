# AğNöbet — Demo Studio Sunum Rehberi

Bu rehber bitirme projesi savunmasında AğNöbet'in nasıl gösterileceğini ve sık sorulan teknik soruların nasıl yanıtlanacağını anlatır.

Buradaki her iddia, projedeki kod, test veya kanıt dosyalarına dayanır. Doğrulanmamış bir sonuç "hazır" olarak sunulmaz.

---

## 1. Proje amacı

AğNöbet, yerel olarak çalışan bir ağ saldırı tespit (IDS) ve güvenlik operasyon merkezi (SOC) platformudur.

Ham ağ kaydını (PCAP) aşağıdaki zincirden geçirir:

- iki gerçek IDS motoru;
- gözlemler;
- tespit sinyalleri;
- olay kayıtları;
- kanıt;
- analist işlemleri.

Amaç, her alarmın **neden** üretildiğini açıklayabilen ve hangi kayıttan geldiğini hash ile kanıtlayabilen bir sistemdir.

Sunum internet bağlantısı gerektirmez.

## 2. Sistem mimarisi

```
PCAP / izole lab kaynağı
   ↓
Suricata 8.0.8 (Windows, yerel)   +   Zeek 9.0.2 (WSL, yalıtılmış)
   ↓
Gözlem (flow, dns, http, ssh, tls, ids_alert)
   ↓
Tespit sinyali (davranış kuralı veya IDS imzası)
   ↓
Olay kaydı (incident: kaynak bazlı korelasyon, önem, MITRE ATT&CK)
   ↓
Kanıt (PCAP SHA-256, motor kayıtları, kural koşulları)
   ↓
Analist işlemi (atama, not, durum, kapatma) + audit
```

**Suricata:**

- İkilisi SHA-256 ile sabitlenmiştir.
- Yapılandırma ve kural dosyalarının hash'leri her çalıştırmada doğrulanır.
- Windows Job Object ile bellek ve süre sınırı altında çalışır.

**Zeek:**

- İmaj özeti sabitlenmiş bir WSL dağıtımında, ağsız bir namespace'te çalışır.
- Windows sürücülerini görmez.
- 512 MiB bellek ve 120 saniye süre sınırı vardır.

**SOC:**

- Gözlemleri deterministik kimliklerle saklar.
- Aynı kaydın iki kez yüklenmesi yeni kayıt üretmez.

**Demo Studio:**

- Bu zincirin üzerine kurulu bir sunum katmanıdır.
- Ayrı bir analiz motoru yoktur.
- Mevcut `analyze_offline` hattını ve SOC API'lerini kullanır.

## 3. Kullanılan teknolojiler

| Katman | Teknoloji |
|---|---|
| İmza tabanlı IDS | Suricata 8.0.8 (yerel Windows kurulumu) |
| Ağ protokol analizi | Zeek 9.0.2 (WSL 2, yalıtılmış) |
| Paket yakalama (yalnız izinli lab) | Npcap loopback + tek `dumpcap` |
| Arka uç | Python (yerel HTTP sunucusu, RBAC, CSRF, audit) |
| Ön yüz | Next.js / React / TypeScript, TR/EN |
| Testler | pytest, Vitest, TypeScript, ESLint |

## 4. Suricata ve Zeek farkı

| | Suricata | Zeek |
|---|---|---|
| Yaklaşım | İmza eşleşmesi: bilinen desenleri arar | Protokol çözümleme: ağda ne olduğunu kaydeder |
| Çıktı | `eve.json` alarm ve olayları | `conn`, `dns`, `http`, `ssh`, `ssl` kayıtları |
| AğNöbet'teki rolü | İmza sinyali (`ids_signature`) | Davranış kurallarının girdisi (PortScan, DNS, SSH, beaconing) |
| Güçlü yanı | Bilinen saldırıyı kesin ve hızlı bulur | İmzası olmayan davranışı tanımlamaya veri sağlar |

Arayüzde **imza** ve **davranış** tespitleri ayrı rozetlerle gösterilir.

## 5. PortScan nasıl tespit ediliyor?

- **Dikey tarama:** Bir kaynağın aynı hedefte **en az 15 farklı TCP portunu** denemesi. Kaynak, Zeek `conn` kayıtlarıdır.
- **Yatay tarama:** Bir kaynağın aynı portu **300 saniye içinde en az 20 farklı hedefte** denemesi. Bağlantıların çoğu yanıtsız kalır.
- Eşikler değerlendirmeden önce sabitlenmiştir. Laboratuvar verisine göre ayarlanmamıştır (kod: `soc_engine.py`, Faz 5A notu).
- İki tarama türü de aynı kaynağın olay kaydında birleşir. MITRE tekniği **T1046 (Network Service Discovery)** olarak atanır.
- **Canlı PortScan dedektörü:** `portscan_behavior`, `live_candidate` aşamasındadır. TCP SYN, NULL, FIN ve Xmas yoklamalarını görür; UDP ve ICMP taramalarını kapsamaz.

## 6. Yanlış pozitif nedir?

Yanlış pozitif, zararsız bir etkinliğin saldırı olarak işaretlenmesidir. Örnekler:

- zafiyet tarayıcıları ve envanter araçları PortScan'e benzer;
- yedekleme ve otomasyon araçları SSH bağlantı patlaması üretir;
- güncelleme denetimleri beaconing'e benzer.

AğNöbet bu riskleri her senaryoda açıkça yazar. Demo Studio'da her senaryo kartında "Yanlış pozitif sınırlaması" alanı bulunur.

**Normal Trafik Karşılaştırması** bölümü şunları gösterir:

- DNS, HTTP, TLS ve başarılı SSH içeren temel kayıtta davranış dedektörleri **sıfır** sinyal üretir. Bu sonuç gerçek analizden gelir.
- Görülen tek sinyal, bilinçli olarak eklenmiş zararsız bir Suricata lab kanaryasıdır (`sid 9000001`). Saldırı değildir.
- UDP/ICMP Shadow değerlendirmesinde 7036 benign pencerede yanlış pozitif yoktur (FP 0).

## 7. SOC olayı nasıl yönetiliyor?

1. **Olay kaydı açılır:**
   - önem derecesi;
   - kaynak türü (sentetik lab, PCAP kaydı, izole canlı lab);
   - ilişkili sinyaller;
   - zaman çizelgesi;
   - MITRE teknikleri.
2. **Analist** olayı kendine atar. Sürüm kontrolü vardır; eşzamanlı değişiklik reddedilir.
3. **Not eklenir.** Aynı istek kimliğiyle tekrarlanan not ikinci kez yazılmaz.
4. **Durum geçişi ve kapatma** gerekçeyle yapılır. Kapatılmış olay, yeni veri gelse de kapalı kalır.
5. **Her işlem audit günlüğüne yazılır.** Token ve parola asla yazılmaz.

## 8. Kanıt bütünlüğü nasıl korunuyor?

- **Kayıtlar:** Her PCAP kaydının SHA-256'sı manifestte tutulur. Olay kaydından kanıta inildiğinde bu hash görünür.
- **Demo kit kayıtları:** Sabitlenmiş SHA-256 değerleriyle doğrulanır. Değiştirilmiş bir dosya "hazır" sayılmaz.
- **Önceden kaydedilmiş analiz sonuçları:** `recorded-results.json` dosyası koddaki sabit hash ile kontrol edilir. Düzenlenmiş dosya gösterilmez.
- **Yüklenen PCAP:**
  - Yalnız veri olarak işlenir: sihirli sayı ve kayıt yapısı bellekte doğrulanır, dosya adı yalnız görüntüleme içindir.
  - Bilinmeyen PCAP özel trafik içerebileceği için **yalnız disk şifrelemesi doğrulandığında** diske yazılır.
- **Köken:** Çevrimdışı analiz hiçbir zaman "canlı" sayılmaz.
  - Sentetik kayıtlar `lab_simulation` kökeniyle etiketlenir.
  - Yüklenen kayıtlar `pcap_replay` kökeniyle etiketlenir.

## 9. Gerçek analiz ve Shadow Mode farkı

- **Gerçek (çevrimdışı) analiz:**
  - Suricata ve Zeek motorları PCAP'i gerçekten işler.
  - Sonuç SOC'ye sinyal ve olay olarak girer.
- **Shadow Mode:**
  - Dedektör çalışır ve adayları kaydeder, ancak **canlı alarm üretmez**.
  - UDP/ICMP flood, DDoS göreli pencere ve beaconing canlı dedektörleri Shadow Mode'dadır.
  - Botnet modeli engellidir (alan kayması nedeniyle güvenilir değil).
- **Live candidate:** Canlı alarm üretebilen tek dedektör PortScan davranış kuralıdır. Bu kural da yalnız izinli, izole lab trafiğinde gösterilir.

## 10. Demo adımları

**Hazırlık (sunumdan önce):**

1. Sunum için ayrı bir profil kullanın; analist işlemleri kalıcıdır:
   ```powershell
   python launch.py --profile "$env:LOCALAPPDATA\AgNobet\DemoStudio"
   ```
2. Kit kayıtlarının hash'lerini doğrulayın:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
   ```
3. Hazırlık kontrolünü çalıştırın. Bu kontrol salt okunurdur ve hiçbir motor başlatmaz:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
   ```
4. Uygulamada **Demo Studio → Demo Sağlık Kontrolü** bölümünü açın.

**Sunum (Demo Studio → Sunum Akışı → Sunumu başlat):**

| # | Adım | Gösterilecek |
|---|---|---|
| 1 | AğNöbet nedir? | Proje amacı |
| 2 | Mimari ve gerçek motorlar | Sağlık kontrolünde Suricata/Zeek durumu |
| 3 | Normal trafik | Normal Trafik Karşılaştırması: davranış sinyali 0 |
| 4 | PortScan | Senaryo 01/02 → "Gerçek analiz çalıştır" → sonuç ve SOC bağlantısı |
| 5 | DNS/SSH/Suricata | Senaryo 03, 04, 05 kartları |
| 6 | SOC olayı | Olay kayıtları sayfası: atama, not, kapatma |
| 7 | Kanıt ve audit | Kanıt hash'i, audit günlüğü |
| 8 | İzole canlı lab | Yalnız kabul edildiyse. Aksi halde "kabul edilmedi" notuyla atlanır |
| 9 | Sonuçlar | Sınırlamalar ve Shadow Mode |

Klavye kısayolları: `→` sonraki adım, `←` önceki adım, `Esc` sunumdan çıkış. **Tam ekran** düğmesi tarayıcı tam ekranını açar.

## 11. Beklenen ekranlar

- **Senaryo Kütüphanesi:** 10 senaryo. Her biri Hazır, Kısıtlı veya Engelli olarak gösterilir ve gerekçesi açıkça yazar.
  - Senaryo kaydı bu bilgisayarda yoksa senaryo "Kısıtlı" olur.
  - Canlı lab kabul edilmediyse senaryo 10 "Engelli" olur.
- **PCAP Analiz Merkezi:**
  - kit kayıtları listesi (hash, boyut, lisans);
  - dosya seçici;
  - analiz sonucu (motor sürümleri, gözlem türleri, sinyaller, kayıtlı sonuçla karşılaştırma).
- **Normal Trafik Karşılaştırması:** saldırı kaydı, temel kayıt ve UDP benign pencereler yan yana.
- **İzole Canlı Laboratuvar:**
  - 9 koşul listesi;
  - koşulların hepsi sağlanmadan başlatma düğmesi kapalıdır;
  - başlatma için ayrıca açık onay istenir.
- **SOC Olay İncelemesi:** zincir şeması ve gerçek SOC sayfalarına bağlantılar.
- **Demo Sağlık Kontrolü:** motorlar, bellek, kayıtlar, kayıtlı sonuç bütünlüğü, SOC ve internet ("Gerekmiyor").

## 12. Hata durumunda yapılacaklar

| Durum | Ne görünür | Ne yapılır |
|---|---|---|
| İnternet yok | Hiçbir şey etkilenmez | Devam edin |
| WSL/Zeek başlamıyor | Zeek "Hazır değil"; analiz yalnız Suricata ile yapılır, manifestte Zeek durumu yazar | Sonucu açıklayın, gerekirse kayıtlı sonucu gösterin |
| Suricata kurulu değil | "Suricata bu bilgisayarda kurulu değil" | **Önceden kaydedilmiş analiz** bölümünü gösterin |
| Bellek yetersiz | "Bellek rezervi yetersiz; motor başlatılmadı" | Diğer uygulamaları kapatın. Bellek eşikleri düşürülmez. |
| PCAP reddedildi | Neden: biçim, boyut, ad, şifreleme | Kit kaydını kullanın |
| Analiz başarısız | Hata mesajı ve kayıtlı sonuç | "Önceden kaydedilmiş analiz" etiketiyle devam edin. Bu yeni analiz değildir, bunu söyleyin. |

## 13. Olası sorular ve kanıtlanabilir cevaplar

**S: Bu sonuçlar gerçek mi, yoksa ekrana yazılmış sayılar mı?**
C: Senaryo durumları SOC'deki gerçek sinyallerden ve hash ile doğrulanmış kayıtlardan türetilir. Kod: `demo_studio.py → scenarios()`. Bir kural sinyali yoksa senaryo "Engelli" görünür; bu durum testle de doğrulanmıştır (`test_demo_studio.py`).

**S: Kullandığınız saldırı kayıtları gerçek mi?**
C: İki tür kayıt var. Bu ayrım arayüzde ve kitte açıkça etiketlenir.
- **Sentetik lab kayıtları:** Projedeki deterministik üreteçlerle oluşturuldu ve `lab_simulation` olarak etiketlendi. Gerçek Suricata 8.0.8 ve Zeek ile analiz edildi.
- **CIC-IDS2017 kesitleri:** Kamu veri setinden alınmıştır ve atıf zorunludur. Yayıncı sayfası yeniden dağıtım şartı belirtmediği için bu kesitler ne USB kitine ne de Windows paketine konur; uygulamada "Dağıtıma dahil değil" olarak listelenir ve replay düğmeleri pasiftir; ayrıntı `docs/LISANS-VE-VERI-KAYNAKLARI-TR.md` içindedir.

**S: Zeek sürümü neden bazı kayıtlarda 9.0.1?**
C: Paketlenmiş iki kayıtlı koşu Zeek 9.0.1 döneminde üretildi. Güncel pin 9.0.2'dir. Kayıtlı sonuçlar oldukları gibi gösterilir ve değiştirilmez.

**S: Normal trafikte neden bir Suricata alarmı var?**
C: `sid 9000001`, sentetik kanarya URI'sini eşleyen zararsız bir lab kuralıdır. Motorun PCAP'i gerçekten incelediğini kanıtlamak için vardır. Davranış dedektörleri bu kayıtta sıfır sinyal üretir.

**S: Canlı ağda çalışıyor mu?**
C: Canlı yakalama yalnız Npcap loopback üzerindeki 127.77.0.0/24 izole lab ağında mümkündür. Fiziksel ağ yakalaması üç katmanda reddedilir. Canlı lab ancak şu koşulların hepsiyle başlar:
- BitLocker koruması;
- izolasyon ve kaynak ayrımı attestasyonları;
- iki yayın anahtarı;
- motorların hazır olması;
- ayrı açık izin.

Bu kurulumda bu koşullar sağlanmadıysa canlı lab gösterilmez ve bu açıkça söylenir.

**S: DDoS tespit edebiliyor musunuz?**
C: DDoS ve UDP/ICMP flood dedektörleri Shadow Mode'dadır; aday üretir ama canlı alarm vermez. UDP/ICMP değerlendirmesinin sonucu: TP 409, FP 0, FN 0, TN 7036. Yalnız hacim ve protokol payı ölçüldü, ICMP duyarlılığı ölçülmedi.

**S: Yanlış pozitifi nasıl azaltıyorsunuz?**
C: Üç yolla:
- eşikler önceden sabitlenir;
- güvenilmeyen dedektörler Shadow Mode'da tutulur;
- her alarmın kural koşulları ve gözlenen değerleri kanıt olarak gösterilir.

Sunum için hiçbir eşik değiştirilmedi.

**S: Kanıtın değiştirilmediğini nasıl bilirsiniz?**
C: PCAP, kayıtlı sonuç dosyası ve motor ikilileri SHA-256 ile sabitlidir. Uyuşmazlık durumunda sistem sonucu reddeder.

**S: Bir PCAP yüklenince bilgisayar tehlikeye girer mi?**
C: PCAP yalnız veri olarak işlenir:
- en çok 64 MiB kabul edilir;
- sihirli sayı ve kayıt yapısı bellekte doğrulanır;
- çalıştırılabilir dosyalar reddedilir;
- sabit adlı geçici bir kopya kullanılır ve iş bitince silinir;
- motorlar bellek ve süre sınırı altında çalışır.

**S: Analist işlemleri kayıt altında mı?**
C: Evet. Atama, not, durum değişikliği, analiz ve izin işlemleri audit günlüğüne yazılır. Reddedilen yetkisiz denemeler de yazılır.

## 14. Sınırlamalar (açıkça söylenmeli)

- **Fiziksel ağ:** Fiziksel Wi-Fi üzerinde canlı tespit kabulü yoktur.
- **Canlı lab:** BitLocker ve attestasyon koşulları sağlanana kadar başlatılamaz.
- **Shadow Mode:** UDP/ICMP flood, DDoS ve beaconing canlı dedektörleri Shadow Mode'dadır; Botnet modeli engellidir.
- **Senaryo kayıtları:** Senaryo 01–06 sentetik lab kayıtlarına dayanır.
- **Eksik PCAP:** UDP/ICMP flood için kitte PCAP yoktur; yalnız pencere değerlendirme kanıtı vardır.
