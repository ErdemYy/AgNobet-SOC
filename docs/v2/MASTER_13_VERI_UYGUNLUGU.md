# MASTER-13 · Veri uygunluk tablosu

26 Aralık 2026. Hangi veriyle ne yapılabildiğini ve bağımsız sınama için ne gerektiğini yazar. Ham dosya yolu, cihaz kimliği ve kişisel adres içermez.

## Bu görevde kullanılan veriler

| Kaynak | Lisans | Daha önce kullanıldı mı | Etiketi kim koydu | Tarih | Cihaz | Trafik | Nereden görülüyor | 22 girdiye uyum |
|---|---|---|---|---|---|---|---|---|
| CICIDS2017 ham paketleri, çarşamba ve cuma | Araştırmaya açık, atıf ister; depoda yayıncının koşullarının kaydı yok, yeniden dağıtılmaz | Evet, MASTER-07 ve 09'da geliştirme | Yayıncı: saldırı saatleri ve akış etiketleri | Temmuz 2017 | 11 ofis bilgisayarı | Ofis kullanımı; cuma gününde bot akışları | Ağ anahtarı; aynı bilgisayarın iki yönü de var | Evet, ürünün kendi çıkarıcısı ham paketi okur |
| IoT-23'ten beş zararlı yazılım kaydı | CC BY 2.0 (yayıncı sayfasının üst verisi) | Evet, geliştirme | Yayıncı: akış etiketleri | 2018–2019 | Kayıt başına 1 | hakai, hide_and_seek, mirai, muhstik, torii | Cihazın kendisi | Evet, ham paket |
| Kişisel iki gün | Yalnız bu bilgisayarda | 1. gün eğitim, 2. gün sınama olarak görüldü | Kullanıcının "normal kullanım" beyanı | 25–26 Aralık 2026 | 1 | Günlük kullanım | Cihazın kendisi | Evet; bu görevde yalnız sayısal özetler okundu, 2. günün ham kaydı sekiz kural için bir kez okundu |

**Kullanılmayanlar.** CICIDS2017'nin hazır akış CSV'si 22 girdiyle aynı şey değildir; kullanılmadı. AIT akış pilotu daha önce uyumsuz çıkmıştı. Final-2, IoT-23 21-1, 42-1, 7-1 ve ayrılmış AIT ortamları açılmadı.

**Bilinen hatalar**

- CICIDS2017'de yayıncının bot dediği akışlar ilan edilen saatten sonra da sürüyor. On iki kontrol yarım saatinin dördünde bu akışlar var. Plan bunu sonuçlardan önce yazdı, K5b kapısı bu yüzden eklendi.
- IoT-23 cihazları küçük Linux cihazlarıdır, Windows bilgisayar değildir. Ofis trafiğine bindirilmeleri kurgudur.
- Kişisel günlerde "saldırı yoktu" bilgisi yalnız beyandır.

**Sonuç:** Bu verilerin hiçbiri bağımsız sınama değildir. Bağımsız precision, recall, F1, PR-AUC ve ROC-AUC bu yüzden `null` bırakıldı.

## Araştırılan bağımsız etiketli kaynaklar

Erişim tarihi: 26 Aralık 2026. Yalnız belge sayfaları okundu. **Hiçbir kayıt indirilmedi, lisans kabul edilmedi, form doldurulmadı.**

| Kaynak | Ham paket | Aynı bilgisayarda normal ve zararlı | Etiket | Lisans | Karar |
|---|---|---|---|---|---|
| [CTU-SME-11](https://zenodo.org/records/7958259) | Var, cihaz başına ayrı arşiv | Var | Akış düzeyinde, uzman eliyle | CC BY 4.0 | **Uygun, izin gerekiyor** |
| [CTU-Mixed-Capture 7](https://mcfp.felk.cvut.cz/publicDatasets/CTU-Mixed-Capture-7/), [9-1](https://mcfp.felk.cvut.cz/publicDatasets/CTU-Mixed-Capture-9-1/), [9-2](https://mcfp.felk.cvut.cz/publicDatasets/CTU-Mixed-Capture-9-2/) | Var | Var, bulaşma anı yazılı | Bilgisayar ve zaman | "You are free to use these files as long as you reference this project and the authors" | **Uygun, izin gerekiyor** |
| [Gotham 2025](https://zenodo.org/records/14502760) | Var, tek dosya 23,8 GB | Aynı cihaz, ayrı dosyalar | Zaman penceresi | CC BY 4.0 | Kısmen: öykünülmüş IoT |
| [Unraveled](https://gitlab.com/asu22/unraveled) | Var, yaklaşık 477 GB | Var | İşlenmiş akışlarda | GPLv3 | Kısmen: ağ geçidinden kayıt |
| [HIKARI-2021](https://zenodo.org/records/6463389) | Var | Kısmen | Kural tabanlı | CC BY 4.0 | Kısmen: arka plan etiketsiz |
| [Kitsune](https://archive.ics.uci.edu/dataset/516/kitsune+network+attack+dataset) | Var, 200 bayta kesik | Aynı kayıtta önce normal | Paket başına | CC BY 4.0 | Kısmen: kamera ağı |
| CIC IoT 2023, CIC-IoMT 2024 | Var | Ayrı kayıtlar | Dosya adı etiket olmuş | Sayfada açık değil | Uygun değil |
| LANL 2017, NF-*, LITNET-2020 | Yok, yalnız akış | – | Değişken | Değişken | Uygun değil: 22 girdi akıştan çıkmaz |

UNSW TON_IoT ve Bot-IoT'nin resmî sayfaları açılmadı (HTTP 503); **incelenmiş sayılmaz**. Görüntülenemeyen diğer sayfalar da karara alınmadı.

### Önerilen dosyalar

İlk dosyanın ayrıntılı raporu: [MASTER-14B](MASTER_14B_VERI_RAPORU.md).

| Dosya | Boyut | Yayıncının MD5 özeti |
|---|---|---|
| CTU-SME-11 Windows7AD-1, küçük deneme | 1,58 GB | `c97f72da16c46c5176bac52ad2101f0f` |
| CTU-SME-11 Windows7full-1 | 5,33 GB | `e4c0d3abe56c15257bf019824f202284` |
| CTU-SME-11 Windows7full-2 | 7,82 GB | `ee231ffdab9db4b0d0c04d03103217ce` |
| CTU-Mixed-Capture-7 `capture-WinFull-2.pcap` | 725 MB | `ee804277daad549f6a2e9ee1acbb9ab6` |
| CTU-Mixed-Capture-9-2 `2017-08-24_capture.pcap` | 2,3 GB | `e2f5e263286e91256d4590179a6b6fa7` |

### Dürüstçe söylenmesi gerekenler

- İki öneri de CTU-13 ve IoT-23 ile **aynı yayıncıdandır**. Kayıtlar, yıllar ve bilgisayarlar farklıdır, ama "başka yayıncıdan bağımsız doğrulama" denemez.
- CTU-SME-11'de kaydın bilgisayarda mı yönlendiricide mi alındığı sayfada yazmıyor. İlk bakılacak şey budur.
- CTU-Mixed kayıtlarının saati 1970'ten başlıyor; bulaşma anı README'den kaydın başına bağlanmalı, iki yanında belirsizlik payı bırakılmalıdır.
- Kayıtlarda gerçek zararlı trafiği vardır. Mixed dizinlerindeki `.exe.zip` dosyaları alınmamalıdır; yalnız adı yazılan kayıt ve README yeter.
- Hiçbiri evdeki güncel bir Windows 11 bilgisayarının yanlış alarm oranını kanıtlamaz.

## Beklenen klasör ve denetim

Kaynak indirilip açıldıktan sonra şu biçimde konur:

```
%LOCALAPPDATA%\AgNobet\independent\<kimlik>\
  source.json                  kaynağın beyanı: adres, tarih, lisans ve okuyan, bilgisayar, dosya özetleri
  packets\*.pcap | *.pcapng
  labels\conn.log.labeled      etiketli Zeek kaydı; yoksa source.json içinde yazılı zaman çizelgesi
```

```powershell
.\.venv-agnobet\Scripts\python.exe -m research.ai.independent layout
.\.venv-agnobet\Scripts\python.exe -m research.ai.independent check <kimlik>
```

`layout` örnek beyanı yazar. `check` yalnız okur: dosya özetlerini, lisansın okunduğunu, kaynağın geliştirmede kullanılmadığını, iki yönün de göründüğünü, paketlerin en az %90'ının etiketle eşleştiğini, saat sırasını, paket kesme sınırını ve yeterli temiz/zararlı süreyi denetler. **Puan üretmez.** Etiketi olmayan paket temiz sayılmaz. Bağdaştırıcının 19 testi uydurma trafikle geçiyor; gerçek bir bağımsız kayıtla henüz denenmedi.

Kaynak uygun çıkarsa sıra şudur: hangi modelin hangi eşikle, hangi yarım saatlerde sınanacağı yeni bir planda commit edilir, sonra kayıt bir kez puanlanır.
