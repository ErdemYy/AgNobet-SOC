# AI-02C · Bağımsız değerlendirmeye hazırlık

23 Aralık 2026 · Durum: **NOT_READY** · Ana rapor: [MASTER_06_REPORT](MASTER_06_REPORT.md)

Değerlendirme aracı hazır ve testli. Eksik olan üç şey: elenmemiş bir aday, bağımsız etiketli yeni bir veri ailesi ve kullanıcı onayı.

## Araç

`research/ai/blind_eval.py`, MASTER-05'in etiket kuralları ve değişmeyen ölçüm kapısı (`acceptance.judge`) üzerine kuruldu.

| Adım | Ne yapar |
|---|---|
| `preflight <plan> <manifest>` | Yalnız iki tanım dosyasını okur. Etiket veya skor dosyasını açmaz, özetini almaz, var mı diye bakmaz |
| `run <plan> <manifest> <klasör>` | Ön denetim ve commit kontrolü, SHA-256, eşleştirme, tek sonuç |

- Etiketler ve skorlar ayrı dosyalardır; pencere kimliğiyle birleşir.
- Skor eşiğe eşitse işaret sayılmaz. Bilinmeyen etiket ve tamamlanmamış pencere belirsizdir. Çekimserlik, saldırı penceresinde kaçırma sayılır.
- Aynı olayın çok penceresi bir kez bulunur; fazlası tekrarlı sinyaldir. Paydası olmayan oran `null` kalır.
- Yarıda kesilen çalışma biten parçaları koruyarak sürer. Bitmiş sonuç veya başka plana ait klasör ezilmez.
- V1 sütunu bu sözleşmede yoktur; aynı pencerede V1 kararı verilmediği için `NOT_COMPARABLE` yazar.

**Reddedilenler (hepsi testli):** taslak veya commit edilmemiş plan, elenmiş aday, sabitlenmemiş eşik ya da özellik, araştırma modelinin ürün yoluna bağlanması, eğitimle aynı veri ailesi, iki tarafta aynı grup, aynı kaydın iki adla verilmesi, görülmüş veri, bağımsız olmayan etiket, izinsiz veya lisanssız kaynak, özellik eksikliği ve sırası, başka adayın skorları, ileri tarihli bilgi, saat kayması, yinelenen pencere, değişmiş dosya.

AIT V2.0, V2.1 ve Netflow v2 DOI'leri kodda tek aile olarak kayıtlıdır; başka ad yazmak bunu değiştirmez.

## Bugünkü ön denetim

[Taslak plan](../evidence/master-06/ai-02c-draft-plan.json), [manifest](../evidence/master-06/ai-02c-draft-manifest.json), [sonuç](../evidence/master-06/ai-02c-preflight.json): `NOT_READY`, `testDataOpened: false`.

- Plan taslak; onay yok ve kullanıcı adına yazılmadı.
- Aday `m06-flow-1-logistic` elenmiş.
- Altı AIT ortamının her biri için: izin yok, etiket bağımsız değil, gruplar ve dosyalar sabit değil, eğitimle **aynı aile**.

## Kalan altı AIT ortamı ne işe yarar?

harrison, santos, shaw, wardbeck, wheeler, wilson dosyalarına erişilmedi.

| Soru | Yanıtlayabilir mi? |
|---|---|
| Aynı simülasyon ailesinin başka bir ağında araştırma modeli nasıl davranır? | Evet, yalnız `FLOW_RESEARCH_ONLY` |
| Ürünün paket modeli çalışıyor mu? | Hayır; özellikler `INCOMPATIBLE` |
| Bağımsız başarı oranı | Hayır; etiket yayıncının, aile aynı |
| Model yalın sayımdan iyi mi? | Bu hedefle büyük olasılıkla hayır; sayım iki ortamda 141/142 pencereyi zaten buluyor |

**Öneri: açılmasın.** Aynı hedefle daha çok ortam aynı tavan etkisini tekrarlar ve ayrılmış veriyi boşa harcar.

## Yeni veri ailesi adayları

İki aday yayıncı ve katalog belgelerinden belirlendi. **Hiçbiri bugünkü hâliyle uygun değil**; veri indirilmedi.

| | Gotham Dataset 2025 | UNSW-NB15 |
|---|---|---|
| Kaynak | [10.5281/zenodo.14502760](https://zenodo.org/records/14502760), [makale](https://arxiv.org/abs/2502.03134) | [katalog özeti (COMIDDS)](https://fkie-cad.github.io/COMIDDS/content/datasets/unsw_nb15/); yayıncı sayfası 503 verdi, **okunamadı** |
| Kayıt noktası | Her IoT cihazı ile ağ geçidi arasında ayrı PCAP; AğNöbet'in cihaz görünümüne yakın | Tek merkezî yönlendirici |
| İstenen sınıf | Masscan ile ağ geneli TCP taraması (100, 1.000, 10.000 paket/sn), Nmap ile UDP | "Reconnaissance"; yatay tarama olup olmadığı belirsiz |
| Etiket | Yayıncıya göre test ortamı orkestrasyon günlüklerinden | IXIA üretecinin gerçek olay dosyası |
| Normal süre | 2 saat; her saldırı 1–1,5 saat | İki koşu, 16 + 15 saat; normal trafik sentetik |
| Lisans | CC BY 4.0 (Zenodo) | Doğrulanamadı |
| Boyut | Tek ZIP, 23.824.968.355 bayt (Zenodo API) | ~100 GB (katalog) |
| Asıl engel | Boş disk ~21 GB, ZIP bile sığmıyor. Tarama saldırgan makineden; izlenen cihazların tarayan mı hedef mi olduğu doğrulanmalı. Tarama yine hızlı: tavan etkisi beklenir | Boyut, lisans ve kayıt noktası |

CAM-LDS ([10.5281/zenodo.18861762](https://zenodo.org/records/18861762)) uygun değil: aynı kurumun test ortamı ve normal kullanıcı davranışı içermiyor.

## Kullanıcı kararı

Gotham için karar gerekirse sırayla: (1) yalnız belge ve üst veri incelemesi, (2) diskte yer, (3) indirme bütçesi izni. Şu an indirme önerilmiyor; önce [ana rapordaki en küçük deney](MASTER_06_REPORT.md#en-küçük-sonraki-deney).
