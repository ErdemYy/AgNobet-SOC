# AğNöbet · 10 dakikalık hoca demosu

## Başlamadan önce

ZIP’in tamamını Windows 11 x64 bilgisayarda yazılabilir bir klasöre çıkarın. Varsayılan tarayıcı olarak Edge veya Chrome kurulu olsun. Demo için yönetici yetkisi, ayrı Python kurulumu, Docker, PostgreSQL, Redis ve internet bağlantısı gerekmez.

1. Çıkardığınız klasörde **Agnobet-Demo.cmd** dosyasını çift tıklayın. Başlatıcı Windows RAM, commit, CPU ve disk boşluğunu ölçer.
2. Varsayılan tarayıcıda **Demo girişine git**, ardından **Demo oturumunu aç** seçin. Başlatıcı bu Windows oturumu için tek kullanımlık bir anahtar oluşturur. Ürün şifresi veya servis kimlik bilgisi girmeyin.
3. Sunum sonunda sağ üstteki **Güvenli kapat** düğmesini kullanın. Aynı başlatıcıyı tekrar açarak dili ve işaretli vakayı kontrol edebilirsiniz. Demo penceresi açılmazsa başlatıcı penceresindeki Türkçe hata mesajını okuyun.

## Ekran sırası

| Dakika | Ekran ve eylem | Söylenebilecek kısa açıklama |
| --- | --- | --- |
| 0–1 | Açılış ve yerel demo girişi | “Bu kurulum yalnız bu bilgisayarda dinliyor. Gösterimde sabit tarihli, sentetik kayıtlar var.” |
| 1–2 | **SOC Genel Bakış**, ardından **Sensörler** | “İki örnek sensör ve altı gözlem var. Canlı sensör sayısı sıfır. Örnek kayıtlar sensörlerin bugün çalıştığını göstermiyor.” |
| 2–4 | **Analiz · Telemetri**. `ANA-01` filtresini seçin ve `OBS-01` kaydını açın. | “Gözlemde analiz kimliği, sensör, zaman, protokol ve adresler birlikte taşınıyor. Bu profilde PCAP yüklenmiyor ve motorlar başlatılmıyor.” |
| 4–5 | **Tespitler**. Önem düzeyini **Orta** yapın ve `DET-01` kaydını açın. | “Tespit, ilgili gözlemlere bağlantı verir. Bir tespit tek başına bir güvenlik olayının doğrulanması değildir.” |
| 5–7 | **Vakalar → INC-01**. Bir tespiti ve bir kanıtı açın. | “Vaka, iki örnek tespiti ve üç ilişkili gözlemi bir araya getiriyor. Kanıttan kaynağa geri gidebiliyorum.” |
| 7–8 | Vaka sayfasından **Zaman çizelgesi** ve **Yörüngeye aç**. Yörünge’de `DET-01` veya `OBS-01` düğümünü seçin. | “Bu görünüm aynı vaka, tespit ve kanıt kimliklerinin zaman sırasını ve bağlantılarını gösteriyor.” |
| 8–9 | **Sistem Durumu**. İsterseniz **EN** düğmesiyle dili değiştirin. | “Ürün mimarisinde Suricata ve Zeek çıktıları normalleştirilir, Redis üzerinden PostgreSQL’e taşınır ve SOC arayüzüne sunulur. Bu hafif demo ayrı bir yerel sunucuda doğrulanmış sentetik dosyayı okuyor. Canlı zincir ve motor çalışmıyor.” |
| 9–10 | `INC-01` kaydını işaretleyin, **Güvenli kapat** seçin. Tekrar açıp **Ayarlar** içinde işareti gösterin. | “Gösterim verileri salt okunur. Dil ve işaretler yerel Windows profilinde saklanıyor. Her yeni açılış yeni bir demo oturumu gerektiriyor.” |

Gerçek motor kabulü için izole depolamada doğrulanmış hard kota gerekir. Golden PCAP sayıları geçmiş ürün değerlendirmesine aittir. Bu demodaki altı gözlem ve diğer örnek kayıtlar ayrı bir sentetik veri kümesidir.
