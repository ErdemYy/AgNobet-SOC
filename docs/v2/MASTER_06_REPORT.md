# MASTER-06 Raporu · AI kök neden, AIT pilotu, B17 ve B18

23 Aralık 2026 · Başlangıç `c89dd67` · Son SHA teslim mesajında

## Karar özeti

- **Eski modeller:** yalnız kural 2'den elendi; normal kayıtlarda izin verilen 0 olaya karşı 933 (RF) ve 114 (LightGBM). Karar yeniden üretildi ve geçerli.
- **Yeni adaylar:** lojistik model ve LightGBM, AIT akış verisiyle eğitildi. İkisi de **REJECTED**; yalın hedef sayımına ek tarama kazandırmadılar.
- **Veri ürüne uygun mu:** hayır. Akış tablosunda ürün özelliklerinin hiçbiri birebir yok (`INCOMPATIBLE`).
- **Bağımsız etiketle desteklenen sonuç: yok.** Oranların hepsi `null`.
- **B17 ve B18** kaynak kodda düzeltildi. Kurulu paket hâlâ **2.0.0-rc.4**; RC5 yapılmadı.

Belgeler: [model karşılaştırması](AI_06_MODEL_COMPARISON.md) · [veri ve özellikler](AI_06_DATA_AND_FEATURES.md) · [deney planı](MASTER_06_EXPERIMENT_PLAN.md) · [AI-02C hazırlığı](AI_02C_READINESS_M06.md) · görseller *(görsel yerel arşivde)* · [ilerleme](MASTER_06_PROGRESS.md)

## Durumlar

| Durum | Değer |
|---|---|
| RC4_PACKAGE_INTEGRITY | PASS · `7489fe90…27cc3b0` başta ve sonda aynı |
| RC4_VISUAL_ACCEPTANCE | PENDING_USER |
| B17_SOURCE | PASS (tarayıcı emülasyonu; gerçek telefon denenmedi) |
| B18_SOURCE | PASS (geçici dosya ve sahte saat; gerçek motor çalıştırılmadı) |
| B18_RC4 | **OPEN** · düzeltme pakette yok |
| AI_02B_ROOT_CAUSE | COMPLETE |
| AIT_DOCS | COMPLETE · Tstat'ın resmî sayfası okunamadı |
| AIT_PILOT | COMPLETE · yalnız iki izinli ortam |
| FEATURE_PARITY | INCOMPATIBLE · 0 EXACT |
| LABEL_QUALITY | PUBLISHER_ONLY · bağımsız değil, bazı etiketler UNKNOWN |
| TRAINING | COMPLETE bir yönde · diğer yön INSUFFICIENT_DATA (21/30) |
| FLOW_RESEARCH | REJECTED (iki aday) |
| PRODUCT_MODEL_CANDIDATE | NONE |
| AI_02C_READINESS | NOT_READY · araç hazır |
| INDEPENDENT_VALIDATION | NOT_DONE |
| V1_PARITY | PASS · 34/34 girdi, fark 0 |
| FINAL_2_INTEGRITY | PASS |
| B13_PHYSICAL | NOT_TESTED |
| B14 | UNRESOLVED |
| PHYSICAL_SHADOW | NOT_RUN |
| OPERATIONAL_ML | BLOCKED |
| PRODUCTION | NOT_APPROVED |

## B18 · Zeek bağlantı günlüğü

rc.4'te kaybolan `conn.log` boş günlük gibi görünüyordu. Artık ayrı bir **kaynak sağlığı** bilgisi var; sensörün kendi durumu değişmedi.

| Koşul | Gösterilen | Uyarı |
|---|---|---|
| Zeek kurulu değil / sensör kapalı / analiz yok | Kurulu değil / Kapalı / Kaynak yok | Hayır |
| Analiz var, bağlantı yok (sessiz ağ) | Kayıt yok | Hayır |
| Okunuyor, döndürülmüş parçalar dahil | Okunuyor | Hayır |
| Az önce okunuyordu, 30 saniyeden kısa süredir okunamıyor | Kısa kesinti | Hayır |
| Zeek yazmış, dosya artık yok | **Kayıp** | Evet |
| Dosya var, erişim yok | **Okunamıyor** | Evet |
| Zeek'in yazdığından az satır | **Eksik** | Evet |

- 30 saniye mevcut bir sözleşmeden gelmiyor; belgelenmiş bir varsayımdır.
- Uyarı alarm, sinyal veya tehdit sayısını değiştirmez. Aynı kesinti tek durumdur, yinelenmez.
- Geri dönen günlük bir kez yüklenir, kayıt kimlikleri aynı kalır. Yeniden başlatma, rol ayrımı ve durumun temizlenmesi testlidir.
- Sistem yolu, dosya adı veya hata kodu ekranda görünmez: 24 görünümde denetlendi ([ölçüm](../evidence/master-06/source-states.json)).

## B17 · Dokunma alanları

Yedi sayfa: Tanıtım, Klasik genel bakış, Canlı trafik, Sensörler, İstihbarat, Model karşılaştırma, Demo.

| Ekran | 44 px altı, önce | Sonra |
|---|---:|---:|
| 360×800 ve 390×844 TR | 20 | 0 |
| 820×1180 TR | 19 | 0 |
| 1440×900 (fare düzeni) | 158 | değişmedi |

- Kapalı bölümler de açılarak ölçüldü: dar ekranlarda 369, tablette 373 hedef; küçük, örtülü, çakışan veya taşan **0** (TR ve EN).
- Dokunma ve klavye denemeleri doğru eylemi yaptı. `ids-notify` yalnız ölçüldü; tarayıcı izni isterdi.
- Canlı ve Model sayfalarındaki bulgu, onay kutusunun ham boyutuydu; dokunulan etiket alanı zaten 44 px idi.
- B9/B16 kazanımı korundu: Canlı sayfa 390×844'te 2.978 px, değişmedi. Bazı sayfalar 20–36 px uzadı ([ölçüm](../evidence/master-06/touch.json)).

## Doğrulama

Başarısız ürün testi yok. Python hizmetleri, Windows, araştırma ve web testleri son kaynakta koştu.

| Takım | Toplanan | Geçti | Atlandı | Engelli / koşmadı |
|---|---:|---:|---:|---:|
| Vitest | 980 | 980 | 0 | 0 |
| Playwright, gerçek API | 190 | 190 | 0 | 0 |
| Windows sunucusu ve paketleme | 1.008 | 989 | 19 | 0 |
| Ana API | 279 | 278 | 0 | 1 |
| Ingest | 417 | 415 | 0 | 2 |
| Dedektör | 79 | 78 | 0 | 1 |
| Şema, korelasyon, istihbarat, ML | 223 | 218 | 2 | 3 |
| Betikler ve Node | 66 | 66 | 0 | 0 |
| Araştırma | 560 | 560 | 0 | 0 |
| **Toplam** | **3.802** | **3.774** | **21** | **7** |

- **Engelli (1):** `test_encrypted_synthetic_database_and_evidence_restore`. **Koşmadı (6):** gerçek motor testleri. İkisini de test koruması engelliyor; aşılmadı, geçmiş sayılmadı.
- TypeScript, ESLint, kontrast, `git diff --check` ve web derlemeleri temiz. Yeni araştırma dosyaları mypy'den geçiyor.
- **Ruff depo geneli geçmiyor:** 9.149 → 9.199 (0.17.5, aynı kapsam). 50 yeninin hepsi iki test dosyasında: 42 `assert`, 8 uzun satır. Ürün kodunda yeni bulgu yok ([kanıt](../evidence/master-06/ruff-delta.json)).
- Karar eşliği, `c89dd67` ile: 34 girdinin **34'üne** erişildi, fark 0 ([kanıt](../evidence/master-06/release-parity.json)).

### İlk hatalar

| Hata | Neden | Çözüm |
|---|---|---|
| Windows: 9 test | Sensör güncelleme yanıtında yeni alan yoktu | Üründe düzeltildi, B18 commit'inden önce |
| `test_the_research_component_stands_apart` | `blind_eval.py` doğrulama aracını içe aktarıyordu | Bağımlılık kaldırıldı, test gevşetilmedi (`94ecbb1`) |
| `test_package_from_empty_directory` | B18'in pakete eklediği dosya listede yoktu | Dosya adıyla eklendi (`4569951`) |
| Playwright: 45, sonra 1 hata | Boş veritabanı, ardından dedektör kaydı eksik; test hazırlığı hatası | Veri tamamlandı, 190/190 |

## Kaynak kullanımı

- **İndirme:** 46.722.704 / 55.000.000 bayt; diskte 45 MB, Git dışında.
- **Disk:** geçici test ağaçları ve ekran görüntüleri 2,3 GB, yeni web derlemeleri 406 MB. Temizlik izni olmadığı için **silinmedi**. Boş alan 18 GB'a indi.
- **Docker:** bu göreve ait iki geçici kapsayıcı durduruldu. Sayılar başlangıçla aynı: 25 kapsayıcı, 27 imaj, 24 ağ, 54 birim.
- Modeller, ham veri ve paketler Git'e eklenmedi. Push, merge, tag veya yayın yok.

## Daha fazla veri mantıklı mı?

**Bu hedefle hayır.** AIT taramaları o kadar hızlı ki yalın sayım 142 pencerenin 141'ini buluyor. Kalan altı ortam aynı aileden, aynı tür etiketle gelir; yalnız ayrılmış veriyi harcar.

## En küçük sonraki deney

Yeni veri gerekmez. `syn_repeat_share` tek sütunu, eski modeller kadar tarama buldu. Eldeki AI-02B kayıtlarında şu soru önceden sabitlenerek denenebilir:

> `attempt_targets_10m` ile `syn_repeat_share` birlikte aranınca, normal kayıtlarda 0 olayla yalın kuraldan fazla yavaş tarama bulunuyor mu?

- Eğitim yok, iki eşikli tek kural var. Eşikler yalnız kalibrasyon bölümünden seçilir.
- Durma koşulu: normal kayıtlarda tek bir olay bile elenme nedenidir.
- Sonuç yine geliştirme sonucudur; bu kayıtlar görülmüştür. Başarılı olursa bağımsız veri aramak anlam kazanır.

## Kullanıcı kararları

1. **rc.4 görsel kabulü** (inceleme *(görsel yerel arşivde)*).
2. **B17/B18 için yeni paket (RC5):** düzeltmeler ancak yeni paketle kullanıcıya ulaşır.
3. **Araştırma yönü:** önerilen küçük deney mi, yoksa AI hattını bağımsız veri bulunana kadar bekletmek mi?
