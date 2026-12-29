# Ders provası (isteğe bağlı, 10–15 dakika)

> Bu sayfa rc.13 içindir. İzin kararı 28 Aralık 2026'da verildi; rc.14 için [gerçek ağda kısa doğrulama](MASTER_15B_PROVA.md) adımlarını kullanın.

Bu provayı **siz başlatırsınız**. Yalnız kendi bilgisayarınızın, kullanım izniniz olan ağdaki olağan trafiğine bakar. Trafik dosyaya yazılmaz, puan kaydedilmez. Saldırı denemesi veya tarama gerekmez.

## Önce

1. Ağır programları kapatın (oyun motoru, çok sekmeli tarayıcı). En az 4 GB boş bellek olsun.
2. `AgNobet-kits\MASTER-15\AGNOBETI_AC.cmd` ile açın, **yönetici** olarak girin.

## Bugünkü durumla prova: canlı trafik

1. **İzleme** sayfasında **İzlemeyi başlat** deyin. Dört adım çıkar: izin, ağ, süre, onay. Kendi ağınızı seçin; süreyi **30 dakika** yapın (hazır gelen 5 dakika yetmez). Son düğme **Ağı onayla ve izlemeyi başlat**.
2. **Ölçüm ve analiz → Yapay zekâ → Deneysel canlı analiz**.
3. Üç kartta "Canlı kullanılamaz" yazar. Bu beklenen durumdur.
4. **15 dakika**yı seçin, onay kutusunu işaretleyin, **Yalnız canlı ölçümü başlat** deyin.
5. 10 dakika olağan biçimde gezinin: birkaç site, bir video.

| Bakılacak yer | Çalışıyorsa |
|---|---|
| Kalan süre | Her saniye azalır |
| Son güncelleme | Yaklaşık 10 saniyede bir ilerler |
| Trafik çizgisi | Video açınca yükselir, durunca iner |
| Ayrıntılar → Tamamlanan ölçüm | Dakikada en çok 6 artar |

6. **Durdur** deyin. İzlemenin sürdüğünü İzleme sayfasından görün, sonra izlemeyi de durdurun.

## İzin kararı verilirse: üç model

Bu bölüm bugünkü pakette **çalışmaz**. Kural değiştirilip paket yeniden üretilirse adımlar aynıdır, yalnız ilk puan için yaklaşık iki dakika beklenir.

Her modeli **ayrı ayrı** denetleyin:

| Model satırında | Gerçekten güncelleniyor | Güncellenmiyor |
|---|---|---|
| Durum yazısı | "Canlı · eşiğin altında" veya "üstünde" | "Isınıyor", "Veri gecikiyor", "Model durduruldu" |
| Çizgi | Sağa doğru uzuyor | Aynı yerde duruyor veya kopuyor |
| **Tablo** düğmesi | O modelin son satırındaki saat ilerliyor | Saat duruyor |
| Bitince "Son gösterim" | "yeterli gözlem" (en az 30 puan) | **"yetersiz gözlem"** |

30 puan, ısınmadan sonra yaklaşık beş dakika sürekli trafik demektir. Bir model "yetersiz gözlem" derse **o model için canlı çalıştı demeyin.** Üçü de yeterliyse söylenebilecek olan şudur: "Bu provada üç model de puan üretti." Bu, doğru puan verdikleri veya saldırı buldukları anlamına gelmez.

## Bu prova neyin yerine geçmez?

Bir saatlik gerçek ölçüm koşulunun yerine geçmez. O koşul tamamlanmış üç 30 dakikalık oturum ister ve ayrı bir kişisel model içindir.

## Bir şey ters giderse

Uğraşmayın; **rc.12'ye dönün**: `AgNobet-kits\MASTER-14D\AGNOBETI_AC.cmd` → Yapay zekâ → Kayıtlı analiz → **Hide and Seek karışımı** → **Isolation Forest** → **10x**. Değişim 15. dakika civarındadır, bu hızda yaklaşık bir buçuk dakika sonra gelir. Karışım yapaydır; bunu söyleyin.
