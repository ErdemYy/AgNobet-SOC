# MASTER-14B · Bağımsız veri kümeleri incelemesi

> **27 Aralık akşamı:** `Windows7AD-1` ve `Windows7full-1` indirildi ve ölçüldü; öteki dosyalar indirilmedi. Sonuç: [nihai rapor](MASTER-14_FINAL_REPORT.md). Aşağısı indirmeden **önce** yazıldı.

27 Aralık 2026. Yalnız yayıncı sayfaları, dosya listeleri ve küçük özet tabloları okundu. **Hiçbir trafik verisi indirilmedi, hiçbir lisans kabul edilmedi.**

- **[Y]** yayıncının kendi sayfasında yazıyor
- **[Ü]** yalnız üçüncü bir kaynak söylüyor (katalog, tarama makalesi)
- **[H]** yazan sayılardan hesaplandı
- **[D]** bizim değerlendirmemiz

Sayfalar otomatik bir okuyucuyla okundu. Bayt ve özet değerleri indirme anında yayıncının sayfasından yeniden doğrulanmalıdır.

## Sonuç

**Aradığımızın tam karşılığını bulamadık:** gerçek kişilerin kullandığı Windows 10/11, ham paket, uzun normal süre ve etiketli saldırı bir arada olan, indirilebilir bir küme yok. En yakın iki küme birbirini tamamlıyor:

| Sıra | Ne indirilir | İndirme | Diskte | Ne için |
|---|---|---|---|---|
| **1a** | CTU-SME-11 `Windows7AD-1` | 1,58 GB | ~3,4 GB [H] | Uygunluk denemesi: biçim, iki yön, saat, paket kesme sınırı |
| **1b** | CTU-SME-11 `Windows7full-1` | 5,33 GB | ~11,3 GB [H] | İlk gerçek ölçüm |
| 2a | Unraveled `net1013x` etiket dosyaları | 0,28 GB | 0,28 GB | Yeterli zararlı süre var mı, paketleri indirmeden sayılır |
| 2b | Unraveled `net1013x` paketleri, yalnız 2a uygunsa | 38,05 GB | 38,05 GB | Başka yayıncı, Windows 10 |

**Disk:** 1a ve 1b arşivleriyle birlikte yaklaşık **22 GB** ister [H]. Bugün C: üzerinde 114 GB boş. 2b de eklenirse toplam yaklaşık 60 GB olur.

**Neden bu sıra?** 1a küçüktür ve pahalı bir hatayı ucuza gösterir; zararlı akışı az (%1,1) olduğu için tek başına yetmeyebilir. 1b insan kullanımı içeren bir masaüstü bilgisayardır ve en çok zararlı akışı olan Windows kaydıdır.

**Hiçbiri tek başına bir modeli kabul ettirmez.** Koşulumuz en az altı bilgisayardır (K1). CTU-SME-11'de dört Windows bilgisayar var. Kalan ikisi başka bir kümeden gelmelidir.

## 1. CTU-SME-11

| | |
|---|---|
| Kaynak | [zenodo.org/records/7958259](https://zenodo.org/records/7958259), Stratosphere Laboratory, ČVUT, Prag [Y] |
| Lisans | CC BY 4.0; form veya üyelik yok [Y] |
| Yayın / kayıt | 25 Mayıs 2023 / 20–26 Şubat 2023 [Y] |
| Boyut | Listedeki dosyaların toplamı 96,6 GB [H]. Açıklamada "80 GB sıkışık, 170 GB açık" yazıyor [Y]; ikisi tutmuyor, açılmış boyutlar bu yüzden kaba tahmindir |
| Ham paket ve etiket | Gün başına `.pcap` ve etiketli Zeek kaydı [Y]. Kesme sınırı ve kayıt noktası yazmıyor |
| Normal trafik | 7 gün, "insan üretimi" [Y] |
| Saldırılar | Zararlı yazılım, içeriden ve internetten saldırı, veri sızdırma [Y]. Hangi bilgisayarda hangisi olduğu yazmıyor |
| Windows | Dört sanal makine, **yalnız Windows 7** [Y] |
| 22 girdi | Çerçeveler 128 bayttan kısa kesilmemişse hesaplanır [D] |
| Örtüşme | Kayıt yeni. Yayıncı, daha önce kullandığımız CTU-13 ve IoT-23 ile **aynı** [D] |
| Bağımsızlık | Kısmen [D] |

| Windows bilgisayarı | Arşiv (bayt) | MD5 [Y] | Normal akış | Zararlı akış | Bilinmeyen |
|---|---|---|---|---|---|
| Windows7AD-1 | 1.581.328.775 | `c97f72da16c46c5176bac52ad2101f0f` | 173.108 | 2.038 | 9.394 |
| Windows7full-1 | 5.332.089.210 | `e4c0d3abe56c15257bf019824f202284` | 67.950 | 180.545 | 3.813 |
| Windows7full-2 | 7.824.166.863 | `ee231ffdab9db4b0d0c04d03103217ce` | 70.750 | 9.704 | 1.224 |
| Windows7full-3 | 5.909.950.935 | `91c0bbf728c153cfd2e40752316fcf7b` | 60.794 | 34.236 | 46.042 |

Dördü birlikte 20,6 GB iner, arşivleriyle yaklaşık 65 GB yer tutar [H]. Akış sayısı zaman sayısı değildir: binlerce zararlı akış birkaç dakikaya sığabilir. Kaç zararlı dilim çıkacağı indirmeden bilinemez.

**Gösterebilir:** insan kullanan bir Windows bilgisayarında yanlış uyarı ve yakalama. **Gösteremez:** Windows 10/11 davranışı, Stratosphere'den bütünüyle bağımsızlık.

## 2. Unraveled

| | |
|---|---|
| Kaynak | [gitlab.com/asu22/unraveled](https://gitlab.com/asu22/unraveled), Arizona State University [Ü]; Computer Networks 227 (2023) |
| Lisans | Depoda GPLv3 yazıyor [Y]. Ham verinin yanındaki belgede lisans yok, yalnız "araştırma amacıyla" deniyor [Y]. **Ham verinin koşulu belirsiz; indirmeden önce yazarlara sorulmalı** [D] |
| Yayın / kayıt | 2022–2023 / 26 Mayıs – 4 Temmuz 2021 [Y] |
| Boyut | Ham paketler yaklaşık 477 GB [H]. Yalnız `net1013x` ağının seçilmiş 15 dosyası 38.049.558.528 bayt [H] |
| Ham paket ve etiket | Ağ başına günlük `.pcap`, ayrı etiketli akış tabloları [Y]. MD5 yok |
| Normal trafik | Altı hafta; ilk hafta yalnız normal [Y]. **Betikle üretilmiş**, insan değil [Y] |
| Saldırılar | Tarama, SSH parola denemesi, oltalama, komuta kanalı, ağ içinde yayılma, veri sızdırma [Y] |
| Windows | 27 bilgisayarın yedisi **Windows 10** [Y] |
| 22 girdi | Hesaplanır, ama **aynı alt ağın içindeki trafik hiçbir dosyada yok** [Y]; ağ içi ölçüler eksik kalır [D] |
| Örtüşme | Bulunmadı [D] |
| Bağımsızlık | Yayıncı, yıl ve ağ farklı: iyi [D] |

Bilinen kusurlar: etiket tablolarında fazla sütunlu satırlar var (proje sayfası, 1 numaralı kayıt) [Y]; bazı gün klasörleri çakışıyor [Y]. Yazarların kendi denemesinde Isolation Forest ve autoencoder saldırıyı normalden ayıramamış [Y]; düşük sonuç beklenmelidir.

Seçilmiş dosyalar `net1013x` ağındandır, çünkü yazılımın bulaştırıldığı Windows bilgisayarının orada olduğu anlaşılıyor [H]. Bu, etiketlerden doğrulanmadan paketler indirilmemelidir.

## 3. Yedekler

| Küme | Kaynak ve lisans | Tarih | Boyut | Normal / saldırı | Windows | Neden yedek? |
|---|---|---|---|---|---|---|
| CUPID | [cupid.directory](https://cupid.directory/), Colorado; CC BY-SA 4.0 [Y] | Kayıt 2019, makale 2022 | Yararlı bölümü 19,2 GB [H] | 4 × 24 saat taban ve 10 kişinin gezinmesi [Y] / 10 kişinin sızma denemesi [Y] | Sürüm bulunamadı | Saldırı çoğunlukla bir web sunucusuna. Yalnız **yanlış uyarı** ölçümü için iyi [D] |
| GeNIS | [zenodo.org/records/14919237](https://zenodo.org/records/14919237), Porto; CC BY 4.0 [Y] | Şubat 2025 | 1,41 GB [H] | Betikle, iki gün / parola denemesi ve hizmet engelleme [Y] | Yazmıyor | Normal süre kısa, saldırı türü az |
| RATLab-W11 | [zenodo.org/records/24643644](https://zenodo.org/records/24643644), Thammasat; CC BY 4.0 [Y] | Kasım 2026 | 0,94 GB | Saldırı kayıtları 71 ve 91 saniye [Y] | **Windows 11** | İstatistik için çok kısa; yalnız biçim denemesi |
| CTU-Mixed-Capture | [stratosphereips.org](https://www.stratosphereips.org/datasets-mixed) | 2015 | 0,17–0,85 GB | Birkaç saat normal, sonra bulaşma [Y] | Windows 7 | Lisans yazmıyor, kısa, aynı yayıncı |

**Kâğıt üzerinde en uygun iki küme bugün kullanılamıyor.** [LMDG](https://arxiv.org/html/2508.02942) Windows 10/11 bilgisayarlarda 25 günlük paket kaydı anlatıyor, ama bağlantı verdiği depo boş [Y]. DEDALE (Inria) 30 Windows bilgisayarı ve 28 gün içeriyor, ama ağ verisi 2,9 TB [Ü] ve yayıncı sayfaları açılmadı. İkisine Ocak sonrasında yeniden bakılabilir.

## 4. Elenenler

| Küme | Neden |
|---|---|
| CICIDS2017 ve CIC ailesi | Eğitimde kullanıldı veya aynı yayıncı [D] |
| CTU-13, IoT-23, AIT | Daha önce kullanıldı veya kör ölçüm için ayrıldı; açılmaz |
| UWF-ZeekData, LUFlow, LITNET, Kyoto, SR-BH, Hornet | Ham paket yok; 22 girdi hesaplanamaz |
| OpTC, LANL 2017, Splunk BOTS v3 | Paket kaydından söz edilmiyor |
| HIKARI-2021, OTRF, SAPPAN, USTC-TFC2016 | Normal süre yok veya tek bilgisayarda zaman akışı yok |
| BCCC-cPacket-2026, PWNJUTSU, Navarre | Başvuru, üyelik veya giriş ister |
| MAWILab, Bot-IoT, N-BaIoT, Edge-IIoTset ve benzerleri | Omurga, nesnelerin interneti veya endüstri ağı; sayfaları tek tek açılmadı [D] |
| UNSW-NB15, TON_IoT | Yayıncı sayfası bugün açılmadı. TON_IoT yalnız akademik kullanıma açık [Ü]; ileride yeniden bakılabilir |

Açılamayan sayfalar: dspace.cvut.cz, dedale.inria.fr, research.unsw.edu.au, unb.ca, fukuda-lab.org, archive.wrccdc.org. Bu kümeler için yazılanlar kesin sayılmamalıdır.

## İndirmeden önce sizden gereken

**27 Aralık 2026: ikisi de verildi**, yalnız bu iki dosya için ve kayıt bittikten sonrası için. Diğer CTU-SME-11 dosyaları: [altı bilgisayar koşulu](MASTER_14B_ALTI_BILGISAYAR.md).

1. Lisans sayfasını okuyup kabul etmeniz (CTU-SME-11 için CC BY 4.0: serbest kullanım, kaynak gösterme).
2. 1a ve 1b için indirme onayı: toplam 6,91 GB.

Kaydınız sürerken indirme yapılmaz. Adımlar: [doğrulama planı](MASTER_14B_VALIDATION_PLAN.md). 1,58 GB'lık kaydın ayrıntısı: [önceki rapor](MASTER_14B_VERI_RAPORU.md).
