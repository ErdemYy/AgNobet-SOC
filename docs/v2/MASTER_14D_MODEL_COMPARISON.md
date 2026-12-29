# MASTER-14D · Üç model, kısa olaylar ve kurallarla birlikte kullanım

28 Aralık 2026 · Kanıt: [model-studies.json](../evidence/master-14d/model-studies.json), [short-events.json](../evidence/master-14d/short-events.json) · Planlar ölçümden önce kaydedildi: [modeller](../evidence/master-14d/model-studies-plan.json), [kısa olaylar](../evidence/master-14d/short-events-plan.json)

**Bu sayfadaki bütün veriler daha önce görülmüştü.** Sayılar yol gösterir, bağımsız başarı değildir. MASTER-13 ve 14'ün kararları değişmedi; kabul edilen model yok ve canlı alarmı etkileyen model sayısı 0.

## Kısa cevap

| Soru | Cevap |
|---|---|
| Hangi model neyde iyi? | **Isolation Forest:** bir bilgisayarın kendi olağanını öğrenmekte. **LightGBM:** en az yanlış işaretle, tanıdığına benzeyen zararlı trafiği bulmakta. **Autoencoder:** hiçbirinde öne çıkmadı, araştırmada kaldı |
| Kısa olaylar iyileşti mi? | **Yapay karışımlarda evet, gerçek saldırılarda hayır** |
| Kurallara katkı var mı? | Yapay karışımlarda evet: en iyi birleşim 72 yerine **101–103** (120'de). Gerçek saldırı içeren kayıtta **0** |
| Uygulamada ne değişti? | Hiçbir eşik veya karar. Bulgular yeni kayıtla sınanacak adaylardır |

## 1. Isolation Forest

| Konu | Bulgu |
|---|---|
| Dağılım kayması | Ofis bilgisayarlarında çarşamba → cuma kayması küçük: ortanca ölçümde dilimlerin %2'den azı eğitim aralığının dışında. Kaymanın büyüklüğü yanlış işareti **öngörmüyor** (sıra uyumu −0,01) |
| Normali nasıl öğreniyor? | Yarım günle eğitilen model tam günle eğitilenle benzer sıralıyor (0,87–0,99). Asıl sorun başka bir **ağa** taşınmak; ayrıntı [açıklama raporunda](MASTER_14D_EXPLAINABILITY.md) |
| Eşik kararlılığı | **Zayıf nokta burası.** Eşiği günün tek bir sıra dışı bölümü belirleyebiliyor. Eğitim gününün altı bölümünden biri çıkarılınca işaretlenen temiz pay F bilgisayarında %0,3'ten %9,1'e, C'de %1,1'den %5,9'a çıkıyor |
| Tohum | Altı bilgisayarda gördüğü karışım 82 / 68 / 69 (120'de), saatte yanlış olay 1,02 / 1,71 / 1,07 |
| Sonuç | Birden çok günle eğitmek ve eşiği günlere yaymak gerekir. Kişisel adayların iki günle eğitilmesi bu yöndedir. Eski adaylar değiştirilmedi |

Bu sayfada, temiz ikizi de işaretli olan karışım "görüldü" sayılmaz. MASTER-13'ün tabloları (101/120 gibi) bu ayıklamadan önceki sayıdır.

## 2. LightGBM

Her satırda model, sınandığı zararlı yazılımı eğitimde hiç görmedi.

| Eğitim biçimi | Görülen karışım (120) | Zararlı dilim yakalama | Saatte yanlış olay |
|---|---:|---:|---:|
| MASTER-13'teki gibi (dengeli ağırlık) | 71 | %66,8 | 0,55 |
| Ağırlıksız | 69 | %66,1 | 0,61 |
| Daha küçük ağaçlar | 68 | %66,6 | 0,54 |
| **Etiketler karıştırılmış (sızıntı denetimi)** | 16 | %0,7 | 0,16 |

- **Sınıf dengesizliği ve aşırı öğrenme:** Ağırlıklar veya daha küçük ağaçlar sonucu değiştirmiyor; asıl sorun bu değil.
- **Sızıntı:** Etiketler karıştırılınca ayırma gücü şansa iniyor (ROC-AUC 0,40–0,60). CTU kaydında eğitim diliminin kopyası 0.
- **Tür bağımlılığı:** Eğitimdekine benzeyen türlerde ROC-AUC 0,94–0,999. `torii` için yalnız **0,64**: model onu tanımıyor.
- **Bilgisayar bağımlılığı:** Temiz trafikte işaretlenen pay bilgisayara göre %0,2 ile %1,35 arasında, yaklaşık yedi kat değişiyor.
- **Uzun olay dilim sayısını şişiriyor:** Windows7AD-1'in sınama bölümündeki 247 zararlı dilimin **219'u tek bir saldırıdan**. Dilim yakalaması %70 görünürken görülen saldırı **14'te 1**. Bu yüzden dilim ve olay sonuçları hep ayrı yazılır.

## 3. Autoencoder

**Neden çok yanlış işaret veriyor?** Yanlış işaretli 912 dilimde hatanın %92'si, eğitim ortalamasından beş sapmadan uzak değerlerden geliyor; **%68'i tek bir ölçümden**: reddedilen bağlantı denemelerinin payı. Bu ölçüm eğitim gününde neredeyse hep sıfırdı, sapması çok küçük kaldı ve sıradan birkaç ret bile dev bir hataya dönüştü.

| Altı sonraki bilgisayar | Görülen karışım (120) | Saatte yanlış olay | En kötü bilgisayarda işaretli pay |
|---|---:|---:|---:|
| MASTER-13'teki gibi (12-4-12) | 56 | 2,63 | %54 |
| Uç değerler beş sapmada kesilmiş | 59 | 3,91 | %32 |
| Ortanca ve çeyreklerle ölçeklenmiş | 51 | 4,26 | %39 |
| Küçük ağ (6-2-6) | 41 | 3,51 | %22 |
| Doğrusal karşılığı | 41 | 2,84 | %52 |
| *Medyan/sapma (basit istatistik)* | **73** | **0,70** | **%2** |

Geliştirme bilgisayarlarında ölçekleme iyi görünüyordu (100'de 63), öteki altısında kayboldu. **Basit istatistik hem daha çok görüyor hem daha az yanılıyor.** Autoencoder araştırma adayı olarak kalır.

## 4. Kısa olaylar

On saniyelik puanlar aynı bırakıldı; yalnız **sonradan nasıl okundukları** karşılaştırıldı. Her okumanın eşiği aynı kuralla kondu: görülmemiş temiz eğitim puanlarının en çok %1'i üstte kalır. Olaylar: gerçek zararlı yazılım kayıtlarından kesilmiş 10, 30 ve 60 saniyelik parçalar, ofis trafiğine çevrimdışı bindirildi. Beş paketten azı olay sayılmadı.

**Isolation Forest, altı sonraki bilgisayar**

| Okuma | 10 sn'lik olay | 30 sn | 60 sn | İlk işaret (10 sn'lik olay, ortanca) | Yanlış olay / saat | Yanlış pay | Kapsam |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tek dilim (10 sn) | %48 | %49 | %55 | 7 sn | 2,87 | %1,8 | %70 |
| 30 saniye ortalaması | %37 | %48 | %54 | 17 sn | 1,53 | %1,4 | %63 |
| **60 saniye (uygulamada)** | %22 | %41 | %57 | 27 sn | 1,02 | %1,4 | %63 |
| Üstel ağırlıklı ortalama | %27 | %39 | %52 | 17 sn | 1,26 | %1,5 | %65 |
| Ani değişim | %34 | %32 | %33 | 7 sn | 1,98 | %1,3 | %69 |
| **Son üç dilimin ikisi** | **%36** | %46 | %51 | 17 sn | **0,94** | %1,2 | **%54** |
| Çok ölçekli | %45 | %47 | %54 | 7 sn | 2,09 | %2,0 | %70 |

**LightGBM, aynı bilgisayarlar** (görmediği tür): 10 saniyelik olaylarda dakika %34 (saatte 1,14 yanlış), son üç dilimin ikisi %52 (1,86), 30 saniye %62 (2,15), tek dilim %71 (3,98).

Önceden yazılan ölçüt: 10 saniyelik olaylarda en az 10 puan fazla **ve** saatte en çok 1 yanlış olay fazla.

| Okuma | Isolation Forest (iki grup) | LightGBM (tek grup) | Autoencoder (iki grup) |
|---|---|---|---|
| **Son üç dilimin ikisi** | **Tuttu** | **Tuttu** | Tutmadı |
| 30 saniye | Tuttu | Tutmadı (1,01 fazla) | Tutmadı |
| Ani değişim | Tuttu | Tutmadı | Tutmadı |
| Üstel ağırlık | Tutmadı | Tuttu | Tutmadı |
| Tek dilim, çok ölçekli | Tutmadı | Tutmadı | Tutmadı |

- **Aday: son üç dilimin ikisi.** Bedeli daha dar kapsam: üç ardışık ölçüm ister, zamanın %63'ü yerine %54'ünde konuşur.
- Sekiz kural bu kısa parçaların **hiçbirinde** yeni bir şey söylemedi. Kurallar daha uzun kanıt ister.
- **Maliyet önemsiz:** puan başına 0,2–8 mikrosaniye, bellekte en çok 60 sayı. Modelin kendisi yaklaşık 200 mikrosaniye sürer.

### Gerçek saldırılarda

Windows7AD-1'deki saldırılara (ortanca süre 10 saniye) aynı okumalarla yeniden bakıldı. Burada tek işaret yeterli sayıldı; kaydın asıl sonucunda üç işaret gerekiyordu.

| | Dakika (uygulamada) | Tek dilim | Son üç dilimin ikisi |
|---|---|---|---|
| LightGBM, 22 saldırı | 3 · saatte 0,47 yanlış | 3 · 1,54 | 4 · 1,67 |
| Isolation Forest, 14 saldırı | 1 · 0 | 1 · 0 | 1 · 0 |
| Autoencoder, 14 saldırı | 0 · 0 | 0 · 0,02 | 0 · 0 |

**MASTER-14 raporunda "bu kısa olaylar büyük olasılıkla ortalamada kayboluyor" yazıyordu. Bu açıklama tutmadı.** Ortalama kaldırılınca da görülmüyorlar: o on saniyeler bu 22 ölçümde olağandan farklı görünmüyor. Eksik olan pencere değil, bilgi. Çoğu dosya paylaşımı (SMB) üzerinden tek tük bağlantılardır.

## 5. Kurallar ve modeller birlikte

Altı bilgisayar, 120 yapay karışım, üç tohumun aralığı. Puanların ortalaması alınmadı; her model kendi eşiğiyle konuştu. Aynı anda birkaç gözlemcinin gördüğü olay **bir kez** sayıldı.

| Kim? | Görülen karışım | Kurallara eklenen yanlış olay / saat | Temiz ikizi de işaretli |
|---|---:|---:|---:|
| Sekiz kural | 72 | – | – |
| Isolation Forest | 68–82 | | %17–33 |
| LightGBM | 66–73 | | %27–32 |
| Autoencoder | 48–64 | | %33–50 |
| Kurallar + Isolation Forest | 94–96 | 0,99–1,69 | %17–33 |
| Kurallar + LightGBM | 93–96 | 0,38–0,43 | %27–32 |
| Kurallar + Autoencoder | 86–90 | 1,98–3,05 | %33–50 |
| Kurallar + üç model, herhangi biri | 106–108 | 2,63–4,02 | %63–73 |
| **Kurallar + en az iki modelin aynı anda işareti** | **101–103** | **0,51–0,94** | **%6,7** |

Önceden yazılan "değer" ölçütünü (en az 12 fazla karışım, saatte en çok 1 yanlış olay fazla, temiz ikizlerin en çok %10'u işaretli) üç tohumda da yalnız **son satır** tuttu. Yanlış olay hem kuralların her konuşmasına hem yalnız yeni uyarılarına göre sayıldı; tabloda ikisinin aralığı var.

Üç modelin ayrı ayrı gördüğü olay listesi kanıt dosyasındadır. İlk tohumda 120 karışımın 22'sini dört gözlemci de gördü, 34'ünü yalnız modeller gördü, 14'ünü kimse görmedi.

**Gerçek saldırılı kayıtta** (Windows7AD-1, sınama bölümü, 14 saldırı) kurallar 13'ünü planlanan cömert sayımla gördü; hiçbir model veya birleşim 14.'yü eklemedi. "İki model aynı anda" yolu orada saatte 0 yanlış olay ekledi. Yani zararsız, ama yararı gerçek saldırıda gösterilmiş değil.

Bu birleşim yalnız araştırma kodundadır. Uygulamadaki kayıtlı oynatma, kuralların ve modellerin aynı andaki işaretlerini yan yana gösterir; hiçbiri alarm üretmez.

## Yeniden üretim

```powershell
$env:PYTHONPATH = '.'
.\.venv-agnobet\Scripts\python.exe -m research.ai.model_studies together     # ~20 sn; forest, boosted, reconstruction, again
.\.venv-agnobet\Scripts\python.exe -m research.ai.short_events prepare       # birkaç kez, hazır olana kadar
.\.venv-agnobet\Scripts\python.exe -m research.ai.short_events measure isolation_forest
```
