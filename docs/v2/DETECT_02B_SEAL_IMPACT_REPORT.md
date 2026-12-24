# DETECT-02B · Mühre Etkisi

**Öneri:** `final-2` geçerli kalabilir, yeni ön kayıt zorunlu görünmüyor. Ama önceki paketle alınan normal trafik kabulü yeni motoru kapsamaz: DETECT-02B'den önce yeni pakette kısa bir normal trafik kabulü gerekir. Karar kullanıcınındır. `final-3` hazırlanmadı.

## Özetler

Mühürlü dosyalar değişmedi, `seal_problems()` boş, ön kayıt özeti `dec47a54…f60df4a9`. Bu tek başına yeterli değildir: mühür kuralları ve hedefleri korur, ölçülen motoru değil.

## Ölçülen sistem değişti mi?

Evet. `live_ids.py` ve `live_alerts.py` farklı.

| Soru | Değerlendirme |
|---|---|
| Sonuç görüldükten sonra mı değişti? | Hayır. Mühürlü 180 koşudan hiçbiri yapılmadı |
| Değişiklik laboratuvar verisine göre mi ayarlandı? | Hayır. Dayanağı IoT-23 kayıtları ve kod incelemesi; eşikler aynı |
| Hedef, örneklem, sıra veya dışlama kuralı etkilendi mi? | Hayır |
| Ön kayıt belirli bir pakete bağlı mı? | Hayır. Paket özetinin ilk koşudan önce ilan edilmesini ister |
| Laboratuvar türü girdilerde karar değişti mi? | 23 kurgulanmış girdide aynı. Bunlar gerçek laboratuvar koşusu değildir |
| Çekimserlik değişebilir mi? | Yalnız kapasite baskısında. Laboratuvar koşularında baskı beklenmiyor, ama yeni paketle ölçülmedi |
| Gecikme ölçümü etkilendi mi? | Damgalar ve 300 sn birleştirme aynı |

## Ne zaman yeni ön kayıt gerekir?

- Hedef, sıra, dışlama veya çekimserlik kuralı değişirse.
- Eşik ya da alarm politikası değişirse.
- Mühürlü koşulardan biri yapıldıktan sonra motor yeniden değişirse.
- Kullanıcı, motor sürümünün mühre yazılmasını isterse. Bu daha sıkı bir seçenektir ve sonuç yokken güvenle yapılabilir.

## DETECT-02B'den önce

1. DETECT-03A paketinde kısa normal trafik kabulü (ayrı onay).
2. Paket özetinin ve yeni, boş profilin commit ile ilan edilmesi. LATENCY-RC1 özeti kullanılamaz.
3. Yürütme yolu (P19) ve O1, O2, O4, O7 izinleri.
