# AğNöbet · Windows hoca demosu son kabulü

**DEMO READY — ACCEPTED WITH DISCLOSED LIMITATIONS**  
**Resmî v1.0 ve production — NO-GO**

5 Aralık 2026 · Windows 11 x64. [Demo ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/Agnobet-Professor-Demo-Windows.zip) · [Hazır açılmış başlatıcı](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/Demo-Windows/Agnobet-Demo.cmd) · [10 dakikalık gösterim rehberi](../DEMO_GUIDE_TR.md)

ZIP SHA-256 `4490a35c704556285b9615d6f91e1a8725baf0f13a5a7a5d10e6ef1cd2bb1e5f`. Arşiv 72.182.546 bayt, 1.000 payload ve bir manifest içerir. ZIP’i bir klasöre çıkarın. **Agnobet-Demo.cmd** dosyasını çift tıklayın, **Demo girişine git** ve **Demo oturumunu aç** seçeneklerini kullanın. Python 3.14.10 x64 runtime pakette, Edge veya Chrome Windows’ta kurulu olmalıdır. Ayrı Python, Node, Docker veya veritabanı kurulumu gerekmez. [Paket ve SHA doğrulaması](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/delivery.json) · [Python dağıtım kaynağı](https://www.python.org/downloads/release/python-31410/)

## Windows açılış ve ekran kabulü

Benzersiz temiz klasöre açılan gerçek ZIP üzerinden Windows başlatıcısı ve gömülü runtime çalıştırıldı. Otomasyonda başlatıcı `--no-browser` seçeneğiyle sunucuyu açtı ve testler bu oturuma aynı hosttaki Chrome ile bağlandı. Bağımsız Windows PC veya VM kurulumu **UNVERIFIED**.

| Ekran / davranış | Gözlenen sonuç |
| --- | --- |
| Landing ve yerel giriş | Sentetik veri uyarısı görünür. Başlatıcının tek kullanımlık anahtarı yerel oturum açtı. Yanlış anahtar, tekrar kullanılan anahtar, yabancı Host/Origin ve anonim veri isteği reddedildi. |
| SOC ve sensörler | 2 örnek sensör, 6 gözlem, 3 tespit ve 1 vaka. İki sensör de çevrim dışı. |
| Analiz ve telemetri | Analiz filtresi 6 gözlemi 3’e indirdi. Arama, boş sonuç ve temizleme çalıştı. |
| Tespitler ve vakalar | Önem filtresi, tespit detayına yönlenme ve INC-01 vaka detayındaki ilişkiler doğrulandı. |
| Kanıt ve zaman çizelgesi | OBS-01 kendi örnek analiz ve sensörüne bağlandı. Altı vaka kaydı UTC sıralı göründü. |
| Yörünge | Altı düğüm ve beş bağlantı doğru göründü. Klavyeyle OBS-01 seçildi ve kanıt ekranına gidildi. |
| Ayarlar, sistem durumu ve TR/EN | Dil değişikliği, vaka işareti, kaynak bilgileri ve kapalı servis durumu gösterildi. |
| Yerel kapanış ve tekrar açma | Güvenli kapat portu kapattı. İkinci eşzamanlı başlatıcı yeni süreç oluşturmadı. Dolu port güvenle reddedildi. Yeni başlangıç yeni giriş istedi. Dil ve vaka işareti diskten geri geldi. |

1920×1080 ve 1366×768 koşularında kritik JS/API hatası ve uygulama sayfasından dış adrese istek görülmedi. Görünüm, AğNöbet’in mevcut SOC stillerini, logosunu ve ekran adlı gezinmesini kullanır. Hafif demo uygulaması kendi loopback API’siyle çalışır. [Tarayıcı kabulü](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/browser-acceptance.json) · [SOC 1920×1080](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/soc-1920.png) · [Yörünge 1366×768](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/orbit-1366.png)

## Veri, düşük bellek ve güvenlik

Fixture sabit tarihli ve tamamı sentetik. Ekranlar **Demo Verisi** etiketi taşıyor. PCAP adları örnek kayıt etiketleridir. Golden PCAP, yeni analiz veya canlı olay olarak sunulmadı. Veri salt okunur. Yalnız dil ve işaretler yerel profile yazılır. Bozulmuş fixture güvenli biçimde reddedildi.

`DEMO_LOW_MEMORY` Windows RAM, commit, CPU ve disk ölçer. 2 GiB RAM, 1 GiB commit ve 512 MiB disk rezervi korunur. Ölçülen tarayıcı tepesine göre 896 MiB açılış bütçesi ve Windows Job Object ile 192 MiB sunucu bellek tavanı kullanıldı. Tarayıcı ayrı bir süreç grubunda ölçüldü. WSL guest bütçesi 0 MiB çünkü bu profil container başlatmıyor. `NORMAL` ürün başlatıcısı ve `FULL_SECURITY_LAB` ayrı yollar olarak duruyor. Laboratuvarın tarihsel 6 GiB kabul koşulu korunuyor.

| Ölçülen kaynak | Gözlem |
| --- | --- |
| Windows boş RAM / commit | Açılışta 3,61 / 5,29 GiB. Tarayıcı örneklerindeki en düşük değerler 3,16 / 4,50 GiB. |
| Sunucu | 45 saniyelik yerel gözlemde 28,61 MiB tepe çalışma kümesi, 0,31 saniye toplam CPU. |
| Chrome | QA süreç ağacında örneklenen en yüksek toplam tepe çalışma kümesi 818,29 MiB. |
| Host CPU ve disk | Örneklenen CPU %10–22. C: sürücüsünde yaklaşık 173 GiB boş alan. Kapanıştan sonra ölçülen demo tercih dosyası 43 bayt. |

Beş kaynak regresyonu geçti. Simüle edilmiş RAM rezervi ihlalinde çalışan sunucu ve port kapandı. Gerçek Windows’a yapay bellek baskısı uygulanmadı. [Kaynak testi](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/resource-runtime.json) · [Bütçe regresyonu](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/budget-final.log)

## Ürün kabulü ve koruma

Paketin `product/` dizininde, daha önce onaylanan checkpoint CLI + 4R Windows RC’nin 951 payload üyesi ve manifesti bayt bazında korundu. Yeni kapsam `deploy/professor-demo/` altındaki demo sunucusu, başlatıcı, Windows ölçüm kodu, sentetik fixture, hafif ekranlar, paketleyici ve hedefli testlerden oluşuyor. Yeni deneysel motor modülü dahil edilmedi. Analiz filtresinin erişilebilir etiketi ve başlangıçtaki geçici Windows CPU sayaç örnekleri düzeltildi. **Demo için açık P0 hata sayısı 0.**

Docker ext4 veri mount’u yeniden `noquota` gösterdi. Suricata, Zeek, Golden ve gerçek motorlu SOC E2E **BLOCKED**. Önceki izole PostgreSQL/Redis kabulü geçerli. Demo PostgreSQL/Redis’e bağlanmadı ve yeni Docker kaynağı oluşturmadı. Canlı bakım, tam lab, bağımsız Windows ve yayın/rollback kapıları açık. [Platform gözlemi](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/platform.json) · [Önceki Windows RC kabulü](V1_WINDOWS_FINAL_RC_ACCEPTANCE.md)

Git HEAD/index ve mevcut 1.084 çalışma dosyası doğrulandı. RC2 ve son Windows RC ZIP, Golden PCAP, sekiz model ve iki şifreli yedek korundu. 25 container, 24 ağ ve 48 volume karşılaştırıldı. Önceki container ve volume kayıtları eşleşti. Tek fark boş varsayılan Docker bridge kimliğiydi ve `INVENTORY_DELTA_UNRESOLVED` açık kaldı. AFET360 ve diğer proje kaynaklarına müdahale edilmedi. [Son koruma karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/professor-demo-839665fe31/delivery.json)
