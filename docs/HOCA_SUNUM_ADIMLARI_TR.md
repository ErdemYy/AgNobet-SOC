# AğNöbet — Hoca Sunumu: Adım Adım Gösterim ve Test

Bu not, sunumda neyin nasıl gösterileceğini ve hocanın orada kendi gözüyle nasıl test edebileceğini anlatır. Her adımın neyi kanıtladığı ve neyi kanıtlamadığı açıkça yazılmıştır.

## 0. Hazırlık (sunumdan önce, bir kez)

1. Bilgisayarı prize takın ve Wi-Fi'nin Windows'ta **Özel ağ** olduğunu kontrol edin.
2. **Yönetici PowerShell** açın. Fiziksel yakalama ve lab kabulü için gereklidir, çünkü Npcap yalnız yönetici oturumuna bağdaştırıcı gösterir.
3. Repo klasörüne geçin:

```powershell
cd <AğNöbet repo klasörü>
```

## 0.1 Açılış ve giriş

- Masaüstündeki **AgNobet SOC** kısayolu uygulamayı yönetici olarak açar; Windows UAC onayı ister. Kısayol yoksa paket klasöründe `Agnobet-Professional-SOC.cmd --install-shortcut` ile yeniden oluşturulur.
- Parolalar **yalnız ilk açılışta bir kez** konsolda gösterilir; saklayın. Sonraki açılışlarda aynı parolayla girilir. Parolalar profil klasöründe düz metin değil, tuzlu scrypt özeti olarak tutulur.
- Parola unutulursa: uygulamayı kapatın ve paket klasöründe `Agnobet-Professional-SOC.cmd --reset-password admin` çalıştırın; yeni parola bir kez gösterilir.
- Sunumda hocaya ayrı hesap açmak için: Kullanıcılar → yeni kullanıcı (analist rolü). Hesap kalıcıdır.

## 1. Tek komutla bütün testler (yaklaşık 3 dakika)

Hocanın önünde çalıştırılacak komut:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows-soc-check.ps1
```

Komutun yaptıkları:
- Backend testleri (pytest, yaklaşık 700 test).
- TypeScript tip kontrolü, ESLint ve Vitest (yaklaşık 700 arayüz testi).
- Sonunda bir tablo basar. Hepsi geçerse `ALL CHECKS PASSED` yazar.

Neyi kanıtlar: Kod, kendi test sözleşmesine uyuyor. Testler mock veya loopback kullanır, ağa çıkmaz.

## 2. Gerçek yakalama, gerçek alarm: izole port tarama laboratuvarı (yaklaşık 3 dakika)

Önce AğNöbet uygulamasını kapatın; bu adım 47632 portunu kendisi kullanır. Sonra:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows-soc-check.ps1 -LabOnly
```

Komutun yaptıkları:
- Uygulama API'sini yeni ve boş bir profille açar.
- **Gerçek dumpcap** ile Npcap loopback adaptöründen **gerçek paket yakalar**.
- Bir TCP port taraması yapar. Tarama yalnız loopback'te, 127.77.0.10'dan 127.77.0.20'ye gider; başka hiçbir cihaza ulaşamaz. İzolasyon her oturumdan önce yeniden doğrulanır.
- Beş senaryo çalıştırır:

| Senaryo | Beklenen |
|---|---|
| Orta tarama (60 port) | 1 alarm (orta). İki zaman penceresi tek alarmda birleşir. Bir olay (incident) oluşur. |
| Yüksek tarama (100 port) | 1 alarm (yüksek). Bir olay oluşur. |
| Tek servise bağlantı | 0 alarm |
| Yavaş, seyrek port denemesi | 0 alarm |
| Aynı servise tekrarlı bağlantı | 0 alarm |

- Ayrıca şunları kontrol eder:
  - Yanlış amaçla başlatma girişimleri reddediliyor (409).
  - Her oturumdan sonra dumpcap kapanıyor.
- Sonunda **`LAB ACCEPTANCE: PASS (22/22)`** tablosunu basar. Ayrıntılar `%TEMP%\agnobet-lab-…\results.json` dosyasına yazılır.

Neyi kanıtlar: Yakalama → çözümleme → dedektör → alarm → olay zincirinin gerçek paketlerle uçtan uca çalıştığını. Ayrıca normal trafikte yanlış alarm üretilmediğini.

Neyi kanıtlamaz: Gerçek bir ağdaki saldırganı. Bunun için 4. bölüme bakın.

## 3. Arayüz turu

Uygulamayı masaüstündeki **AgNobet SOC** kısayoluyla açın ve kayıtlı parolanızla girin.

| Sayfa | Gösterilecek |
|---|---|
| Demo Studio → A–C, E, F | Kayıtlı senaryolar, PCAP analiz merkezi, normal trafik karşılaştırması, SOC olay incelemesi, sunum akışı. İnternet gerekmez; kayıtlar bütünlük özetiyle doğrulanır. |
| Yapay Zekâ Laboratuvarı | Model değerlendirmeleri ve etiketli test kanıtları. ML **yalnız araştırma/gölge** modundadır; alarm üretmez. |
| Sensörler | Suricata ve Zeek çevrimdışı motorları. **Lab fikstürünü analiz et** düğmesi iki motoru doğrulanmış PCAP üzerinde çalıştırır. |
| Canlı Ağ İzleme | Fiziksel canlı izleme (4. bölüm), alarmlar ve **gölge gözlemler (alarm değil)** paneli. |

## 4. Gerçek ağda canlı izleme (kullanıcının açık onayıyla)

Bu adımlar her oturumda kullanıcı tarafından yapılır; ürün bunları bilinçli olarak otomatikleştirmez:

1. Canlı Ağ İzleme → ürün ayarı paneli → üç onay → **Etkinleştir**. Bu, cihazda bir kez yapılır.
2. **Bağdaştırıcıları yenile** → Wi-Fi'yi seçin.
3. Sihirbaz → altı beyanı işaretleyin → 5 dakikalık yetki.
4. Onay oluşturun → özeti okuyun → **Gözlemi başlat**.
5. Paket ve bayt sayaçlarının arttığını, "GERÇEK CANLI AĞ" etiketini, protokol dağılımını ve maskeli cihazları gösterin.
6. **Yetkiyi iptal et** → yakalama hemen durur.

İsteğe bağlı canlı tespit gösterimi: Aynı ağdaki **kendi** cihazınızdan bu bilgisayara bir port taraması yapın, örneğin başka bir bilgisayarda `nmap <bu bilgisayarın IP adresi>`. PortScan dedektörü canlı alarm üretir. Bunu yalnız kendi ağınızda ve kendi cihazınızla yapın.

## 4.1 Tablette canlı takip (isteğe bağlı)

1. Bilgisayarda Yönetim → **Tablet ile takip** → **Köprüyü aç**.
2. Tablette **AğNöbet** uygulamasını açın. Adres ve sertifika kodu ilk kurulumda bir kez girilir.
3. Tablette analist hesabıyla girin. Bilgisayarda olan her alarm ve grafik tablette anında görünür.
4. Tablet yalnız izler: yakalama başlatamaz, beyan veremez, ayar değiştiremez.

Köprü yalnız Özel ağda çalışır. Okul ağı Ortak olduğundan sunumda kendi telefonunuzun etkin noktasını kullanın ve Windows'ta o ağı Özel yapın.

## 5. Sorulursa: dürüst sınırlar

- **Canlı alarm:** Yalnız port taraması (T1046) canlı alarm üretir. Diğer 7 dedektör (kaba kuvvet, beacon, DNS anomalisi, veri sızdırma hacmi, flood türleri) trafiği izler ama yalnız **gölge gözlem** yazar. Gerçek etiketli saldırı verisiyle doğrulanmadan alarma açılmaları yanlış alarm üretirdi.
- **ML:** ML modelleri yalnız araştırma amaçlıdır. Ağlar arası testte başarısız olduklarından operasyonel çıkarım kapalıdır.
- **Suricata/Zeek:** Yalnız çevrimdışı PCAP üzerinde çalışır. Canlı motor kapıları (kota, izolasyon, RAM) kapalıdır.
- **Gizlilik:** Paket içeriği, DNS adları, parolalar ve ham PCAP saklanmaz. Uç noktalar HMAC etiketleriyle maskelenir; adaptör kimliği de maskeli tutulur.
- **Demo Studio D (izole canlı lab):** Ham PCAP'i diske yazdığı için BitLocker, disk şifreleme ve izolasyon onayları ister. Bu koşullar sağlanmadıkça kapalı kalır. Gerçek yakalama ve alarm kanıtı için 2. bölümdeki lab kabulü kullanılır; o yol diske paket yazmaz.
