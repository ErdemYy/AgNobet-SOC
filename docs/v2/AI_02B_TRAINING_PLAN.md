# AI-02B Eğitim Planı ve Ön Kayıt Taslağı

22 Aralık 2026. **TASLAK. Mühürlenmedi, eğitim yapılmadı.** Uygulamak ayrı kullanıcı onayı ister.

## Soru

Eğitilmiş bir model, yavaş yatay taramada **basit yayılım kuralından** daha iyi mi? Yanıt hayırsa model ürüne aday olmaz.

## Tasarım

| Konu | Karar |
|---|---|
| Özellikler | `agnobet-live-window-v2`, seçilmiş 42 özellik (`features2.SELECTED`) |
| Aileler | Random Forest ve LightGBM. İstatistiksel model yalnız referans. Isolation Forest yok |
| Eğitim verisi | Eldeki 2018 ve incelenmiş 7 IoT-23 kaydı |
| Ayrılmış veri | 21-1, 42-1, 7-1. Eğitim ve eşik bittikten sonra **bir kez** açılır |
| Bölme | Cihaz ve olay bütün olarak tek tarafta. Rastgele pencere bölmesi yok |
| Geçmiş boşluğu | Bölme sınırında en az 10 dakika atılır |
| Dış döngü | Her turda bir zararlı kayıt ve bir normal cihaz dışarıda bırakılır |
| Eşik | Yalnız eğitim tarafındaki normal pencerelerden |
| Referanslar | Yayılım kuralı, V1, paket hızı; aynı pencerelerde |

## Sızıntı denetimi

- Şema ve ad denetimi; adres, zaman, dosya adı girdide yok.
- Aynı vektör iki tarafta olamaz.
- Etiketleri karıştırılmış eğitim, şans düzeyinde kalmalı.
- Tek özellikle ayrılabilirlik raporlanır.
- Normal ağları birbirinden ayıran özellik (≥ 0,9) girmez.

## Bütçeler (öneri, onayınıza açık)

| | Sınır |
|---|---|
| Yanlış alarm | Her normal cihazda günde en çok 1 bölüm |
| Puanlama | Pencere başına en çok 1 ms, tek pencerede |
| Bellek | Model ve durum için en çok 200 MiB ek |
| Eğitim | En çok 2 saat, 4 GiB RAM, 2 GiB disk |

Bugünkü Random Forest tek pencerede 14 ms sürüyor; bu bütçeye sığmaz.

## Başarısızlık ölçütleri

Biri bile gerçekleşirse aile elenir:

1. Dışarıda bırakılan kayıtlarda yayılım kuralının bulduğu bölümlerden fazlasını bulamaması.
2. Herhangi bir normal cihazda yanlış alarm bütçesini aşması.
3. Kazancın tek bir kayıttan gelmesi.
4. Karıştırılmış etiketlerle de "başarılı" görünmesi.

## Durdurma ölçütleri

- Sızıntı bulunması, bellek veya disk sınırının aşılması.
- Ayrılmış kayıtların erken açılması: bağımsız değerini yitirir, çalışma "geliştirme" olarak kapanır.
- İki aile de iç döngüde elenirse ayrılmış veri **açılmaz**.

## Açık sorunlar

- Yalnız iki normal IoT cihazı var. Dışarıda bırakma turları bu yüzden zayıf. **Eğitimden önce daha fazla normal cihaz gerekir.**
- Ayrılmış 21-1, Torii ile aynı aileden; taramayı sınamaz. 7-1 ve 42-1'in tarama içerip içermediği dosyalar açılmadan doğrulanmadı.
- Etiketler bağımsız olmadığı için bu plan da oran üretmez.

**Değerlendirme:** Bu koşullarda AI-02B'yi hemen başlatmak önerilmez.
