# AI-02A Veri Bütünlüğü

22 Aralık 2026. Kanıt: `docs/evidence/ai-02a/data-integrity.json`, `comparison.json`, `parity.json`.

## Hue kaydının özeti: açıklandı

- İndirilen dosya sıkıştırılmış. Açılmış hâlinin SHA-256 değeri `3fb775c0…`, yayıncınınki `f770897e…`.
- pcap başlığındaki "en büyük paket boyu" alanı bizim dosyada 65.535. Bellekte yalnız bu alan 262.144 yapılınca özet **yayıncınınkiyle tam aynı** oluyor.
- Yani 21.664 paket kaydının tamamı bayt bayt aynı. Bu alan hiçbir okumayı etkilemiyor. Büyük olasılıkla dosya bir araçla yeniden kaydedilmiş; bunu kimin yaptığı bilinmiyor.
- **Durum:** paket düzeyinde doğrulandı. Kayıt ana karşılaştırmada kalabilir. İndirilen dosya değiştirilmedi.

## Dört Mirai penceresi: etiket kuralı v2

AI-01B kuralı, paketi akışla adres ve bağlantı noktası üzerinden eşliyordu. Parçalı UDP paketlerinde bağlantı noktası yok; bu yüzden dört saldırı penceresi "karışık" sayılmıştı.

**Kural v2:** Eşleşmeyen pakette aynı iki adres, aynı protokol ve aynı zamana bakılır. Bütün uygun akışlar aynı etiketi taşıyorsa o etiket alınır; çelişki varsa paket eşleşmemiş kalır.

| Kayıt | Yeniden bakılan paket | Değişen pencere |
|---|---|---|
| Mirai | 47.496, hepsi zararlı | 4: karışık → zararlı |
| Hide and Seek | 266 | 1: karışık → zararlı |
| Muhstik | 24 | 0 |
| Echo | 53, eşleşmedi | 0 |
| Hue, Hakai, Torii | 0 | 0 |

**Duyarlılık:** Sonuçlar değişmiyor. Mirai'de zararlı pencere 4.025'ten 4.029'a, Random Forest adayı 745'ten 749'a çıkıyor. AI-01B sonuç dosyaları olduğu gibi duruyor; v2 yalnız ek analizdir.

## Eski sonuçların denetimi

- Beş puanlama yöntemi yeniden çalıştırıldı; AI-01B sayımları aynen çıktı.
- 19 kaydın bütün pencerelerinde eski özellik vektörleri birebir aynı.
- AI-01, AI-01A ve AI-01B kanıt dosyalarının özetleri değişmedi; bir test bunu sürekli denetliyor.

## Süren belirsizlikler

- **Lisans:** Veri seti sayfası CC BY 2.0 diyor, bazı senaryo dosyalarında izin isteyen eski bir cümle var. Yayından önce yayıncıya sorulmalı.
- **Etiketler bağımsız değil:** Aynı kayıttan kurallarla üretilmiş.
- Echo kaydının son paketi yarım; okuma orada bitiyor.
- 21-1, 42-1 ve 7-1 senaryoları indirilmedi ve açılmadı.
