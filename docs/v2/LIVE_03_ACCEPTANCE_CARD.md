# LIVE-03 Kabul Kartı · Gerçek Wi-Fi

23 Aralık 2026 · **Durum: gözlem yapıldı ve kapandı** ([rapor](LIVE_03_REPORT.md)). Onay tek oturumluktu ve **kullanıldı**; yeni gözlem yeni onay ister.

Kullanıcı ağın kendi telefonunun erişim noktası olduğunu bildirdi. Başlamadan önce ağ Private ve WPA2, boş RAM 6,8 GiB, disk 29 GiB idi. Süre 5 dakika; profil gözlemden sonra silindi. Aşağısı gözlem öncesi listedir.

**Kapsam:** kullanıcının yetkili olduğu Wi-Fi'da, yalnız bu bilgisayarın trafiği için tek pasif gözlem.

## Süre düzeltmesi

Önceki kart 60 saniye öneriyordu. Arayüzdeki en kısa yetki süresi **5 dakika** ve oturum bu süre kadar sürüyor.

| Seçenek | Ne gösterir |
|---|---|
| **5 dakika, kendiliğinden durma (önerim)** | Süre sınırı ve bitiş nedeni, ısınmanın bitişi, daha uzun yük |
| Yaklaşık 60 saniye sonra elle durdurma | Daha az veri toplar; süre sınırı doğrulanamaz |

## Başlamadan önce

| # | Koşul | Bugün | Karar |
|---|---|---|---|
| 1 | Loopback kabulü | ☑ rc.2 [PASS](RC2_ACCEPTANCE_REPORT.md) | – |
| 2 | rc.2 entegrasyon testleri | ☑ [Geçti](RC2_REGRESSION_REPORT.md), geri yükleme engelli | – |
| 3 | Yetkili fiziksel Wi-Fi | Bağlı (5 GHz); **ağ parolasız ("Open") görünüyor** | ☐ Kullanıcı: bu benim ağım veya yazılı iznim var; ağdakiler bilgilendirildi. Ortak ya da misafir ağıysa gözlem yapılmaz |
| 4 | Private ağ kategorisi | ☑ Private | ☐ Kullanıcı: doğru ağ |
| 5 | Windows yönetici yetkisi | ☑ Var. Web sunucusu ve tarayıcı standart yetkide kalır | – |
| 6 | Npcap AdminOnly | ☑ Çalışıyor, açık | O gün yeniden |
| 7 | En az 6 GiB kararlı boş RAM | ☑ 7,3 GiB (Docker kapalı) | Docker Desktop kapalı kalmalı; o gün yeniden |
| 8 | En az 10 GiB boş disk | ☑ 29 GiB | O gün yeniden |
| 9 | Ayrı profil | Öneri: `AgNobet-kits\RC2\live03-profile` | ☐ Kullanıcı |
| 10 | Süre | Öneri: 5 dakika | ☐ Kullanıcı |
| 11 | Saklama | Öneri: 7 gün, sonra kullanıcı onayıyla silme | ☐ Kullanıcı |
| 12 | Ürün ayarı, onay kutuları, ağ yetkisi, başlatma | Kapalı, yetki yok | ☐ Kullanıcı kendisi işaretler ve başlatır |
| 13 | Paket özeti ve yetki ayrımı | – | O gün yeniden |

`user-profile` ve ProfessionalLive kullanılmaz. Tailscale adaptörü seçilmez.

## Sizden gereken onaylar

1. **Ağ:** bağlı Wi-Fi bana ait veya yazılı iznim var; ağdakiler bilgilendirildi.
2. **Kapsam:** yalnız bu bilgisayarın trafiği, tek oturum, rc.2 paketi.
3. **Süre:** 5 dakika (öneri).
4. **Profil ve saklama:** `RC2\live03-profile`, 7 gün (öneri).
5. **Başlatma:** fiziksel izleme ayarını, onay kutularını ve başlat düğmesini siz kullanırsınız.

İlk dördü yazılı onaydır. Beşincisi sizin adınıza yapılmaz.

## Gizlilik

- En çok 128 bayt başlık okunur. İçerik ve ham PCAP saklanmaz.
- Yalnız bu bilgisayarın adreslerine ait paketler; promiscuous kapalı.
- Ağ adı ve MAC kaydedilmez; yalnız anahtarlı özet tutulur.
- Başka cihazların ayrıntılı davranışı rapora girmez.

## Anonim kanıtlar

- Rapora yalnız sayılar, maskeli kodlar ve bitiş nedenleri girer.
- Ekran görüntüsünde ağ adı, IP, MAC, parola veya kişi adı bulunmaz; her biri kayıttan önce gözle denetlenir.
- Profil Git'e eklenmez.

## Kabul ölçütleri

- [ ] Yalnız seçilen adaptör
- [ ] Süre sonunda kendiliğinden durdu; bitiş nedeni "Süre veya paket sınırına ulaşıldı"
- [ ] Gelen ve giden yön görüldü
- [ ] Dedektör tablosu ve beacon doluluğu API ile eşleşti
- [ ] UDP/ICMP ısınması tamamlandı veya **NOT_OBSERVED** yazıldı
- [ ] Profil ve ekranlarda gerçek adres yok
- [ ] RAM, CPU ve kapanış sınırlar içinde
- [ ] Alarm olursa kaydedildi; eşik değişmedi, etiketsiz "yanlış alarm" denmedi

## Kontrollü durdurma

**Kendiliğinden:** süre veya 2.000.000 paket sınırı, ağ değişimi, yetkinin geri alınması, 15.000 paket/sn, kaynak baskısı.

**Elle:** arayüzdeki durdurma düğmesi; "Durduruldu" yazısı sunucunun onayıdır. Çalışmazsa PowerShell penceresinde Ctrl+C. Sonrasında kalan yakalama süreci olmadığı doğrulanır.

## Saklama ve temizleme

- Üründe süreye bağlı otomatik silme yok; alarm listesi 500 kayıtla sınırlı.
- Saklama süresi dolunca silinecek tek yer LIVE-03 profilidir. Silmeden önce içerik listelenir ve onay istenir.
- Gözlemden sonra fiziksel izleme ayarı kapatılır ve ağ yetkisi geri alınır.

## Söylenemeyecekler

Tespit başarısı, yanlış alarm oranı, kayıpsızlık ve bütün LAN'ın görünürlüğü. Sonuç DETECT-02B örneklemine girmez.

[Ön koşulların ayrıntısı](LIVE_03_READINESS.md)
