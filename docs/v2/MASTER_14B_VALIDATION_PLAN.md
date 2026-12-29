# MASTER-14B · Bağımsız doğrulama planı

> **27 Aralık akşamı:** İki kaynak da bu plana göre birer kez ölçüldü. Sonuç: [nihai rapor](MASTER-14_FINAL_REPORT.md). Aşağısı ölçümden **önce** yazıldı.

27 Aralık 2026. **Henüz hiçbir bağımsız veri indirilmedi ve hiçbir model bu planla ölçülmedi.** Bu belge, veri gelince neyin nasıl ölçüleceğini önceden yazar. Kod hazır ve uydurma kayıtlarla denendi.

- Kod: `research/ai/independent.py` (uygunluk), `independent_eval.py` (ölçüm), `independent_report.py` (Türkçe tablo)
- Sabit koşullar: `docs/evidence/master-14/independent-plan-template.json`
- Veri kümesi seçimi: [MASTER_14B_DATASET_REVIEW.md](MASTER_14B_DATASET_REVIEW.md)
- Birden çok bilgisayarın ortak kararı: `independent_set.py`, [altı bilgisayar koşulu](MASTER_14B_ALTI_BILGISAYAR.md)
- İndirme ve ayıklama: `independent_fetch.py`, kayıt sonrası sıra

## Kural: her kaynağa bir kez bakılır

Ölçüm ancak şunların hepsi doğruysa başlar:

1. Koşullar şablonu ve o kaynağın planı Git'te kayıtlı ve değişmemiş.
2. Dosyaların boyutu ve SHA-256 özeti plandakiyle aynı.
3. Kaynak uygunluk denetiminden `COMPATIBLE` almış.
4. Kod, dondurulmuş LightGBM dosyaları ve koşullar plandakiyle aynı.
5. Aynı dosyalar daha önce ölçülmemiş. Başka ad altında ölçülmüşse de reddedilir.

İlk sonuç saklanır, üstüne yazılamaz. Koşu yarıda kesilirse yalnız **aynı planla** yinelenebilir. Bu kilit yanlışlığa karşıdır; yerel dosyaları bilerek silen birini durduramaz.

## Hangi model nasıl ölçülür?

| Model | Eğitim | Eşik | Nerede ölçülür |
|---|---|---|---|
| **LightGBM** (öncelikli) | Yok. MASTER-13'te donduruldu, üç tohum | Dondurulmuş | Kararı bütün kayıttan. Diğerleriyle karşılaştırma için sınama bölümünde ayrıca |
| Isolation Forest | O bilgisayarın en erken temiz süresi, MASTER-13 tarifi | Yalnız eğitim bölümünden | Sınama bölümü |
| Autoencoder | Aynı | Aynı | Sınama bölümü |

Yanlarında dört karşılaştırma var: medyan/sapma, doğrusal yeniden kurma, hedef sayısı ve sekiz V1 kuralı.

**Eğitim ve sınama ayrımı.** Eğitim, bilgisayarın en erken temiz dilimlerinin üçte biridir: en az 1.000, en çok 8.640 dilim (bir gün). Zararlı bir dilime 610 saniyeden yakın süre eğitime girmez. Sınama, eğitimden en az 610 saniye sonra başlar. Temiz süre yetmezse bu iki model eğitilmez ve nedeni yazılır.

## Etiketler

- **Zararlı:** içinde yayıncının zararlı dediği akıştan paket olan 10 saniyelik dilim.
- **Temiz:** bütün paketleri etiketli ve temiz olan dilim.
- **Bilinmeyen:** geri kalan. Hiçbir zaman temiz sayılmaz, ölçülere girmez, sayısı yazılır.

Puan son bir dakikanın ortalamasıdır. Bu yüzden temiz dilim, ancak bütün dakikası temizse "temiz" sayılır. Her temiz dilimi sayan daha sert oran da yanında verilir.

**Saat farkı.** Etiketlerle paketlerin saati sabit bir farkla kaymışsa araç bunu bulur, saniye olarak yazar ve kaynağı uygun saymaz. **Kendiliğinden düzeltmez.** Farkı bir kişi inceleyip `source.json` içine yazar, denetim yeniden koşar.

**Eksik veri.** Puanlanamayan dilimler nedenine ve etiketine göre sayılır. Puanlanamayan zararlı dilim **kaçırılmış** sayılır; model susarak iyi görünemez. Hiç paket olmayan sürede dilim oluşmaz; saatlik oranlar yalnız gözlenen süreye bölünür.

## Sızıntı denetimleri

| Denetim | Tutmazsa |
|---|---|
| Kaynak ailesi daha önce kullanılmış veya ayrılmış olamaz | Ret |
| Dosya özeti eski kanıtlarda veya IoT-23 listesinde olamaz | Ret |
| Eğitim ve sınama aynı dilimi içeremez, arada 610 saniye olmalı | Ret |
| Sınama dilimlerinin en çok %1'i LightGBM'in eğitim dilimlerinin kopyası olabilir | Ret |
| Etiket özellik çıkarımına ve puanlayıcıya verilmez | Testle denetlenir |
| Eşik yalnız eğitim bölümünden veya dondurulmuş dosyadan gelir | Testle denetlenir |

Eğitim verisi bu bilgisayarda yoksa kopya denetimi yapılamaz ve bu, sonuçta açıkça yazar.

## Ölçüler

| Ölçü | Nasıl |
|---|---|
| Precision, recall, F1, FPR, karışıklık tablosu | Dilim düzeyinde |
| PR-AUC, ROC-AUC | Dilim puanlarıyla; en az 30 zararlı ve 30 temiz dilim gerekir |
| Saatlik yanlış uyarı | Zararlı dilimden en az 610 saniye uzaktaki temiz sürede, uyarı grubu olarak |
| Tespit gecikmesi | Saldırı döneminin başından ilk işarete. Kaçırılan dönem ayrı sayılır |
| Sekiz kurala ek katkı | Dönem başına: ikisi, yalnız model, yalnız kurallar, hiçbiri. Temiz sürede eklenen yanlış uyarı |
| İşlemci, bellek, puanlama süresi (p50, p95) | Her model kendi sürecinde, ürünün kendi okuyucusuyla |

Ölçülemeyen değer **boş bırakılır ve nedeni yazılır**; sıfır yazılmaz. Kuralların puanı yoktur, bu yüzden AUC ve dilim ölçüleri boştur. Kuralların maliyeti burada ölçülmez.

Aralıklar yarım saatlik bloklarla hesaplanır, çünkü komşu dilimler birbirine benzer. Yalnız bu kaydın oynaklığını gösterir, başka bilgisayarları değil.

## Kabul koşulları

K1–K7, A1 ve A2 MASTER-13'ten gelir, sınırları değişmedi. N1 ve N2 yenidir ve kararı yalnız zorlaştırır. Üç tohumun hepsi bütün koşulları tutmalıdır.

| Kod | Koşul |
|---|---|
| K1 | En az 6 bağımsız bilgisayar |
| K2 | Temiz sürede işaretli pay ≤ %2, saatte ≤ 2 yanlış uyarı |
| K3 | Tohumlar arası sıra uyumu ≥ 0,90 |
| K4 | Başka bilgisayarlar ister; tek bilgisayarda ölçülemez |
| K5 | Temiz yarım saatlerin ≤ %10'unda işaret |
| K6 | Kuralların ≤ %20 gördüğü en az bir saldırı türünde ≥ %80 |
| K7 | Basit karşılaştırmadan çok dönem görmek |
| A1, A2 | Autoencoder: doğrusal yöntemden çok, Isolation Forest'tan az olmayan dönem; ondan çok işaretli yarım saat yok |
| **N1** | En az 30 zararlı ve 30 temiz dilim, 5 saldırı dönemi, 10 temiz yarım saat |
| **N2** | Zararlı dilimlerin ≥ %80'i puanlanabilmeli |

**Tek kaynak modeli eleyebilir, kabul ettiremez.** K1 tek bilgisayarla tutmaz. En iyi sonuç `PASSED_ON_ONE_COMPUTER` olur ve canlı kullanım yine kapalı kalır.

## Komutlar

```
python -m research.ai.independent layout                  # beklenen klasör ve örnek source.json
python -m research.ai.independent pins <kaynak>           # boyut, SHA-256, MD5
python -m research.ai.independent check <kaynak>          # uygunluk; puan üretmez
python -m research.ai.independent_eval template           # sabit koşullar
python -m research.ai.independent_eval prepare <kaynak>   # özellikler ve kural tekrarı; puan göstermez
python -m research.ai.independent_eval plan <kaynak>      # kaynağın planı
python -m research.ai.independent_eval evaluate <kaynak>  # bir kez
python -m research.ai.independent_eval report <kaynak>    # tabloyu sonuçtan yeniden yazar
```

## İndirme onayından sonraki sıra

Kişisel kayıt bitmeden başlanmaz. İki kaynak önerilir ve her birine ayrı plan yazılır: önce CTU-SME-11 `Windows7AD-1` (1.581.328.775 bayt) biçimi sınar, sonra `Windows7full-1` (5.332.089.210 bayt, MD5 `e4c0d3abe56c15257bf019824f202284`) asıl ölçüm olur. Aşağıdaki adımlar ilki için yazıldı; ikincisi için de aynıdır.

1. Kullanıcı 27 Aralık 2026'da bu iki dosyayı onayladı (CC BY 4.0, atıf zorunlu); indirme kayıt bitince başlar. 2–5. adımları `independent_fetch` yapar.
2. Arşiv `%LOCALAPPDATA%\AgNobet\independent\ctu-sme-11-win7ad-1` içine iner.
3. Boyutu ve yayıncının MD5 özeti (`c97f72da16c46c5176bac52ad2101f0f`) karşılaştırılır.
4. Yalnız `raw/*.pcap` ve `conn.log.labeled` dosyaları çıkarılır. Hiçbir dosya çalıştırılmaz; içlerinde gerçek zararlı trafik vardır. Günlerin etiketleri tek dosyada birleştirilir.
5. `pins` ile özetler alınır ve `source.json` doldurulur.
6. `check` koşar. `COMPATIBLE` değilse burada durulur.
7. `prepare`, sonra `plan` koşar. Plan Git'e kaydedilir.
8. `evaluate` bir kez koşar. Sonuç ne olursa olsun kaydedilir.

## Bilinen sınırlar

- `Windows7AD-1` içinde yalnız 2.038 zararlı akış var (%1,1). Beşten az saldırı dönemi çıkarsa sonuç "yeterli etiketli süre yok" olur. Bunu `check` ve `prepare` tek başına söylemez.
- Kayıt Windows 7 sanal makinesidir. Windows 11 ev bilgisayarındaki yanlış uyarı oranını göstermez.
- Precision, kayıttaki zararlı paya bağlıdır; başka ağa taşınmaz.
- Süre ve bellek ölçen kod yalnız uydurma küçük girdiyle denendi. Gerçek sayılar kişisel kayıt bittikten sonra ölçülecek.
- Bu altyapı kişisel trafik kaydını kullanmaz.
