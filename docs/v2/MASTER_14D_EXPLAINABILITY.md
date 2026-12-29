# MASTER-14D · Açıklama sorunu: neden, denenen yollar, sonuç

28 Aralık 2026 · Dal `master-14d/ai-improvements` · Kanıt: [explain-audit.json](../evidence/master-14d/explain-audit.json), [explain-methods.json](../evidence/master-14d/explain-methods.json), own-second-plan.json, own-second-seen.json

## Kısa cevap

- **MASTER-14'ün sonucu değişmedi: ilk kişisel model (`m13-own-1`) 6. koşulda kaldı.** %40 sınırı ve en çok üç ölçüm kuralı aynıdır.
- **Neden hesap hatası değil, modelin kendisi.** Puanı birbirine benzeyen 22 ölçüm birlikte yükseltiyor. Olası 1.540 üçlünün **en iyisi** bile bu kayıtlarda artışın %36,1'ini açıklıyor. Bu modelle, bu kayıtlarda, üç ölçümlü hiçbir yöntem ortalamada %40'a ulaşamaz.
- **Birbirine benzeyen ölçümleri çıkarılmış yeni bir aday** (`m14d-own-2`, 10 ölçüm) aynı değişmemiş araçla **%66,0** aldı. Bu, **daha önce görülmüş veride** bir geliştirme sonucudur; kabul sayılmaz.
- Yeni adayın kararı için yeni bir **dördüncü gün** gerekir. Bedeli de var: 40 yapay karışımda 21 yerine 16'sını gördü.

"6. koşul" ve "7. koşul", canlı araştırma gösteriminin on bir koşulundan ikisidir ([liste](MASTER_14C_AKADEMIK_GOLGE.md)). Deneylerin kendi K1–K7 ölçütleriyle karıştırılmamalıdır: orada K6, kuralların görmediği bir türü yakalamak demektir.

## 1. Ölçü ne soruyor?

Model bir dilimi işaretleyince ekran en çok üç ölçüm söyler. Bu üçü olağan değerlerine çekilince, puanın "bütün ölçümler olağan" düzeyinin üstündeki artışından ne kadarı kayboluyor? En az %40 ve rastgele üç ölçümün en az iki katı olmalı. MASTER-14'te 707 işaretli dilimde sonuç %34,7 (rastgele %9,3) idi. Bu sayı yeni kodla birebir yeniden çıktı.

## 2. Denetimde bakılanlar

| Soru | Bulgu |
|---|---|
| Hesap doğru mu? | **Doğru.** Hızlı hesap ile bütün birleşimleri tek tek deneyen hesap aynı sonucu veriyor; puanla fark 0 |
| Tavan | En iyi üçlü %36,1; kullanılan yöntem %34,7. Yöntem tavana çok yakın |
| Birlikte hareket eden ölçümler | 22 ölçümün 13'ünün, sıra uyumu 0,7 veya üstünde bir eşi var (saniyedeki paket ve bayt 0,98). Orman payı eşler arasında bölüştürüyor |
| Karşılaştırma noktası | "Bütün ölçümler olağan" dilimi neredeyse hiç yaşanmıyor: puanı eşiğin 0,70'i, sıradan dilimlerin ortancası 0,81. Yani "artışın" yaklaşık **%29'u sıradan her dilimde de var** ve hiçbir açıklama onu bir nedene bağlayamaz |
| Ortam farkı | Temiz ofis dilimlerinde 22 ölçümün ortalama **6,66'sı**, modelin öğrendiği %1–99 aralığının dışında. Kendi eğitiminde bu 0,31. En yabancı olanlar: uzun bağlantı payı, UDP payı, saniyedeki bayt ve paket |
| Normal ofis dilimleri neden işaretli? | Bu yüzden: model yalnız ev bilgisayarını biliyor. İki temiz ofis kaydında 208'de 109 ve 125'te 65 dilimi işaretledi. Bunlar ofis için yanlış, model için gerçekten yabancı |
| Kendi ortamında | Aynı model kendi 2. gününün karışımlarında üç ölçümle %41,3 (tek dilim) ve %40,1 (dakika) açıklıyor |
| Eksik ölçümler | Ölçülmemiş (sessiz) bir girdi, bakılan kümelerde en çok 6 dilimde neden diye söylenmiş; sonucu etkileyecek kadar değil |
| Ekranla sınama aynı mı? | **Değildi.** Sınama tek dilimi ölçüyor, ekran ise bir dakikanın ortalamasını açıklıyor. Dakika için sonuç %28,8. Eski sayı modele karşı sert değil, **iyimserdi** |

Son bulgu geçmiş kararı değiştirmez (zaten kalmıştı). Yeni adayın planı bu yüzden ekranda görünen **dakikayı** da sınar.

## 3. Yöntemler yan yana

Aynı işaretli dakikalar, aynı ölçü. İlk iki sütun kişisel model, ötekiler ofis modelleridir. Tek sayı: açıklananlar olağana çekilince kaybolan artış payı.

| Yöntem | Kişisel, ofis | Kişisel, kendi günü | Isolation Forest (ofis) | Autoencoder (ofis) | LightGBM (ofis) |
|---|---:|---:|---:|---:|---:|
| Üç ölçüm, tam Shapley (uygulamada) | %29,0 | %40,0 | %40,6 | %63,0 | %146 |
| Üç ölçüm, karşı-olgusal (en iyi üçlü) | %29,7 | %40,3 | %42,9 | %77,4 | %150 |
| Üç ölçüm, gerçek dilimlerden arka plan | %28,4 | %36,1 | %40,4 | denenmedi | %109 |
| Üç ölçüm, olağandan uzaklık | %16,9 | %15,0 | %13,4 | %25,6 | −%1 |
| Rastgele üç ölçüm | %8,8 | %8,4 | %9,2 | %13,9 | %21,6 |
| **En çok iki davranış grubu** | **%57,7** | **%73,9** | **%60,3** | **%84,4** | **%159** |
| Aynı sayıda rastgele ölçüm | %33,7 | %37,1 | %35,7 | %44,7 | %64,5 |
| Rastgele iki davranış | %25,9 | %28,2 | %28,6 | %36,7 | %47,9 |

%100'ün üstü, puanın olağan düzeyin de altına inmesidir. Autoencoder için arka planlı hesap çok pahalıydı, koşulmadı.

- **Karşı-olgusal** açıklama yalnız autoencoder'da belirgin kazandırıyor. Kişisel modelde tavan zaten orada.
- **SHAP ve ağaç açıklaması:** kullanılan yöntem zaten tam ağaç Shapley hesabıdır. Yaklaşık SHAP veya LIME eklemek daha iyi değil, daha belirsiz sonuç verirdi.
- **En yakın normal dilime benzetme** sayısal olarak bozuk çıktı (paydası sıfıra yaklaşıyor) ve bırakıldı.
- **Davranış grupları:** 22 ölçüm altı davranışa ayrıldı (trafik miktarı, yön, denenen hedefler, bağlantılar, yanıtlar, protokol). Bu **ayrı bir araştırma sorusudur**: iki davranış üçten çok ölçüm içerir, bu yüzden 6. koşulun yerine **geçmez**. Aynı sayıda rastgele ölçümden belirgin biçimde iyidir.

## 4. İkinci aday: daha az ama birbirine benzemeyen ölçümler

Plan sınamadan önce kaydedildi (`5998b02`). Eğitim: 1. ve 2. gün, 2.393 dilim. Sıra uyumu 0,5 ve üstünde olan ölçümlerden biri bırakıldı; geriye 10 ölçüm kaldı. Üçüncü gün daha önce ilk modelle görüldüğü için sonuç **geliştirme** sonucudur.

| | `m13-own-1` | `m14d-own-2` |
|---|---:|---:|
| 3. gün, temiz trafikte işaret | 0 | 0 |
| 3. gün, görülen yapay karışım (40) | **21** | 16 |
| 3. gün, üç ölçüm, dakika (rastgele) | %37,7 (%7,9) | **%69,1** (%22,3) |
| Ofis kayıtları, **6. koşulun kendi aracı** (rastgele) | **%34,7** (%9,3) · kaldı | **%66,0** (%11,7) · sınırın üstünde |
| Ofis kayıtları, dakika (rastgele) | %29,0 (%8,8) | %57,9 (%24,8) |

- Yeni aday `mirai` karışımlarını artık görmüyor (ilk yarım saatte 4/4 iken 0). Daha açık konuşan model daha az şey gördü. İki sonuç birlikte anlatılmalıdır.
- Aday donduruldu; eğitildiği günlerle birlikte **8 Ocak 2027 20.19'da silinir**. Bu süre değişmedi.

## 5. Kabul için ne gerekiyor?

1. Yeni bir günde, 7 Ocak'a kadar, en az 10 geçerli yarım saat kayıt (yaklaşık 5–6 saat). Yalnız siz başlatırsınız: `AgNobet-kits\MASTER-14D\1_DORDUNCU_GUN_KAYDI.cmd`.
2. Tek sınama: `2_KAYITTAN_SONRA_SINA.cmd`. Sonuç ne olursa olsun saklanır.
3. Geçerse `research_permit make`; ancak o zaman bir saatlik gerçek ölçüm (7. koşul) sizin düğmenizle açılabilir.

Geçmezse kapı kapalı kalır. İlk modelin sonucu iki durumda da başarısızdır.

## Yeniden üretim

```powershell
$env:PYTHONPATH = '.'
.\.venv-agnobet\Scripts\python.exe -m research.ai.explain_audit run
.\.venv-agnobet\Scripts\python.exe -m research.ai.explain_methods run
.\.venv-agnobet\Scripts\python.exe -m research.ai.own_second check
```
