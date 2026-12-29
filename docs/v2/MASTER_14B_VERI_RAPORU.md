# MASTER-14B · Önerilen bağımsız veri kümesi

27 Aralık 2026. Yalnız belge sayfaları ve yayıncının 2 KB'lık özet tablosu okundu. **Trafik verisi indirilmedi, lisans kabul edilmedi.** Karar kullanıcınındır.

**[Y]** yayıncının sayfasında yazan, **[H]** o sayılardan hesaplanan, **[D]** bizim değerlendirmemiz.

## Kısa sonuç

- Dosya **CTU-SME-11** kümesindeki tek bir bilgisayarın yedi günlük kaydıdır: **Windows7AD-1**, 1,58 GB.
- Modellerimizin hiç görmediği bir kayıttır ve gereken biçimdedir. Aynı yayıncının başka kayıtlarını daha önce kullandık; "tamamen başka kaynak" denemez.
- **Hangi saldırıları içerdiği bu bilgisayar için yazmıyor.** Zararlı akış payı da yalnız %1,1.
- Bu yüzden önerimiz: bu dosya yalnız **uygunluk denemesi** olsun. Saldırı yakalama ölçümü için aynı kümenin daha büyük iki kaydı gerekir ve ayrıca izin ister.

## Kimlik

| | |
|---|---|
| Ad | CTU-SME-11: a labeled dataset with real benign and malicious network traffic mimicking a small medium-size enterprise environment, sürüm 1.0.0 [Y] |
| Yayıncı | Stratosphere Laboratory, Czech Technical University in Prague. Bendl, Valeros, Garcia [Y] |
| Kaynak | [zenodo.org/records/7958259](https://zenodo.org/records/7958259), DOI 10.5281/zenodo.7958259, 25 Mayıs 2023 [Y] |
| Kayıt | 20–26 Şubat 2023, Prag; 11 cihaz, 7 gün, `tcpdump` [Y] |
| Önerilen dosya | `CTU-SME-11_Experiment-VM-Microsoft-Windows7AD-1_v1.0.0.tar.bz2`, 1.581.328.775 bayt [Y] |
| Sağlama | MD5 `c97f72da16c46c5176bac52ad2101f0f` [Y]; yayıncı daha güçlü bir özet vermiyor |
| Açılmış boyut | Yazmıyor. Kümenin geneline göre (80 GB → 170 GB) yaklaşık 3,4 GB [H] |

## Lisans

Zenodo kaydı **Creative Commons Attribution 4.0 (CC BY 4.0)** diyor [Y]. README'de ayrı bir lisans cümlesi yok [Y]. Kullanım ve paylaşım serbest, kaynak göstermek zorunludur. Form, üyelik veya ücret istenmiyor. Katılımcılardan onam alındığı ve kişisel hesap kullanmalarının yasaklandığı yazıyor [Y].

Yine de veriyi Git'e veya pakete koymayız; yalnız bu bilgisayarda kalır. Lisansı kullanıcı okuyup kabul eder, `source.json` içine kabul edenin adı yazılır.

## İçindeki trafik ve saldırılar

| Akış | Sayı | Pay |
|---|---|---|
| Normal | 173.108 | %93,8 |
| Zararlı | 2.038 | %1,1 |
| Bilinmeyen | 9.394 | %5,1 |
| **Toplam** | **184.540** | |

Günlere göre toplam akış: 13.899, 66.326, 35.672, 19.455, 28.904, 17.919, 2.365. Sayılar [Y], paylar [H]. Hangi günün temiz olduğu yazmıyor.

**Saldırı türleri.** Yayıncı kümenin bütünü için şunları sayıyor: zararlı yazılım kayıtları, iç ağdan ve internetten saldırılar, veri sızdırma [Y, [tez sayfası](https://www.stratosphereips.org/thesis-projects-list/2023/5/26/a-network-dataset-of-normal-malware-attack-and-background-traffic-on-a-real-network)]. Cihazlara zararlı bulaştırılmış veya cihazlar saldırıya açılmış, sonra fabrika ayarına döndürülmüş [Y]. **Windows7AD-1'de hangisinin olduğu, zararlının adı ve günü okunabilen hiçbir sayfada yok.** Ayrıntı büyük olasılıkla [tezde](https://dspace.cvut.cz/handle/10467/109254); o sunucu bağlantıyı 26 ve 27 Aralık'ta kesti. Arşivdeki açıklayıcı etiketler bunu gösterecek.

## 22 girdiyle uyum

Arşivde her gün için ham paketler (`raw/*.pcap`) ve etiketli Zeek kaydı (`zeek/conn.log.labeled`) var [Y]. Modelin girdileri hazır akış tablosundan çıkmaz, ham paket ister; bu koşul sağlanıyor.

| Girdiler | Ne gerekir | Durum [D] |
|---|---|---|
| Paket ve bayt hızı, tepe saniye, gelen paket ve bayt payı, UDP payı, ortalama paket boyu (7) | Ham paket, iki yön | Hesaplanır. Kayıt noktası paket boyunu değiştirebilir: bilgisayarın içinde alınan kayıtta birleştirilmiş büyük paketler görülür |
| Etkin, yeni ve uzun akışlar, uzak adres ve port sayısı, dağılım, en yoğun adresin payı, bir dakikada denenen hedef (8) | Adres, port, zaman | Hesaplanır. Yönlendiricide alındıysa aynı ağdaki trafik eksik kalır |
| Bağlantı denemesi, reddedilen, cevapsız ve yinelenen denemeler, RST payı, tek yönlü adresler (7) | İki yön, TCP bayrakları | Hesaplanır; iki yönün de kayıtta olması şart |

**İndirmeden bilinemeyenler:** kaydın bilgisayarda mı yönlendiricide mi alındığı, iki yönün de olup olmadığı, paket kesme sınırı (en az 128 bayt gerekir), etiket ve paket saatlerinin tutması, 1.000'den fazla temiz ve 30'dan fazla zararlı zaman dilimi çıkıp çıkmadığı.

Bunların hepsini `python -m research.ai.independent check` denetler ve **puan üretmez**. Yedi günün etiket dosyaları tek dosyada birleştirilir; okuyucunun yinelenen başlığı kabul ettiği uydurma örnekle denendi. "Background" etiketi temiz değil, bilinmeyen sayılır.

**Hangi modelimiz ölçülebilir?**

| Model | Bu kayıtta |
|---|---|
| LightGBM (etiketli veriyle eğitilen) | Olduğu gibi puanlanabilir |
| Isolation Forest, autoencoder | Yöntem ölçülebilir: önce o bilgisayarın temiz günleriyle eğitilmeleri gerekir |
| Sizin bilgisayarınızın adayı `m13-own-1` | Ölçülemez; yalnız sizin trafiğinizi tanır |

## Neden bağımsız, nerede değil?

**Bağımsız yanı:** Hiçbir modelin eğitiminde, eşiğinde veya seçiminde kullanılmadı; paketleri hiç açılmadı. Yılı (2023), ağı ve bilgisayarları önceki verilerimizden farklı. Normal ve zararlı trafik aynı bilgisayarda, zararlı sonradan bindirilmemiş. Etiketleri bizim kurallarımız değil, yayıncının uzmanları koymuş.

**Bağımsız olmayan yanı:** IoT-23 ve CTU-13 ile **aynı laboratuvardan**. IoT-23'ü geliştirmede kullandık. Etiketleme alışkanlığı ve laboratuvar düzeni benzer olabilir; zararlı aileleri yazmadığı için ortak aile olmadığı da söylenemez.

**Kanıtlayamayacağı şey:** Windows 7 sanal makinesidir. Güncel bir Windows 11 ev bilgisayarında yanlış uyarı oranını göstermez.

## Aynı kümeden sonraki adım

| Kayıt | Boyut | Normal | Zararlı | Bilinmeyen |
|---|---|---|---|---|
| Windows7AD-1 (deneme) | 1,58 GB | 173.108 | 2.038 (%1,1) | 9.394 |
| Windows7full-1 | 5,33 GB | 67.950 | 180.545 (%71,6) | 3.813 |
| Windows7full-2 | 7,82 GB | 70.750 | 9.704 (%11,9) | 1.224 |

Deneme uygun çıkarsa ölçüm için iki "full" kaydı daha anlamlıdır: zararlı akış daha çok, bilinmeyen daha az. İkisi birlikte 13,2 GB eder ve **ayrı izin** ister.

## Onay verilirse sıra

1. Tek dosya resmî Zenodo adresinden `%LOCALAPPDATA%\AgNobet\independent\ctu-sme-11-win7ad-1` içine iner; boyutu ve MD5'i karşılaştırılır.
2. Yalnız paket ve etiket dosyaları çıkarılır. İçinde **gerçek zararlı trafik** vardır; hiçbir şey çalıştırılmaz. Antivirüs uyarı verebilir.
3. `check` uygunluğu ölçer. Uygun değilse burada durulur ve hiçbir model puanlanmaz.
4. Uygunsa hangi kaydın, hangi modelle, hangi sınırla ölçüleceği yazılıp commit edilir. Ölçüm ondan sonra, bir kez yapılır.

Kişisel üçüncü gün kaydı ile bu iş birbirinden bağımsızdır. İndirme ve denetim kayıt sürerken **yapılmaz**.
