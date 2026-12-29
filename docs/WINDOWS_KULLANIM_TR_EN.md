# AğNöbet · Windows kullanım kılavuzu

Bu bir sürüm adayıdır, üretim sürümü değildir. Paket dijital olarak imzalanmamıştır. Docker gerekmez.

## Gerekenler

- Windows 11, 64 bit; açılış için en az yaklaşık 3,5 GB, rahat kullanım için 6 GB boş bellek.
- Yalnız canlı izleme için [Npcap](https://npcap.com/) ve [Wireshark](https://www.wireshark.org/). Bu programlar pakette yoktur. Kurulu değillerse uygulamanın geri kalanı çalışır.

## Açma

1. ZIP dosyasını kalıcı bir klasöre çıkarın.
2. `Agnobet-Professional-SOC.cmd` dosyasına çift tıklayın. Tarayıcı kendiliğinden açılır; açılmazsa `http://127.0.0.1:47631/login` adresine gidin.
3. İlk açılışta pencerede `admin` ve `analyst` parolaları **bir kez** yazılır. Hemen güvenli bir yere kaydedin.

Canlı izleme yönetici izni ister: dosyaya sağ tıklayıp **Yönetici olarak çalıştır** deyin.

**Masaüstü kısayolu:** klasörde bir PowerShell penceresi açıp şunu çalıştırın:

```powershell
.\Agnobet-Professional-SOC.cmd --install-shortcut
```

`AğNöbet 2.0` kısayolu her açılışta Windows'un yönetici onayını ister. Kısayol kendi profilini kullanır; önceki sürümlerin verisine dokunmaz. Uygulama açıkken ikinci çift tık yalnız sayfayı gösterir. Önceki kısayolu geri koymak için `--restore-shortcut` kullanın.

**Parolayı unuttuysanız:** uygulamayı kapatın ve aynı `--profile` seçeneğiyle `--reset-password admin` çalıştırın.

## İlk bakış

| Sayfa | Ne gösterir |
|---|---|
| İzleme | Uygulama burada açılır. Büyük düğme izlemeyi başlatır ve durdurur. Altında trafik, uyarılar, son hareketler, görülen cihazlar ve yapay zekâ durumu |
| İzleme → Trafiği incele | Ayrıntılı trafik, hangi kontrollerin çalıştığı |
| Cihazlar | Bu bilgisayarın gördüğü cihazlar, harita ve cihaz hafızası. Ağdaki bütün cihazlar değildir |
| Tehditler | Uyarılar: ne oldu, neden önemli, ne yapabilirsiniz |
| Durum ve kayıtlar | Genel durum, ağ kayıtları, yörünge haritası, kayıt özeti |
| Ölçüm ve analiz | Veri kaynakları, yapay zekâ, model denemeleri |
| Yönetim | Kullanıcılar, işlem kayıtları, tablet bağlantısı. Yalnız yönetici görür |
| Diğer | Güvenli deneme, kayıtlı gösterim, tanıtım, dil, animasyon, çıkış ve kapatma. Dar pencerede önceki üç satır da buradadır |

"İzleme kapalı" yazması normaldir. "Yetki gerekiyor" ise gerçek ağı izleme ayarının henüz açılmadığını söyler; düğmeye basınca adımlar gelir. AğNöbet kendiliğinden ağ dinlemez. **—** o anda ölçüm olmadığını, **Bilinmiyor** sunucuya ulaşılamadığını söyler; ikisi de sıfır demek değildir.

**Yalnız size ait veya yazılı izniniz olan bir ağı izleyin.** Uygulama trafiği engellemez, paket içeriği saklamaz ve veriyi dışarı göndermez. Tablet eklerseniz sayfalar tabletinize kendi Tailscale ağınız üzerinden, şifreli gider.

## Cihazlar

- Liste ve harita yalnız bu bilgisayarın gördüklerinden oluşur; tarama yapılmaz. Bağlı cihaz sayısı ancak modemden alınan güncel ve tam listeyle bilinir.
- Haritadaki çizgi, bu bilgisayarla o cihaz arasında trafik görüldüğünü anlatır. Cihazların birbirine nasıl bağlandığı bilinmez, bu yüzden çizilmez.
- **Cihaz hafızasını** açarsanız adlar, notlar ve ilk görülme zamanı bu bilgisayarda saklanır ve yeni cihaz haber verilir. Yazdığınız ad ve tür otomatik tahminle değiştirilmez. Her ağın cihazları ayrı tutulur.

## Kayıt üzerinde model deneme (isteğe bağlı)

**Ölçüm ve analiz → Model denemeleri → Kayıt üzerinde dene.** Hazır bir kaydı ve eğitilmiş bir modeli seçip **Analizi başlat**'a basın. Birkaç saniye sonra modelin puanı, işaretlediği bölümler ve sekiz kuralın aynı kayıttaki uyarıları yan yana görünür.

- Deneme yalnız bilgisayarda başlatılır. Canlı izlemeyi, uyarıları ve sayaçları değiştirmez; çıkış yapınca sonucu silinir.
- Puan, trafiğin olağandan ne kadar uzak olduğunu, LightGBM'de ise öğrendiği zararlı yazılım trafiğine ne kadar benzediğini gösterir; saldırı olasılığı değildir. Bu modellerin hiçbiri uyarı üretmez.
- Model ve kayıt dosyaları bu pakette yoktur. Hazır değillerse sayfa, proje klasöründe bir kez çalıştırılacak komutu gösterir.

## Üç modeli birlikte izleme (isteğe bağlı)

**Ölçüm ve analiz → Yapay zekâ → Kayıtlı analiz.** Bir kayıt seçip oynatın, sonra **Üçü birlikte** deyin. Isolation Forest, LightGBM ve Autoencoder aynı zaman ekseninde, her biri kendi ölçeği ve eşiğiyle görünür. Trafik hazır kayıttır, şu anki ağınız değildir.

## Deneysel canlı analiz (isteğe bağlı)

**Ölçüm ve analiz → Yapay zekâ → Deneysel canlı analiz.** Bu bilgisayarın o anki trafiğini 10 saniyelik ölçümlerle gösterir. Yalnız yönetici, yalnız bilgisayarda açabilir; önce izleme başlatılmalıdır.

- 15 veya 30 dakika seçilir. Süre dolunca, izleme veya oturum bitince ve ağ değişince kendiliğinden kapanır; değerler silinir, dosyaya yazılmaz.
- Isolation Forest, LightGBM ve Autoencoder aynı anda puan verir. İlk puan yaklaşık iki dakikada gelir. Bu bir denemedir: **üç model de kabul edilmiş değildir ve ağınızı tanımaz**, olağan trafikte de eşiği geçebilir. Eşiğin geçilmesi saldırı olduğu anlamına gelmez.
- Sayfa ölçülen trafik özelliklerini, modellerin birbirleriyle ve sekiz kuralla karşılaştırmasını gösterir. **Kısa doğrulama** puan sayısını, gecikmeyi, belleği, işlemciyi ve paket kaybını denetler.
- Yakalamada kaybolan paket sayısı, izleme kendi süresiyle bitince gelir. İzlemeyi elle durdurursanız ölçülemez.
- **İzin 7 Ocak 2027 23.59'da kendiliğinden biter.** Sonra yalnız trafik ölçülür. Model dosyaları bu pakette yoktur; bilgisayarda hazır değillerse kartlar bunu yazar.
- Uyarıları her durumda yalnız sekiz kural üretir. **Durdur** gösterimi kapatır, izleme sürer.

## Canlı araştırma gösterimi (isteğe bağlı)

**Ölçüm ve analiz → Yapay zekâ → Doğrulama durumu → Araştırma gösterimi.** Kabul edilmemiş tek bir modelin canlı puanını sınırlı süreyle gösterir. Bilgisayara böyle bir model hazırlanmadıysa bölüm kapalıdır ve nedenini yazar.

- On bir koşulun hepsi tamamsa süreyi seçip kutuyu işaretleyin ve açın. Yalnız yönetici, yalnız bilgisayarda açabilir. Açmak izlemeyi başlatmaz.
- "Araştırma modu · Alarm değildir" bandı sayfada kalır. **Durdur** gösterimi kapatır, izleme sürer.
- Süre dolunca, çıkış yapınca ve uygulama yeniden açılınca kapalıdır. Puan uyarıları değiştirmez ve saldırı olasılığı değildir.

## Tablet bağlantısı (isteğe bağlı)

Tablet, bilgisayardaki sayfaların aynısını kendi uygulamasında tam ekran gösterir ve işlem de yapabilir. Bir kez eklenir; sonra simgesine basmak yeterlidir, parola sorulmaz. Bilgisayar kapalıysa bekler, AğNöbet açılınca kendiliğinden bağlanır.

**Bir kez yapılacaklar:**

1. Bilgisayara ve tablete [Tailscale](https://tailscale.com/download) kurun, ikisinde de **aynı hesapla** girin.
2. Bilgisayarda saatin yanındaki Tailscale simgesinden **Preferences → Run unattended**'ı seçin. Tablette Android'in VPN ayarlarından Tailscale için **Her zaman açık VPN**'i açın.
3. `AgNobet-Tablet-v2.0.0-rc.15.apk` dosyasını tablete kurun (Android 10 veya üstü). Eski AğNöbet uygulaması varsa üzerine güncellenir.
4. Bilgisayarda yönetici olarak **Yönetim → Tablet bağlantısı → Tablet ekle**. Windows Güvenlik Duvarı sorarsa izin verin.
5. Tablette AğNöbet'i açın, ekrandaki 16 rakamı yazıp **Bağlan**'a basın.

**Bilmeniz gerekenler:**

- Tablet, onu ekleyen yönetici adına işlem yapar. Tableti açabilen herkes bunu yapabilir; **ekran kilidi kullanın**. Tablet kaybolursa aynı sayfadan **Bağlantıyı kaldır** deyin.
- Kullanıcılar, tablet ekleme ve kaldırma, dosya yükleme ve AğNöbet'i kapatma yalnız bilgisayardadır.
- Tablet eklenmediyse AğNöbet dışarıdan hiçbir bağlantı kabul etmez. Eklendiyse yalnız Tailscale adresini dinler ve yalnız sizin Tailscale hesabınızdaki cihazlara cevap verir; Wi-Fi ağınıza açılmaz.
- 90 gün kullanılmayan tablet yeniden eklenir. Tailscale de cihazlardan yaklaşık altı ayda bir yeniden giriş ister.
- Tablette aynı anda tek VPN çalışır.

## Kapatma ve güncelleme

- **Bellek azalırsa** uygulama kapanmaz. Önce sayfaların üstünde "Kaynak tasarrufu açık" yazar: grafikler daha seyrek yenilenir, süsleme animasyonları durur. Boş bellek 2 GB'ın altına inerse deneysel modeller kapanır, yeni ağır analiz başlamaz; izleme, sekiz kural ve uyarılar sürer. Boş bellek 10 saniye 1 GB'ın altında kalırsa uygulama kayıtlarını koruyup kendini kapatır ve nedenini penceresine yazar.
- Yönetici olarak **Diğer → AğNöbet'i kapat** veya açık pencerede **Ctrl+C**. Yalnız tarayıcıyı kapatmak uygulamayı durdurmaz; uygulamayı kapatmak da tarayıcınızı kapatmaz.
- Yeni sürümü ayrı bir klasöre çıkarın ve kısayolu oradan yeniden kurun. Önceki klasörü silmeyin; geri dönmek için onun `Agnobet-Professional-SOC.cmd` dosyasını aynı profille açmak yeterlidir.

## Lisanslar

AğNöbet MIT lisanslıdır. Pakete giren üçüncü taraf bileşenler ve lisans metinleri `app\web\node_modules\THIRD_PARTY_NOTICES.txt` dosyasındadır. AI laboratuvarındaki iki araştırma modeli UNSW-NB15 verisiyle eğitildi; bu veri akademik araştırma için serbesttir, ticari kullanım yazarların iznini gerektirir.

---

# AgNobet · Windows guide

This is a release candidate, not a production release. The package is not digitally signed. Docker is not needed.

**Needs:** Windows 11, 64-bit; about 3.5 GB of free memory to start, 6 GB for comfortable use. Live monitoring also needs [Npcap](https://npcap.com/) and [Wireshark](https://www.wireshark.org/), which are not included. Everything else works without them.

**Start:** extract the ZIP to a permanent folder and double-click `Agnobet-Professional-SOC.cmd`. The browser opens by itself, or go to `http://127.0.0.1:47631/login`. The first start shows the `admin` and `analyst` passwords **once**; save them. For live monitoring, right-click the file and choose **Run as administrator**.

**Desktop shortcut:** run `.\Agnobet-Professional-SOC.cmd --install-shortcut` in the extracted folder. `--restore-shortcut` puts the previous one back.

**Forgotten password:** close the application and run it with the same `--profile` option and `--reset-password admin`.

**Tablet (optional):** the tablet shows the same pages in its own app and can act as well. It is added once; after that, tapping the icon is enough. Install [Tailscale](https://tailscale.com/download) on the PC and on the tablet and sign in to the **same account** on both; on the PC choose **Preferences → Run unattended**, on the tablet turn on **Always-on VPN**. Install `AgNobet-Tablet-v2.0.0-rc.15.apk` (Android 10 or later). On the PC open **Administration → Tablet connection → Add a tablet** as administrator and type the 16 digits on the tablet. The tablet acts for the administrator who added it, so use a screen lock; **Remove the connection** on the same page cuts it off. Users, adding tablets, uploading files and closing AğNöbet stay on the PC. Without a tablet AgNobet accepts no connection from outside; with one it listens on the Tailscale address only and answers only devices of your own Tailscale account.

**First look:** the application opens on **Monitoring**, with one button to start or stop. Under the button it answers what the traffic is, whether something waits for you, what happened last, which devices were seen and what the AI does. **Devices** shows what this computer has seen, not the whole network, as a list or a map; a line means traffic with this computer, never a link between two devices. The device memory, if you turn it on, keeps your names and notes for each network on this PC. **Threats** explains each alert. The bar also has **Status and records**, **Analysis** and, for the administrator, **Administration**; their pages are tabs under the bar. The remaining pages, the language and closing are under **More**, which also lists these three in a narrow window.

**Try a model on a recording (optional):** **Analysis → Model trials → Try on a recording**, then **Start the analysis**. The model's score is shown beside what the eight rules say about the same recording. The trial runs on the PC only and changes nothing in live monitoring; a score is a distance from the usual or, for LightGBM, a likeness to the malware it was trained on; it is not the probability of an attack. The model and recording files are not in this package; if they are missing, the page shows the command that prepares them in the project folder.

**Three models together (optional):** **Analysis → AI → Recorded analysis**: play a recording and choose **All three**. Isolation Forest, LightGBM and Autoencoder share one time axis, each with its own scale and threshold. The traffic is a stored recording, not your network now.

**Experimental live analysis (optional):** **Analysis → AI → Experimental live analysis** measures the current traffic of this computer in ten-second steps, for 15 or 30 minutes. Only the administrator at the PC can open it, and monitoring has to be running. It closes by itself when the time, monitoring or the sign-in ends or the network changes; its values are deleted and never written to a file. Isolation Forest, LightGBM and Autoencoder give scores side by side; the first comes after about two minutes. This is an experiment: **the three models are not accepted and do not know your network**, so ordinary traffic may pass a threshold too, and passing it does not mean an attack. The page shows the measured features of the traffic, compares the models with each other and with the eight rules, and its **Short check** looks at the number of scores, delay, memory, processor and lost packets. The packets lost by the capture are known when monitoring ends with its own time, not when you stop it by hand. **The permission ends by itself on 7 January 2027 at 23:59**; after that only the traffic is measured. The model files are not in this package; if they were not prepared on this PC, the cards say so. Alerts always come from the eight rules alone.

**Live research display (optional):** **Analysis → AI → Validation state → Research display** shows the live score of one model that is not accepted, for a limited time. It opens only when all eleven conditions are met, and only for the administrator at the PC. The band "Research mode · Not an alarm" stays on the page; **Stop** ends the display and monitoring goes on. It is closed after its time, after signing out and after a restart. If no such model was prepared on this PC, the section says why it is closed.

**If memory runs low** the application stays open. First the pages say "Resource saving is on": charts refresh less often and decorative animation rests. Below 2 GB of free memory the experimental models end and no new heavy analysis starts; monitoring, the eight rules and the alerts go on. If less than 1 GB is free for 10 seconds, it closes itself safely and names the reason in its window.

**Close:** **More → Close AğNöbet** as administrator, or **Ctrl+C** in the window. Closing the browser does not stop it, and closing it leaves your browser open.

**Update or go back:** extract each version to its own folder and keep the old one. Any version can open the same profile.

Monitor only a network that you own or have written permission for. AgNobet blocks nothing, stores no packet contents and sends nothing out; a tablet that you add gets its pages encrypted over your own Tailscale network.

**Licences:** AgNobet is under the MIT licence. Third-party components and their licence texts are in `app\web\node_modules\THIRD_PARTY_NOTICES.txt`. The two research models were trained on UNSW-NB15, which is free for academic research; commercial use needs its authors' agreement.
