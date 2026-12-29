# Gerçek ağda kısa doğrulama (yaklaşık 17 dakika)

İzlemeyi **siz başlatırsınız**. Yalnız kendi bilgisayarınızın, kullanım izniniz olan ağdaki olağan trafiğine bakılır. Saldırı denemesi veya tarama gerekmez. Puanlar dosyaya yazılmaz.

## Önce

1. Ağır programları kapatın. En az 4 GB boş bellek olsun.
2. `AgNobet-kits\MASTER-16-17\AGNOBETI_AC.cmd` ile açın, **yönetici** olarak girin.

## Başlatın

1. **İzleme → İzlemeyi başlat.** Kendi ağınızı ve **15 dakika**yı seçin. (Hazır gelen 5 dakika yetmez.)
2. Hemen **Ölçüm ve analiz → Yapay zekâ → Deneysel canlı analiz**e geçin. Üç kartta "Kullanıma hazır", altında "7 Ocak 2027 23:59" yazmalı.
3. **15 dakika**yı seçin, kutuyu işaretleyin, gösterimi başlatın.
4. Olağan biçimde gezinin: birkaç site, bir video. Sayfa açık kalsın.
5. **İzlemeyi elle durdurmayın.** Kendi süresiyle bitince yakalama sürücüsü kaç paket kaybettiğini bildirir. Elle durdurursanız bu tek denetim "Ölçülemedi" kalır.

## Neye bakacaksınız?

| Ne zaman | Nerede | Çalışıyorsa |
|---|---|---|
| İlk 2 dakika | Model satırları | "Isınıyor" yazar. Bu normaldir |
| 2. dakikadan sonra | Her modelin puanı ve çizgisi | Yaklaşık 10 saniyede bir yeni puan gelir, çizgi uzar |
| Video açınca | Ölçülen trafik özellikleri | Saniyedeki paket ve bayt artar |
| 7–8. dakika | Kısa doğrulama | Her modelde "30 / 30" veya üstü, **Tamam** |
| İzleme bitince | Son gösterim → Kısa doğrulama | "Yakalamada kaybolan paket" satırı dolar |

## Sonucu okuyun

**Her modeli kendi satırından ayrı değerlendirin.**

- **Tamam:** o denetim bu ağda ölçüldü ve sınırın içinde.
- **Tutmadı:** ölçüldü ve sınırın dışında. Hangi satır olduğunu not edin.
- **Ölçülemedi:** sonuç yoktur. Tamam sayılmaz.
- "Kaynak gerçek ağ: Evet" değilse bu bir gerçek ağ doğrulaması değildir.

Dokuz satırın hepsi Tamam ise söylenebilecek olan şudur: **"Üç model de bu ağda canlı puan üretti."** Doğru karar verdiklerini veya saldırı yakaladıklarını göstermez.

Modeller ağınızı tanımıyor. Olağan trafikte eşiği geçebilirler, bu bir arıza değildir. Sunumda söylenecek cümle: "Model bu ağı tanımadığı için olağan trafiği de farklı bulabiliyor. Bu yüzden uyarı üretme yetkisi yok."

## Ters giderse

- Bellek yetmezse gösterim başlamaz veya kapanır. İzleme sürer. Program kapatıp yeniden deneyin.
- Canlı puan yerine kayıt gösterin: **Kayıtlı analiz → Hide and Seek karışımı → Isolation Forest → 10x**. Değişim bu hızda yaklaşık bir buçuk dakikada gelir. Karışım yapaydır; bunu söyleyin.
- Önceki sürüm duruyor: `AgNobet-kits\MASTER-15B\AGNOBETI_AC.cmd`. Bütün sürümler aynı profili açar.
