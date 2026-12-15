# İkinci cihaz kartı — canlı ağ saldırı testi (sunum yanı)

Bu kart, AğNöbet'in çalıştığı PC'ye **kendi ağında**, **ikinci bir cihazdan** test
trafiği göndermek içindir. Hedef yalnız kendi PC'nin IP'sidir. Başkasının ağı, okul
ağı veya üçüncü bir cihaz olmaz.

---

## 0. Hazırlık (bir kez)

**İki cihaz, aynı ağda:**
- **Hedef:** AğNöbet'in çalıştığı PC (Windows).
- **Saldıran:** ikinci bir dizüstü — Linux, macOS veya Windows'ta WSL.

**İkinci cihaza araçları kur:**

```bash
# Debian / Ubuntu / WSL
sudo apt update && sudo apt install -y nmap hping3 netcat-openbsd

# macOS (Homebrew) — hping3 yoktur, SYN/DDoS için Linux/WSL kullan
brew install nmap
```

**PC'nin IP'sini öğren** (hedef PC'de, PowerShell):

```powershell
(Get-NetIPConfiguration | Where-Object { $_.NetProfile.IPv4Connectivity -eq 'Internet' }).IPv4Address.IPAddress
```

Çıkan adresi aşağıdaki komutlarda `PC_IP` yerine yaz (örn. `192.168.1.42`).

**Mümkünse ikinci cihazı Ethernet ile bağla.** Wi-Fi üzerinden flood kendi
internetini yavaşlatabilir.

---

## 1. Port tarama — en güvenli, buradan başla

```bash
nmap -Pn -T4 -p 1-300 PC_IP
```

Beklenen: **Port tarama** uyarısı, birkaç saniye içinde.

---

## 2. SSH parola deneme

```bash
for i in $(seq 1 30); do nc -z -w1 PC_IP 22; sleep 0.3; done
```

Beklenen: **Kimlik doğrulama kötüye kullanımı** uyarısı, en geç 60 sn içinde.

---

## 3. SYN flood — tek kaynak (~500 paket/sn, ~60 sn)

```bash
sudo hping3 -S -p 80 -i u2000 -c 30000 PC_IP
```

Beklenen: **Tek kaynak flood (DoS)** uyarısı, en geç 10 sn içinde.

---

## 4. Dağıtık DDoS — rastgele kaynaklar (~1.000 paket/sn, ~30 sn)

```bash
sudo hping3 -S -p 80 --rand-source -i u1000 -c 30000 PC_IP
```

Beklenen: **Dağıtık flood (DDoS)** uyarısı (en az 20 görünen kaynak gerekir).

**Uyarı çıkmazsa:** bazı modemler sahte kaynak adresli paketleri düşürür, paketler
PC'ye ulaşmaz. Bu dedektörün değil, modemin davranışı. O zaman uygulama içindeki
**Saldırı Test Laboratuvarı**'ndaki DDoS senaryosuna dön — her seferinde çalışır.

---

## Güvenlik sınırları — bunlara uy

1. **Hızı artırma.** `-i u1000`'i (saniyede ~1.000 paket) aşma. Daha hızlısı Wi-Fi'yi
   tıkar, diğer cihazların interneti kesilir.
2. **UDP flood'u gerçek ağda yapma.** Saniyede 5.000+ paket ister; bu hız hem ağı
   zorlar hem yakalama kapasitesinin (~5.700 paket/sn) sınırındadır. UDP flood'u yalnız
   labda göster.
3. **Hedef yalnız kendi PC'nin IP'si olsun.** Modemin veya başka cihazın IP'sini yazma.
4. **Süre kısa olsun** — 30-60 sn yeter. Erken durdurmak için komut penceresinde
   **Ctrl+C**.

---

## Durdurma

- Her `hping3` komutu `Ctrl+C` ile durur; `-c` sayısı bitince de kendi durur.
- Alarmlar AğNöbet'te **"Doğrulanmamış"** etiketiyle gelir: dedektör labda kanıtlandı,
  etiketli gerçek ağ verisiyle henüz doğrulanmadı.

---

Tam anlatım ve uygulama içi lab için: `docs/SALDIRI_TESTI_TR.md`.
