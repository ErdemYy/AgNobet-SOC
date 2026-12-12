# AğNöbet — 10–15 Dakikalık Sunum Rehberi

Bu rehber, bitirme projesi sunumunda AğNöbet'in hocanın karşısında **internet ve gerçek ağ yakalaması olmadan**, her seferinde aynı sonucu verecek şekilde nasıl gösterileceğini anlatır.

> **Temel kural:**
> - Kayıtlı (önceden üretilmiş) kanıt, canlı sonuç gibi gösterilmez.
> - Ekranda "kayıtlı", "offline replay", "Shadow" veya "sentetik" etiketi varsa bunu yüksek sesle söyleyin.

---

## Sunumdan önce (≈10 dakika, hoca gelmeden)

1. **USB kitini doğrulayın.** Sonuç `Sorunlu: 0` olmalıdır:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
   ```
2. **Bilgisayarı kontrol edin.** Bu kontrol salt okunurdur; hiçbir motoru veya yakalamayı başlatmaz:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
   ```
3. **AğNöbet'i yeni ve ayrı bir sunum profiliyle başlatın.** Mevcut çalışma profillerini kullanmayın.
   ```powershell
   .\Agnobet-Professional-SOC.cmd --profile "$env:LOCALAPPDATA\AgNobet\Sunum-2026"
   ```
   - Launcher, `admin` ve `analyst` için **tek kullanımlık parolaları** ekrana yazar.
   - Parolaları bir yere kaydetmeyin; sunum bitince profil silinebilir.
4. **Ön kontrolleri tamamlayın.**
   - Tarayıcıda `http://127.0.0.1:47631` adresini açın ve `admin` ile giriş yapın.
   - Dil seçiciden **TR**'yi seçin.
   - Ana sayfadaki durum panelinde **Hakkında** satırında arayüz ve sunucu sürümü aynı olmalıdır.
   - Demo Studio → **G Demo Sağlık Kontrolü** açılmalı; "Proje kayıtları (zorunlu)" ile "Kayıtlı sonuç bütünlüğü" **Hazır** görünmelidir.
   - "Harici kayıtlar (isteğe bağlı)" satırı **İsteğe bağlı** görünür. Üç CIC-IDS2017 kesiti dağıtıma dahil olmadığı için bu beklenen durumdur; hata değildir.
5. **Güvenli sunum yolunu kontrol edin.** Demo Studio → **A Senaryo Kütüphanesi**'nde "01 Dikey port taraması" **Hazır** görünmelidir. Bu senaryo projenin kendi sentetik kaydının kayıtlı analizidir; hiçbir düğmeye basmak, ağ yakalamak veya replay çalıştırmak gerekmez.

> **Yapmayın:**
> - "Bağdaştırıcıları yenile" ve "Yakalamayı Başlat" düğmelerine basmayın. Bu sunum gerçek ağ kullanmaz.
> - Motorlar kuruluysa bile **Gerçek analiz çalıştır** sunumun zorunlu parçası değildir. Bellek veya WSL sorunu sunumu bozmasın diye varsayılan yol kayıtlı kanıttır.

---

## Akış

| # | Süre | Bölüm | Ekran |
|---|---|---|---|
| 1 | 2 dk | Amaç ve mimari | Ana sayfa → Mimari bölümü |
| 2 | 1 dk | SOC Overview | Genel Bakış |
| 3 | 1 dk | Ağ telemetrisi | Telemetri |
| 4 | 1,5 dk | Normal trafik karşılaştırması | Demo Studio → C |
| 5 | 2 dk | PortScan tespiti | Demo Studio → A (senaryo 01–02); Tespitler |
| 6 | 1,5 dk | Suricata ve Zeek kanıtı | Demo Studio → B ve E; Sensörler |
| 7 | 1,5 dk | Incident inceleme | Olaylar → olay detayı |
| 8 | 1 dk | Demo Studio | Demo Studio → A ve F |
| 9 | 1,5 dk | Güvenlik kapıları ve kanıt bütünlüğü | Demo Studio → G, Canlı Ağ İzleme, Hakkında, `verify-kit.ps1` |
| 10 | 1 dk | Sonuç ve sınırlamalar | Bu rehberin son bölümü |

**Toplam:** yaklaşık 14 dakika, ve soru-cevap için birkaç dakikalık pay.

---

### 1. Amaç ve mimari (2 dk)

**Ekran:** Ana sayfa (`/`) → mimari bölümü.

**Söylenecek:**
- AğNöbet yerel çalışan bir ağ saldırı tespit (IDS) ve güvenlik operasyon merkezi (SOC) platformudur.
- Ham ağ kaydı (PCAP) şu zincirden geçer: **Suricata** (imza) → **Zeek** (protokol günlükleri) → açıklanabilir davranış dedektörleri → SOC olayı → analist işlemleri → audit.
- Her alarmın nedeni ve hangi kayıttan geldiği **SHA-256** ile kanıtlanabilir.
- Uygulama internet gerektirmez.

### 2. SOC Overview (1 dk)

**Ekran:** Genel Bakış.

**Söylenecek:**
- Açık olaylar, önem dağılımı ve son tespitler buradan izlenir.
- Bu sayılar SOC deposundaki gerçek kayıtlardan hesaplanır; ekrana sabit yazılmış sayı yoktur.

### 3. Ağ telemetrisi (1 dk)

**Ekran:** Telemetri.

**Söylenecek:**
- İşlenen kayıtlardan çıkan akış ve protokol özetleri burada görünür.
- Sunumda gösterilen telemetri yüklü kayıtlardan gelir; canlı ağdan gelmez.

### 4. Normal trafik karşılaştırması (1,5 dk)

**Ekran:** Demo Studio → **C Normal Trafik Karşılaştırması**.

**Söylenecek:**
- Saldırı kaydı ile temel (normal) kayıt yan yana gösterilir.
- Normal kayıtta davranış dedektörleri **sıfır sinyal** üretir.
- Normal kayıtta görünen tek Suricata eşleşmesi `sid 9000001`'dir. Bu, motorun PCAP'i gerçekten okuduğunu kanıtlayan zararsız bir **lab kanarya** kuralıdır, saldırı imzası değildir.

### 5. PortScan tespiti (2 dk)

**Ekran:** Demo Studio → **A Senaryo Kütüphanesi** → "01 Dikey port taraması" ve "02 Yatay port taraması"; ardından **Tespitler** (`port_scan` kuralları).

**Söylenecek:**
- PortScan davranış kuralı, sabit eşiklerle bir kaynaktan kısa sürede çok sayıda hedef port (dikey) veya adres (yatay) denemesini yakalar.
- Gösterilen sinyaller projenin kendi **sentetik lab kaydı** (`agnobet-detection-scenarios.pcap`) üzerinde Zeek günlüklerinden üretilmiştir. Kaynak `lab_simulation` olarak etiketlidir; **gerçek saldırı kaydı değildir**.
- Bu, önceden yapılmış ve hash ile sabitlenmiş bir **kayıtlı analizdir**; canlı tespit değildir ve canlı sayaçlara eklenmez.
- Canlı alarm üretebilen tek dedektör PortScan kuralıdır. Canlı kullanım yalnız izinli ve izole lab ağında mümkündür; bu sunumda canlı yakalama yapılmaz.
- Canlı Ağ İzleme sayfasındaki CIC-IDS2017 replay düğmeleri bu pakette **pasiftir** ve "dağıtıma dahil değil" notu gösterir: yayıncı yeniden dağıtım şartı belirtmediği için bu kesitler pakete konmadı.

### 6. Suricata ve Zeek kanıtlarının açıklanması (1,5 dk)

**Ekran:** Demo Studio → **B PCAP Analiz Merkezi** (kit kayıtları listesi) ve **E SOC Olay İncelemesi**; isterseniz **Sensörler**.

**Söylenecek:**
- **Suricata** imza eşleşmesi üretir; **Zeek** bağlantı, DNS ve SSH günlükleri üretir. Davranış dedektörleri Zeek günlükleri üzerinde çalışır.
- Burada gösterilen motor sonuçları, sentetik lab kayıtlarının gerçek Suricata 8.0.8 ve Zeek 9.0.1 ile yapılmış **kayıtlı analizidir**. Kayıt tarihi 2026-12-11'dir.
- Sonuç dosyası SHA-256 ile sabittir; değiştirilirse uygulama onu reddeder.
- CIC-IDS2017 kesitleri bu pakette yoktur. Katalogda hash'leri ve geçmiş araştırma sonuçları durur; bunlar Suricata/Zeek analizi veya canlı tespit gibi **sunulmaz**.

### 7. Incident inceleme (1,5 dk)

**Ekran:** Olaylar → bir olay detayı.

**Göster:**
- Olayın sinyalleri, kanıt hash'i ve zaman çizelgesi.
- Olayı kendinize atayın, kısa bir not ekleyin.
- İsterseniz durumunu değiştirin. Her işlem audit günlüğüne yazılır; günlük **Kullanıcılar → Audit** sayfasında görünür.

**Söylenecek:**
- Analist rolü olayları okuyabilir ama yönetici işlemlerini yapamaz.
- RBAC, Origin ve CSRF kontrolleri sunucu tarafında uygulanır.

### 8. Demo Studio (1 dk)

**Ekran:** Demo Studio → **A Senaryo Kütüphanesi** ve **F Sunum Akışı**.

**Söylenecek:**
- 10 senaryonun her biri **Hazır**, **Kısıtlı** veya **Engelli** olarak, gerekçesiyle gösterilir.
- Durumlar SOC'deki gerçek sinyallerden türetilir.
- Senaryo 07 (UDP/ICMP flood) yalnız pencere değerlendirmesine dayanır; PCAP'i yoktur.
- Senaryo 10 (izole canlı PortScan) kabul koşulları sağlanmadığı için **Engelli**dir. Bu bir eksik değil, güvenlik kararıdır.

### 9. Güvenlik kapıları ve kanıt bütünlüğü (1,5 dk)

**Ekran:** Demo Studio → **G Demo Sağlık Kontrolü**; Canlı Ağ İzleme üst kısmı; ana sayfa **Hakkında**.

**Söylenecek:**
- **Kayıtlar:** "Proje kayıtları (zorunlu)" ve "Kayıtlı sonuç bütünlüğü" kontrolleri, iki proje PCAP'inin ve sonuç dosyasının SHA-256 pinini doğrular.
- **Canlı Ağ İzleme:** ekran "**Henüz taranmadı**" der. Uygulama açılışta hiçbir ağ bağdaştırıcısını sorgulamaz; tarama yalnız yöneticinin açık isteğiyle yapılır.
- **Lab anahtarları:** canlı lab yayın anahtarları kapalıdır. Fiziksel ağ yakalaması reddedilir.
- **Shadow Mode:** DDoS, UDP/ICMP flood ve beaconing dedektörleri Shadow Mode'dadır; Botnet modeli engellidir. Hiçbiri canlı alarm üretmez.
- **Sürüm:** **Hakkında** panelinde arayüz ve sunucu sürümü aynıdır. Paket bu iki sürüm farklıysa oluşturulamaz.
- İsterseniz USB'de `verify-kit.ps1` çıktısını gösterin.

### 10. Sonuç ve sınırlamalar (1 dk)

**Söylenecek** (bunları açıkça söyleyin):
- **Fiziksel ağ:** fiziksel Wi-Fi üzerinde canlı tespit kabulü yapılmadı.
- **Canlı lab:** BitLocker ve izolasyon kanıtları sağlanmadan başlatılamaz.
- **Shadow Mode:** DDoS ve UDP/ICMP flood dedektörleri Shadow Mode'dadır; Botnet modeli engellidir.
- **Kayıtlar:** sunumdaki bütün tespit kayıtları projenin kendi sentetik kayıtlarıdır. CIC-IDS2017 kesitleri lisans nedeniyle dağıtılmaz; yalnız katalogda hash ve atıf olarak durur.
- **Sürüm:** bu sürüm yerel geliştirme yapısıdır; üretim kullanımına hazır değildir.

---

## Sorun çıkarsa

| Durum | Ne yapılır |
|---|---|
| İnternet yok | Hiçbir şey etkilenmez; devam edin. |
| Suricata/Zeek kurulu değil veya hazır değil | Kayıtlı analizle devam edin ve bunun yeni bir analiz olmadığını söyleyin. |
| CIC replay düğmeleri pasif | Beklenen durum: bu kesitler dağıtıma dahil değil. Senaryo 01–02 ile devam edin. |
| Senaryo 01 "Hazır" değil | Yeni sunum profiliyle başlattığınızı ve paket bütünlüğünü (`Hakkında`, Demo Sağlık Kontrolü) kontrol edin. |
| Hakkında'da sürüm uyuşmazlığı uyarısı | Kurulum karışmıştır. Paketi temiz bir klasöre yeniden çıkarın. |
| `verify-kit.ps1` sorun bildiriyor | Değişen veya eksik dosyayı kullanmayın; kiti orijinalinden yeniden kopyalayın. |

Ayrıntılı soru-cevap için `presentation/AGNOBET_DEMO_REHBERI_TR.md` dosyasının 13. bölümüne bakın.
