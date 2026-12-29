# AğNöbet 2.0.0-rc.5 · Başlangıç Rehberi

Bu bir sürüm adayıdır; üretimde kullanmayın. Paketin içindeki kısa kılavuz: [Windows kullanım kılavuzu](../WINDOWS_KULLANIM_TR_EN.md).

## 1. Açma

**Masaüstü simgesi kuruluysa** `AğNöbet 2.0` simgesine çift tıklayın ve Windows'un yönetici sorusuna evet deyin. Birkaç saniye sonra tarayıcı açılır. Açılmazsa: `http://127.0.0.1:47631/login`

**Simge yoksa** ZIP'i kalıcı bir klasöre çıkarın, o klasörde PowerShell açıp bir kez şunu çalıştırın:

```powershell
.\Agnobet-Professional-SOC.cmd --install-shortcut
```

Simge kendi profilini kullanır: `%LOCALAPPDATA%\AgNobet\AgNobet-2.0`. Klasör ilk açılışta oluşur; önceki sürümlerin hesapları ve kayıtları kullanılmaz.

## 2. Giriş

İlk açılışta siyah pencerede `admin` ve `analyst` parolaları **bir kez** yazılır. Hemen güvenli bir yere kaydedin.

Kullanıcı adı `admin`. Yalnız izleyecek kişi için `analyst`.

İlk girişte dört adımlık tanıtım açılır. İzleme başlatmaz; "Sonra" ile geçebilir, **Ayarlar → Tanıtım ve hazırlık** ile yeniden açabilirsiniz.

**Parolayı unuttuysanız** uygulamayı kapatın ve paket klasöründe şunu çalıştırın; yeni parola ekrana yazılır:

```powershell
.\Agnobet-Professional-SOC.cmd --profile "$env:LOCALAPPDATA\AgNobet\AgNobet-2.0" --reset-password admin
```

## 3. İlk bakış

| Sayfa | Ne gösterir |
|---|---|
| Komuta Merkezi | Genel durum, trafik, cihazlar, son oturum |
| Ağ İzleme → Canlı trafik | Ayrıntılı trafik, dedektör sağlığı, laboratuvar |
| Tehditler, Olaylar | Alarmlar ve incelemeler |

Açılışta "İzleme kapalı" yazması normaldir. AğNöbet kendiliğinden ağ dinlemez.

- **—** : o anda ölçüm yok. **Bilinmiyor**: sunucuya ulaşılamıyor. İkisi de sıfır demek değildir.
- **İlk pencere bekleniyor**: dedektör kayıt topluyor, henüz karar vermedi.
- **İzole laboratuvar**: bilgisayarın içindeki test trafiği, gerçek ağ değil.

## 4. Güvenli deneme

Canlı trafik → Laboratuvar → Senaryolar → **Normal trafik** satırındaki **Çalıştır**. Yaklaşık yarım dakika sürer ve ağa paket çıkmaz. **Durdur** ile kesebilirsiniz; önce "Durduruluyor…", sunucu doğrulayınca "Durduruldu" yazar.

Diğer satırlar ve **Tümünü çalıştır**, bilgisayarın içinde saldırı benzeri trafik üretir. İlk denemede kullanmayın.

**Fiziksel canlı izleme** ayarını yalnız size ait veya yazılı izniniz olan bir ağda açın.

## 5. Tablet bağlantısı (isteğe bağlı)

Adımlar: [Windows kullanım kılavuzu, "Tablet bağlantısı"](../WINDOWS_KULLANIM_TR_EN.md). Tablet bir kez kodla eklenir, sonra simgesine basınca açılır ve işlem de yapabilir. İkisinde de Tailscale gerekir.

## 6. Kapatma

Canlı trafik sayfasının en altında **Gelişmiş araçlar** bölümünü açın ve **Windows adayını kapat** düğmesine basın. Yönetici hesabı gerekir.

Diğer yol: açık kalan siyah pencerede **Ctrl+C**. Pencere onay sorarsa evet deyin.

Yalnız tarayıcıyı kapatmak uygulamayı durdurmaz.

## Sorun olursa

| Belirti | Yapılacak |
|---|---|
| "Insufficient Windows RAM" | Büyük programları kapatıp yeniden açın. Rahat kullanım için 6 GiB boş RAM önerilir |
| Uygulama zaten açık veya port dolu | Açık kalan AğNöbet penceresini kapatın |
| Npcap veya yetki uyarısı | Uygulamayı masaüstü simgesinden açın ve yönetici sorusuna evet deyin |
| "Sunucu bağlantısı kesildi" | Siyah pencere kapanmış olabilir; 1. adımı yineleyin |
