# MASTER-14C · 6 Ocak sunumunda canlı gölge analizi: araştırma koşulları

27 Aralık 2026. Üçüncü günün sonucu **görülmeden** yazıldı; sınırlar sonuçtan sonra değiştirilmez.

> **27 Aralık akşamı, sonuç:** Üçüncü gün geçti, ama kişisel model **6. koşulda kaldı**. 11 koşulun 9'u tamam, 1'i kaldı, 1'i ölçülmedi. Sınırlar değişmedi; canlı gösterim ve bir saatlik ölçüm kapalıdır. Sunum günü için aşağıdaki tablonun "Biri eksik" satırı geçerlidir. Ayrıntı: [nihai rapor](MASTER-14_FINAL_REPORT.md).

## Sonuç

- **Bugün mümkün değil ve açılmadı.** Onaylı model yok, `PINNED_MODELS` boş, kod kişisel bir modeli yüklemez.
- Kabul (altı bilgisayar) 6 Ocak'a yetişmez. **Araştırma gösterimi ayrı bir sorudur:** "Bu model saldırı yakalıyor" demez; "bu model şu anda bu puanı veriyor, alarm kararına karışmıyor" der.
- Tek gerçekçi aday sizin bilgisayarınızın modeli `m13-own-1`. Şartı, üçüncü günün tek sınamasını geçmesi. Geçemezse canlı puan gösterilmez.
- Aşağıdaki denetimlerin hepsi tutsa bile açma kararı sizindir. Yetki yolu 27 Aralık'ta onayınızla yazıldı ve kapalıdır.

## Neden yalnız bu aday?

| Model | Sunumda canlı gösterilebilir mi? |
|---|---|
| `m13-own-1` (Isolation Forest, bu bilgisayar) | Üçüncü günü geçerse aday. **8 Ocak 2027 20.19'da süresi dolar** |
| LightGBM, Isolation Forest, autoencoder (MASTER-13) | Bu araştırma gösteriminde hayır: kabul edilmediler ve başka ağda öğrendiler. Yalnız **Deneysel canlı analiz** ekranında, 7 Ocak 2027 sonuna kadar evet: [proje sahibinin kararı](MASTER_15B_KARAR.md), 28 Aralık 2026 |

`m13-own-1` bu bilgisayarı kendi ağınızda öğrendi. Üniversitenin ağında olağan trafik değişir ve model çok işaretleyebilir. Bu, saldırı demek değildir; sunumda böyle söylenmelidir.

## Gereken doğrulamalar

"Tamam" yalnız bugün kanıtı olan satırlarda yazar.

| # | Ne doğrulanır? | Sınır | Durum |
|---|---|---|---|
| 1 | Alarmdan ayrılık: sekiz kuralın uyarıları gölge kapalı, açık, dolu, çökmüş ve hatalıyken aynı | Bire bir | **Tamam**, rc.11 paketinde de: 14 uyarı dört durumda aynı |
| 2 | Gölge yolu uyarı, olay veya bildirim üretemez | Koda erişimi yok | **Tamam** |
| 3 | Üçüncü günün tek sınaması | İşaretli pay ≤ %2, saatte ≤ 2, temiz yarım saatlerin ≤ %10'u, kuralların görmediği türde ≥ %80 | **Tamam**: %0; 0; 0/10; 4/4 ve 4/4 |
| 4 | Model dosyası doğru: SHA-256, girdi sözleşmesi, son gün | Biri tutmazsa yüklenmez | **Tamam**; 8 Ocak 2027 20.19'a kadar |
| 5 | Canlı puan = aynı kayıttan sonradan hesaplanan puan | Her pencerede aynı | **Tamam**: 1.079 puanın hepsi aynı, kuyruk kaybı 0 |
| 6 | Açıklama modeli gerçekten anlatıyor: adı verilen üç ölçüm olağana çekilince puan düşmeli | Artışın ≥ %40'ı kaybolmalı ve rastgele üçün en az iki katı olmalı | **Kaldı**: artışın %34,7'si; rastgele üçte %9,3 |
| 7 | Gerçek yakalamayla en az bir saat | Kuyruk kaybı 0, puan gecikmesi p95 ≤ 5 sn, bellek ≤ 384 MB, işlemci ≤ 1,5 çekirdek, yakalamada ek paket kaybı 0 | **Yapılmadı**; 6. koşul kaldığı için açılamaz |
| 8 | Süreç kapanır veya model hata verirse izleme sürer, neden ekranda yazar | Uyarılar değişmez | **Tamam**, pakette de |
| 9 | Ekran: "Araştırma, alarm değil" yazısı hep görünür; yüzde, olasılık ve alarm rengi yok | Türkçe ve İngilizce | **Tamam**, pakette, üç genişlikte ve iki dilde |
| 10 | Veri yoksa boş durum görünür; örnek veri veya kayıt canlının yerine geçmez | Hiçbir durumda | **Tamam**, pakette de |
| 11 | Yansıtılan ekranda adres, cihaz veya site adı yok | Hiç | Yapay zekâ ekranında **tamam**. İzleme ve Cihazlar sayfaları gerçek adres gösterebilir; sunumda açılmamalı |

6. ve 7. satırın sınırları yeni; bu belgede, o ölçümler yapılmadan konuldu.

## Yetki yolu: süreli araştırma izni

27 Aralık'ta kullanıcının onayıyla **yalnız altyapı** geliştirildi. Hiçbir izin açılmadı, canlı analiz başlatılmadı. Yukarıdaki 11 koşul ve sınırları değişmedi. Ayrıntı: [süreli araştırma izni](MASTER_14C_ARASTIRMA_IZNI.md).

- Yalnız **bir** model özeti, yalnız **bu** bilgisayar, yalnız araştırma amacı.
- Yöneticinin ekrandan açık onayı ve işlem kaydı. Tablet açamaz.
- 30 dakika ile 4 saat arasında süre; en geç 7 Ocak 2027 sonunda biter, modelin kendi süresi ayrıca geçerli.
- Dosya seçme veya yol yazma yok; onaysız modele dönüş yok; tek düğmeyle durdurma.
- 7. koşul için ayrı izin: model gerçek izlemede çalışır ama puanı gösterilmez ve saklanmaz.

Bu, kabul listesini değiştirmez; model "kabul edilmedi" olarak kalır ve `PINNED_MODELS` boştur.

## Sunum günü

| Durum | Ekranda gösterilecek |
|---|---|
| Üçüncü gün geçti, 1–11 tamam, onay verdiniz | Canlı analiz: gerçek puan, zaman grafiği, açıklama |
| Biri eksik | Canlı analiz "kapalı" ve nedeni; yanında **Kayıtlı analiz**: hazır kayıtta gerçek model sonuçları, "kayıt" diye etiketli |

- Canlıda hiç işaret çıkmayabilir ve grafik düz kalabilir. Olağan sonuç budur; hareket olsun diye trafik üretilmez.
- Başka kişilerin trafiği yakalanmaz. Üniversite ağında yalnız kendi bilgisayarınızın trafiği için bile ağ kurallarını önceden sorun.
- Söylenebilecek cümle: "Model son bir dakikayı bu bilgisayarın olağan davranışıyla karşılaştırıyor. Araştırma aşamasında; uyarıları sekiz kural veriyor."
- Söylenmeyecek cümle: "Yapay zekâ saldırıyı yakaladı" veya "saldırı olasılığı yüzde şu kadar."
