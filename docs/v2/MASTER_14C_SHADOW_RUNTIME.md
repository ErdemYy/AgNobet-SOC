# MASTER-14C · Canlı gölge analiz altyapısı

27 Aralık 2026. **Altyapı hazır, içinde model yok.** `PINNED_MODELS` boştur; hiçbir model canlıda çalışmaz. Aşağıdaki her şey kayıtlı trafikle ve birim testleriyle doğrulandı, canlı ağda denenmedi.

Temel: [AI-03 raporu](MASTER_AI03_REPORT.md). Sözleşme aynı kaldı (`agnobet-shadow-v1`); yalnız yeni alanlar eklendi, eski sunucu da okunur.

## Akış

```
yakalama → sekiz kural → uyarılar            (değişmedi)
        ↘ maskeli başlık alanları → sınırlı kuyruk → ayrı süreç → 10 sn pencere → puan
                                                                    ↓
                                    bellekteki sonuç deposu → GET /api/v1/ml/shadow → ekran
```

Gölge yolu uyarı, olay veya bildirim üretemez: uyarı koduna erişimi yoktur ve bu bir testle korunur. Kurallarla karşılaştırma için sunucu ona yalnız kuralların uyarı zamanlarını okutur.

## İstenen parçalar

| Parça | Nasıl çalışır | Bu görevde |
|---|---|---|
| Canlı pencereler | 10 saniye; puan son bir dakikanın ortalaması, en az 3 pencere | Aynı |
| Uygunluk kontrolü | Özet, girdi sözleşmesi, sıra, tür, sınır | **Yeni:** onayın son günü (`notAfter`) ve modelin kendi olağan düzeyini olağan bulması |
| Güvenli yükleme | Sayı tablosu; kod çalıştıran biçim yok, en çok 32 MB | Aynı |
| Asenkron çıkarım | Ayrı süreç; yakalama hiç beklemez | Aynı |
| Kuyruk | 20.000 gözlem; dolarsa düşer, sayılır ve boşluk işaretlenir | Aynı |
| Bellek bütçesi | 384 MB, işletim sistemi uygular | Kullanım artık gösteriliyor |
| İşlemci bütçesi | — | **Yeni:** en çok 1,5 çekirdek ve normalin altı öncelik. Windows sınırı uygulamazsa süreç hiç başlamaz |
| Zaman aşımı | Cevap için 7 saniye, başlangıç için 15 | **Yeni:** üst üste 6 kez 500 ms'yi aşan model bırakılır |
| Model hatası | — | **Yeni:** üst üste 6 hata veren model bırakılır, ötekiler sürer |
| Sonuç deposu | Yalnız bellekte, oturum başına son 360 pencere | **Yeni:** model ve cihaz başına zaman çizgisi, işaretlenen bölümler, ölçülen farklar |
| Arayüze iletim | 5 saniyede bir okunur | **Yeni:** `series`, `rulePeriods`, `resources`, `evaluatedAt`, `contributions` |
| Oturum yalıtımı | Her oturumda yeni süreç, yeni maske anahtarı, boş depo | Zaman çizgisi için de sınandı |
| Başlatma ve durdurma | Yalnız yönetici, onay kutusuyla; yönetici çıkınca kapanır | Aynı |

Süreç çökerse o oturumda yeniden başlatılmaz; neden ekranda yazar, izleme sürer.

## Açıklama: hangi ölçüm farklıydı?

| Model | Yöntem |
|---|---|
| LightGBM | Olağan düzeye göre tam Shapley payı (log-olasılık oranı üzerinde) |
| Isolation Forest | Aynı yöntem, yol uzunluğu üzerinde: yolu kısaltan ölçüm puanı yükseltir |
| Autoencoder | Her ölçümün yeniden kurma hatası |
| Medyan/sapma | Her ölçümün olağan düzeye uzaklığı |

Ekranda en çok üç ölçüm yazar. Bir fark ancak ölçülmüşse ve yeterince büyükse cümle olur: olağan sapmanın en az bir katı; olağan düzeyi hiç oynamayan ölçümde payda 10 puan, sayıda 1.

**Açıklamayı sınadık.** Adı verilen üç ölçümü olağan düzeye çekince puandaki artışın ne kadarı kayboluyor?

| Model | İşaretli pencere | Yeni yöntem | Eski yöntem (en uzak üç) | Rastgele üç |
|---|---|---|---|---|
| LightGBM | 363 | 1,46 | −0,01 | 0,21 |
| Autoencoder | 193 | 0,63 | 0,24 | 0,11 |
| Isolation Forest | 238 | 0,44 | 0,14 | 0,10 |
| Medyan/sapma | 181 | 0,75 | 0,75 | 0,09 |

LightGBM'de 1'in üstü, puanı düşüren ölçümler yerinde kaldığı içindir. Eski yöntem LightGBM'in puanını hiç açıklamıyordu; **kayıtlı analiz ekranı da artık yeni yöntemi kullanır.** Bu sınama açıklamayı modele karşı ölçer; trafiğin nedenini göstermez. Kanıt: `docs/evidence/master-14/shadow-explain.json`.

## Çevrimdışı uçtan uca deneme

Beş hazır kayıt, dört araştırma modeliyle gerçek gölge yolundan geçirildi (`python -m research.ai.shadow_offline run`). Modeller yalnız bu denemede, elle verildi.

- 20 koşunun 20'sinde her pencerenin puanı ve işareti, kayıtlı analizinkiyle **aynı**.
- İşaretlenen bölümlerin açıklamaları da aynı. Kuyruk kaybı 0; puan verilen her pencerenin açıklaması var.
- Dört model birlikte en çok 51 MB bellek ve kayıt başına 1,8–3,2 saniye işlemci süresi kullandı (kayıtlar 45 dakikalık).

Bu sayılar **canlı kapasite ölçümü değildir**; deneme sizin kaydınızın yanında, düşük öncelikle koştu. Kanıt: `docs/evidence/master-14/shadow-offline.json`.

## Süreli araştırma izni

Kabul edilmemiş tek bir modeli sınırlı süreyle çalıştırabilen, varsayılanı kapalı izin: [ayrı belge](MASTER_14C_ARASTIRMA_IZNI.md). Kabul listesini değiştirmez.

## Ana motor korunuyor mu?

Sekiz kuralın uyarıları şu durumların hepsinde bire bir aynı çıktı: gölge kapalı, açık, kuyruk dolu, süreç çökmüş, model hata veriyor, model bırakılmış.

## Bilinen sınırlar

- Gerçek yakalamayla birlikte hiç çalıştırılmadı. İlk canlı deneme ayrı izin ister.
- Karşılaştırma son 360 pencereyi kapsar (kesintisiz trafikte bir saat).
- Kişisel bir modelin (`m13-own-1` gibi) onay yolu henüz kararlaştırılmadı. Kod, özetle sabitlenmiş ve son günü yazılı bir onay bekler; dosya yolu vererek model yükleme yoktur ve eklenmemelidir.
