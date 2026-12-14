# AğNöbet · Saldırı tespitini doğrulama (hocaya gösterim)

Bu belge iki yolu anlatır:

1. **Saldırı Test Laboratuvarı.** Uygulamanın içindedir, düğmeyle çalışır ve sonuçları tekrarlanabilir. Hocaya gösterim için önerilen yol budur.
2. **Gerçek ağ testi.** Komutları siz, kendi ağınızda (ev Wi-Fi'nız veya kendi telefonunuzun etkin noktası) ve kendi ikinci cihazınızdan çalıştırırsınız.

Hiçbir adımda Windows güvenlik duvarını, ağ profilini, Npcap'i veya başka bir sistem ayarını değiştirmeniz gerekmez. Npcap paketleri güvenlik duvarından önce görür.

---

## 1. Saldırı Test Laboratuvarı (uygulama içi)

**Canlı Ağ İzleme** sayfası → **Saldırı Test Laboratuvarı** kartı (yönetici hesabıyla).

- **Tümünü çalıştır (~6 dk)**: 9 senaryoyu sırayla çalıştırır. Her senaryo kendi lab oturumunu açar, gerçek paketleri üretir, yakalamayı durdurur ve sonucu tabloya yazar.
- **Çalıştır**: tek bir senaryoyu çalıştırır.
- **Raporu indir (.md)**: senaryo, beklenen tespit, sonuç, tespit süresi ve yakalanan paket sayısıyla doğrulama raporu.

Trafik yalnız `127.77.0.0/24` loopback lab adresleri arasında üretilir. Her çalıştırmadan önce uygulama, Windows yönlendirme tablosundan bu ağın yalnız loopback arayüzüne gittiğini doğrular. Doğrulanamazsa tek paket bile gönderilmez. Paketler gerçek Npcap yakalamasıyla alınır ve canlı ağda çalışan dedektörlerle değerlendirilir. Tespit edilen her saldırı Canlı IDS uyarılarında "lab" kaynağıyla da görünür.

| Senaryo | Ne yapar | Beklenen dedektör |
|---|---|---|
| Normal trafik | Web istekleri, DNS, küçük dosya | **hiç alarm yok** (yanlış alarm kontrolü) |
| Port tarama | 150 port, saniyede 50 deneme | Port tarama |
| SSH parola deneme | SSH portuna 30 oturum denemesi | Kimlik doğrulama kötüye kullanımı |
| DNS tünelleme / DGA | 40 uzun rastgele etiketli sorgu, NXDOMAIN | DNS anomalisi |
| Beacon (C2) | Her 10,5 sn'de bir bağlantı (~90 sn) | Beacon / C2 |
| Veri sızdırma | 24 MiB tek yönlü yükleme | Dışa veri yükleme |
| SYN flood | Saniyede 300 yeni bağlantı, 15 sn | Tek kaynak flood (DoS) |
| UDP flood | 30 sn ısınma + saniyede ~8.000 UDP, 22 sn | UDP/ICMP flood |
| Dağıtık DDoS | 40 farklı kaynaktan aynı hedefe UDP+SYN | Dağıtık flood (DDoS) |

**Bu bilgisayarda ölçülen sonuç (2026-12-14):** 8/8 saldırı tespit edildi, normal trafikte 0 yanlış alarm. UDP flood üç kez çalıştırıldı ve üçünde de tespit edildi.

**Tespit süresi**, saldırı trafiğinin başladığı andan sinyali üreten pencerenin kapandığı ana kadar ölçülür.
- 10 sn pencereler (port tarama, flood, DDoS): birkaç saniye ile 15 sn arası.
- 60 sn pencereler (SSH, DNS, veri sızdırma): pencerenin bitişine kadar.
- Beacon: en az 8 periyodik bağlantı gerekir, yani ~85 sn.
- UDP flood: 30 sn konuşma geçmişi gerekir, yani ~45 sn.

**Bilinen sınır:** canlı yakalama bu bilgisayarda saniyede ~5.700 paket işleyebiliyor. UDP flood dedektörünün alt eşiği saniyede 5.000 paket, yani yakalama kapasitesine yakın. Daha yoğun bir flood'da paketlerin bir kısmı işlenmeden düşer. Saldırı yine görünür, ama ölçülen hız gerçek hızdan düşük olur.

---

## 2. Gerçek ağ testi (komutları siz çalıştırırsınız)

**Kural:** Yalnız kendi ağınızda ve kendi cihazlarınızla yapın. Başkasının ağında veya cihazında bu komutları çalıştırmayın. Hızlar düşük ve süreler kısa tutuldu.

### Hazırlık

1. AğNöbet'te **Canlı Ağ İzleme** → Wi-Fi bağdaştırıcısını seçin → onay kutusunu işaretleyin → **Ağı onayla ve izlemeyi başlat**. Oturum en çok 30 dakika sürer.
2. Bu bilgisayarın IP adresini öğrenin. PowerShell'de `ipconfig` çalıştırın ve Wi-Fi'nin "IPv4 Address" satırına bakın. Aşağıda bu adres `PC_IP` diye geçer.
3. İkinci cihaz: aynı ağa bağlı bir dizüstü bilgisayar (Linux/macOS veya WSL; `nmap` ve `hping3` kurulu).

### Port tarama (ikinci cihazdan)

```bash
nmap -Pn -T4 -p 1-300 PC_IP
```

Beklenen: **Port tarama** uyarısı, birkaç saniye içinde.

### SSH parola deneme (ikinci cihazdan)

```bash
for i in $(seq 1 30); do nc -z -w1 PC_IP 22; sleep 0.3; done
```

Beklenen: **Kimlik doğrulama kötüye kullanımı** (bağlantı oranı) uyarısı, en geç 60 sn içinde. Giriş sonucu şifreli olduğu için görülemez. Uyarı da bunu "doğrulanmış kaba kuvvet değildir" diye açıkça yazar.

### SYN flood, tek kaynak (ikinci cihazdan, ~500 paket/sn, 60 sn)

```bash
sudo hping3 -S -p 80 -i u2000 -c 30000 PC_IP
```

Beklenen: **Tek kaynak flood (DoS)** uyarısı, en geç 10 sn içinde.

### Dağıtık DDoS (ikinci cihazdan, rastgele kaynak adresleri, ~1.000 paket/sn, 30 sn)

```bash
sudo hping3 -S -p 80 --rand-source -i u1000 -c 30000 PC_IP
```

Beklenen: **Dağıtık flood (DDoS)** uyarısı (en az 20 görünen kaynak gerekir). Not: bazı modemler veya erişim noktaları sahte kaynak adresli paketleri düşürür. O durumda paketler bilgisayara ulaşmaz ve uyarı çıkmaz. Bu, dedektörün değil, ağın davranışıdır. Lab senaryosu bu durumda da tekrarlanabilir kanıt verir.

### DNS / DGA benzeri sorgular (bu bilgisayarda, PowerShell)

```powershell
1..20 | ForEach-Object { Resolve-DnsName ("{0}.example.invalid" -f [guid]::NewGuid().ToString('N')) -ErrorAction SilentlyContinue | Out-Null }
```

Beklenen: **DNS anomalisi** (NXDOMAIN patlaması), en geç 60 sn içinde. Gerçek ağda DNS adları ekranlara ve kayıtlara yazılmaz; yalnız oturuma özel etiketi görünür.

### Beacon / periyodik bağlantı (bu bilgisayarda, ~2 dk)

```powershell
1..9 | ForEach-Object { $c = [Net.Sockets.TcpClient]::new(); [void]$c.ConnectAsync('IKINCI_CIHAZ_IP', 8080).Wait(1000); $c.Close(); Start-Sleep -Seconds 12 }
```

Beklenen: **Beacon / C2** uyarısı, 8. bağlantıdan sonraki ilk pencere kapanışında.

### Veri sızdırma (dışa büyük yükleme)

Dedektör yalnız **ağ dışına** giden yüklemeyi sayar; ev ağındaki başka bir cihaza giden trafik iç trafiktir. Bunu denemek için kendi bulut depolamanıza (ör. kendi Google Drive veya OneDrive hesabınıza) 20–30 MB'lık bir dosya yükleyin. Beklenen: **Dışa veri yükleme** uyarısı, en geç 60 sn içinde.

### UDP flood

Dedektör saniyede en az 5.000 istenmemiş UDP paketi ister; Wi-Fi üzerinden bu hız hem ağı zorlar hem de yakalama kapasitesinin sınırındadır (bkz. bölüm 1). Gerçek ağda denemeyi önermiyoruz. Lab senaryosu bu dedektörü tekrarlanabilir şekilde gösterir.

### Sonuçları gösterme

- **Canlı IDS uyarıları**: her uyarı dedektör adı, koşullar, gözlenen değerler ve "Doğrulanmamış" etiketiyle görünür. Bu dedektörler gerçek ağda etiketli bir saldırı veri setiyle henüz doğrulanmadı; bu durum açıkça yazılır.
- **Olaylar**: uyarılar SOC'de olay olarak açılır ve kanıt zinciriyle izlenir.
- Testten sonra **Gözlemi durdur** ile izlemeyi kapatın.
