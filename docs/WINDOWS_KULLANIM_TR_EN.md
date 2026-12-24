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
| Komuta Merkezi | Genel durum, trafik, öncelikli uyarılar |
| Ağ İzleme → Canlı trafik | Ayrıntılı trafik, dedektör sağlığı, izleme oturumu |
| Tehditler, Olaylar | Sinyaller, 13 sınıfın kapsamı, incelemeler |
| AI Analisti | Araştırma sonuçları ve canlı modelin neden olmadığı |

"İzleme kapalı" yazması normaldir. AğNöbet kendiliğinden ağ dinlemez. **—** o anda ölçüm olmadığını, **Bilinmiyor** sunucuya ulaşılamadığını söyler; ikisi de sıfır demek değildir.

**Yalnız size ait veya yazılı izniniz olan bir ağı izleyin.** Uygulama trafiği engellemez, paket içeriği saklamaz ve veriyi dışarı göndermez.

## Tablet ile takip (isteğe bağlı)

Tablet, bilgisayardaki sayfaların aynısını gösterir. **Yalnız izler:** izleme başlatamaz, ayar değiştiremez.

1. `AgNobet-Tablet-v2.0.0-rc.5.apk` dosyasını tablete kurun (Android 10 veya üstü). Eski AğNöbet uygulaması varsa üzerine güncellenir.
2. Bilgisayarda yönetici olarak **Ayarlar → Tablet ile takip → Köprüyü aç**. Güvenlik duvarı sorarsa yalnız **Özel ağlar** için izin verin.
3. Tablette ekrandaki **adresi** ve **sertifika kodunu** girin.
4. Bilgisayarda **Eşleştirme kodu oluştur** deyin, 8 haneli kodu tablette yazın. Sonra `analyst` hesabıyla girin; Komuta Merkezi açılır.

İki cihaz aynı ağda olmalı ve Windows bu ağı **Özel** saymalıdır. Köprü her açılışta kapalı gelir.

## Kapatma ve güncelleme

- Canlı trafik sayfasının sonundaki **Gelişmiş araçlar → Windows adayını kapat** veya açık pencerede **Ctrl+C**. Yalnız tarayıcıyı kapatmak uygulamayı durdurmaz.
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

**Tablet (optional, view only):** install `AgNobet-Tablet-v2.0.0-rc.5.apk` on the tablet (Android 10 or later). On the PC open **Settings → Tablet viewer** as administrator and turn the bridge on. Type the address, the certificate code and then the 8-digit pairing code on the tablet, and sign in as `analyst`. Both devices must be on the same network, which Windows must mark as **Private**. The bridge is off at every start.

**Stop:** **Advanced tools → Close Windows candidate** at the end of the live traffic page, or **Ctrl+C** in the window. Closing the browser does not stop it.

**Update or go back:** extract each version to its own folder and keep the old one. Any version can open the same profile.

Monitor only a network that you own or have written permission for. AgNobet blocks nothing, stores no packet contents and sends nothing out.

**Licences:** AgNobet is under the MIT licence. Third-party components and their licence texts are in `app\web\node_modules\THIRD_PARTY_NOTICES.txt`. The two research models were trained on UNSW-NB15, which is free for academic research; commercial use needs its authors' agreement.
