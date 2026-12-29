# AğNöbet 2.0 · MASTER-14D raporu

28 Aralık 2026 · Dal `master-14d/ai-improvements` · Aday paket `2.0.0-rc.12`

## Kısa sonuç

- **Kayıtlı trafik artık uygulamanın içinde gerçek hızında oynuyor** ve üç model ile sekiz kuralı aynı anda gerçekten çalıştırıyor.
- **Açıklama sorununun nedeni bulundu.** İlk kişisel model başarısız kaldı ve öyle kalacak. Daha kolay açıklanan ikinci bir aday hazır; kararı için sizin başlatacağınız **yeni bir günlük kayıt** gerekiyor.
- **Canlı yapay zekâ puanı bugün gösterilemez.** Onaylı model yok, `PINNED_MODELS` boş, uyarıları yalnız sekiz kural veriyor.
- Kurallara ve modellere birlikte bakmak **yapay** karışımlarda belirgin kazandırdı (120'de 72 yerine 101–103), **gerçek saldırılı kayıtta hiç kazandırmadı.**

## On soru

| Soru | Cevap |
|---|---|
| **1. Açıklama sorunu neden çıktı?** | Hesap hatası değil. Puanı birbirine benzeyen 22 ölçüm birlikte yükseltiyor; en iyi üçlü bile artışın %36,1'ini açıklayabiliyor. Ayrıca model ev bilgisayarını öğrendi, sınama ofis kayıtlarındaydı ve oradaki 22 ölçümün ortalama 6,7'si modele yabancıydı |
| **2. Yeni yöntemler ne kazandırdı?** | Aynı modelde neredeyse hiçbir şey (%34,7'den en çok %36,1'e). Ölçümleri sadeleştirilmiş ikinci adayda **%66,0**; ama daha önce görülmüş veride ve daha az yakalama pahasına (40 karışımda 21 yerine 16) |
| **3. Hangi ölçütler geçildi?** | Canlı gösterimin 11 koşulundan **9'u**. 6. koşul kaldı, 7. ölçülmedi. [Tablo aşağıda](#on-bir-koşul) |
| **4. Canlı yapay zekâ gösterilebilir mi?** | **Bugün hayır.** Yalnız ikinci aday yeni günde geçer, 6. koşulu tutar ve bir saatlik gerçek ölçüm de geçerse, en geç 7 Ocak 2027 sonuna kadar |
| **5. Hangi model neyde iyi?** | **LightGBM** en az yanlışla, tanıdığına benzeyen zararlı trafiği buluyor. **Isolation Forest** bir bilgisayarın kendi olağanını öğreniyor. **Autoencoder** öne çıkmadı; basit bir istatistik ondan iyi |
| **6. Kısa olaylar iyileşti mi?** | Yapay karışımlarda **evet**: "son üç dilimin ikisi" okuması 10 saniyelik olayların %22 yerine %36'sını gördü, yanlış işaret artmadı. Gerçek kısa saldırılarda **hayır**; o anlar bu ölçümlerde olağandan farklı görünmüyor |
| **7. Kayıtlı oynatma çalışıyor mu?** | **Evet.** 1x–10x, duraklatma ve ileri gitme sonucu değiştirmiyor; pakette de denendi |
| **8. Modeller kurallara ne katıyor?** | En iyi birleşim "kurallar + en az iki modelin aynı anda işareti": yapay karışımda 29–31 fazla, saatte 0,5–0,9 fazla yanlış olay. Gerçek saldırılı kayıtta **0 fazla**. Yalnız araştırma kodunda |
| **9. 6 Ocak'ta ne göstereceğim?** | [Adım adım aşağıda](#6-ocak-sunumu) |
| **10. MASTER-12 ile birleşmeye hazır mı?** | Teknik olarak kolay: yalnız iki dosya çakışıyor, çözümleri yazılı. Birleşmiş kod henüz **denenmedi**. Öneri: sunumdan sonra. [Not](MASTER_14D_INTEGRATION_HANDOFF.md) |

Ayrıntılar: [açıklama](MASTER_14D_EXPLAINABILITY.md) · [modeller, kısa olaylar, kurallarla birlikte](MASTER_14D_MODEL_COMPARISON.md) · [oynatma](MASTER_14D_REPLAY.md) · [testler ve paket](MASTER_14D_TEST_REPORT.md)

## Yeni ekran

**Yapay zekâ → Kayıtlı analiz.** Bir kayıt seçilir, **Oynat** denir. Model adı ve durumu, puan ile eşik, zaman grafiği, işaretlenen anlar, sekiz kuralın aynı andaki uyarıları ve en çok iki kısa Türkçe cümle görünür. Üstte hep "Kayıtlı trafik · Gerçek model analizi · Şu anki trafiğiniz değil" yazar. Teknik ayrıntı kapalı bölümdedir. Türkçe ve İngilizce; telefon, tablet ve masaüstünde denendi.

## On bir koşul

Canlı araştırma gösteriminin koşulları ve sınırları **değişmedi**. Kanıtlar rc.12 paketi ve bu kodla yeniden üretildi; hepsi `%LOCALAPPDATA%\AgNobet\research-live\checks.json` içindedir. Uygulama durumu yazıdan değil, her açılışta bu sayılardan hesaplar.

| Koşul | Amacı | Sınır | Durum | Ölçüm | Kanıt | Eksik iş |
|---|---|---|---|---|---|---|
| 1. Uyarılar değişmez | Araştırma puanı açıkken sekiz kural aynı kararı vermeli | Sıfır fark | **Tamam** | 11 test, 0 hata | `checks.json` → `alarms_unchanged` | Yok |
| 2. Uyarıya yol yok | Model puanı alarm tarafına hiçbir yoldan ulaşmamalı | Sıfır yol | **Tamam** | 2 test, 0 hata | `no_way_to_an_alert` | Yok |
| 3. Görülmemiş gün | Model, hiç görmediği olağan bir günde sakin kalmalı, eklenen olayı görmeli | İşaret ≤ %2; ≤ 2 olay/saat; temiz yarım saat ≤ %10; olay ≥ %80 | **Tamam** | %0; 0/saat; 0/10; 4/4 ve 4/4 | `third_day`; [MASTER-14 raporu](MASTER-14_FINAL_REPORT.md) | İkinci aday için yeni gün |
| 4. Model dosyası | Yalnız kayıtlı, değişmemiş ve süresi dolmamış dosya | SHA-256, biçim ve son gün uymalı | **Tamam** | Üçü de uyuyor; son gün 8 Ocak 2027 20.19 | `checks.json` → `model` | Yok |
| 5. Aynı puan | Canlı yol, çevrimdışı hesapla aynı puanı vermeli | 0 fark | **Tamam** | 5 kayıt, 1.079 puan, 0 fark | `same_score` | Yok |
| 6. Açıklama | Adı verilen üç ölçüm puan artışını gerçekten anlatmalı | ≥ %40 ve rastgele üçlünün ≥ 2 katı | **Kaldı** | %34,7; rastgele %9,3; 707 işaretli dilim | `explanation`; [açıklama raporu](MASTER_14D_EXPLAINABILITY.md) | Bu model geçemez. İkinci aday yeni günde sınanmalı |
| 7. Gerçek izleme | Bir saat gerçek trafikte yetişmeli, izlemeyi aksatmamalı | Kuyruk ve paket kaybı 0; gecikme (p95) ≤ 5 sn; ≤ 384 MB; ≤ 1,5 çekirdek | **Ölçülmedi** | Yok | Ölçüm yapılınca oluşur | 6. koşul tutmadan izni açılmaz; siz başlatırsınız |
| 8. Hata zararsız | Model bozulursa izleme sürmeli | 0 hata | **Tamam** | 6 test, 0 hata | `failure_is_harmless` | Yok |
| 9. Araştırma etiketi | Ekran bunun kabul edilmemiş bir model olduğunu hep söylemeli | 0 hata | **Tamam** | 8 test, 0 hata | `labelled_as_research` | Yok |
| 10. Yerine veri konmaz | Puan yoksa boş kalmalı; kayıt veya örnek puan canlı gibi görünmemeli | 0 hata | **Tamam** | 7 test, 0 hata | `nothing_stands_in` | Yok |
| 11. Adres yok | Puanla birlikte adres veya port verilmemeli | 0 hata | **Tamam** | 2 test, 0 hata | `no_address` | Yok |

Eksik işler:

1. **Dördüncü gün (siz başlatırsınız).** 7 Ocak'a kadar bir günde en az 10 geçerli yarım saat, yaklaşık 5–6 saat olağan kullanım. `AgNobet-kits\MASTER-14D\1_DORDUNCU_GUN_KAYDI.cmd`; Windows onayından sonra **E** yazınca başlar. Bitince `2_KAYITTAN_SONRA_SINA.cmd`: ikinci adayı **bir kez** sınar.
2. **Geçerse:** `research_permit tests` ve `make` bu adayla yinelenir; 3–6. koşulların yeni sayıları çıkar. Geçmezse kapı kapalı kalır.
3. **Bir saatlik gerçek ölçüm (7. koşul, siz başlatırsınız).** Yalnız öteki on koşul tamamsa açılır: Yapay zekâ → Canlı analiz → Araştırma gösterimi → Ölçüm izni, sonra İzleme'den üç kez 30 dakikalık oturum. Puan gösterilmez; kuyruk ve paket kaybı, gecikme, bellek, işlemci yazılır.

Hiçbir izin açılmadı, fiziksel yakalama başlatılmadı. İzin süreli kalır, uygulama yeniden açılınca kendiliğinden açılmaz.

## 6 Ocak sunumu

`AgNobet-kits\MASTER-14D\AGNOBETI_AC.cmd` ile açın.

| Sıra | Ekran | Ne yapın, ne söyleyin? |
|---|---|---|
| 1 | İzleme ve Tehditler | "Uyarıları sekiz açık kural veriyor. Yapay zekâ bu kararlara karışmıyor." |
| 2 | Yapay zekâ → **Kayıtlı analiz** | **Hide and Seek karışımı**, hız **10x**, model **Isolation Forest**. 15. dakikanın hemen ardından (oynatmada yaklaşık 1,5 dakika) puan eşiği geçer ve nedeni yazar. "Model şu anda gerçekten hesaplıyor. Trafik hazır bir kayıttır; zararlı bölüm sonradan eklendi." |
| 3 | Aynı ekranda model değiştirin | "Üç yöntem aynı ana farklı bakıyor." |
| 4 | **Normal ofis trafiği 2** | "Temiz trafikte de yanılıyorlar." Isolation Forest 125 puanın 10'unu işaretler |
| 5 | Canlı analiz → **Araştırma gösterimi** | "Modeli açmadan önce 11 koşul yazdık. Dokuzunu geçti, birinde kaldı; sınırı değiştirmedik." |
| 6 | PDF rapor | Açıklama ve birleşim grafikleri |

**Söylemeyin:** "Yapay zekâ saldırıyı yakaladı", "saldırı olasılığı yüzde şu", "canlı ağımızda çalışıyor".

**Önceden**

- **Bu bilgisayarla sunun.** Modeller ve kayıtlar pakette yoktur, yalnız burada durur.
- **Ağır programları kapatın** (oyun motoru, çok sekmeli tarayıcı). Boş bellek yaklaşık 2 GB'ın altına inince uygulama kendini korumak için kapanır; bu paket denenirken birkaç kez oldu. Açılıştan önce en az 4 GB boş bellek olsun.
- En geç 5 Ocak'ta 2. sırayı bir kez baştan sona deneyin.
- İzleme ve Cihazlar sayfaları gerçek adres gösterebilir; yansıtmadan önce bakın.

## Bilinen sınırlar

- Karşılaştırmaların hepsi **daha önce görülmüş** veridedir. Yol gösterir, başarı kanıtı değildir.
- Karışımlar yapaydır: 2018–2019 tarihli küçük cihaz zararlıları ofis trafiğine sonradan eklendi. Bağımsız gerçek kayıt tek laboratuvardan iki sanal bilgisayardır.
- Kişisel modeller ve eğitildikleri günler 8 Ocak 2027 20.19'da silinir; süre uzatılmadı.
- Modellerin eşiği tek bir güne duyarlı; daha çok günle eğitmek gerekir.
- Canlı ağda hız ve paket kaybı ölçülmedi.

## Korunanlar

`C:\Datasets`, kişisel kayıtlar, saklama süreleri, eğitilmiş modeller, Final-2 mührü, `master-12` dalı, eski paketler, masaüstü kısayolu ve diğer projeler olduğu gibi duruyor. Veri indirilmedi, trafik üretilmedi, yakalama başlatılmadı; push, birleştirme, etiket veya yayın yapılmadı.
