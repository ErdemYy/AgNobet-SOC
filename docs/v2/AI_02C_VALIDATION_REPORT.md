# AI-02C · Ayrılmış Veri ve Genelleme

23 Aralık 2026. **AI_02C_INDEPENDENT_VALIDATION: NOT_DONE.** Bağımsız etiketli, izinli ve daha önce görülmemiş yerel kayıt yok; elenmemiş bir aday da yok.

## Metrikler

| Precision | Recall | F1 | PR-AUC | ROC-AUC |
|---|---|---|---|---|
| null | null | null | null | null |

Neden: etiketler yayıncıdan geliyor (`label_source_not_independent`), kayıtların hepsi geliştirmede kullanıldı.

## Veri durumu

| Kayıtlar | Durum |
|---|---|
| CSE-CIC-IDS2018, 12 blok | Geliştirme |
| IoT-23: 1-1, 3-1, 8-1, 20-1, 34-1, Hue, Echo | Geliştirme; AI-01B'de bir kez dış sınav olarak kullanıldı |
| CICIDS2017, CTU-13 | Önceki çalışmalarda görüldü |
| **IoT-23 21-1, 42-1, 7-1** | **Ayrılmış; indirilmedi, açılmadı** |

Görülmemiş gün: 2 Mart 2018 dışarıda bırakıldığında elde edilen sayılar geliştirme içi sınavdır. Bağımsız etiketli farklı ağ: yok.

## Kayıt başına sayım

Dışarıda bırakıldıkları kattaki sonuç, `echo_dot` katı. Belirsiz etiketli pencereler baştan ayrıldı.

| Kayıt | Değerlendirilebilir | Belirsiz | Çekimser (kural) | Yalnız V1 | Yalnız model (LightGBM) | Ortak |
|---|---|---|---|---|---|---|
| Hide and Seek | 38.761 | 1.511 | 0 | 215 | 34.783 | 3.678 |
| Muhstik | 11.010 | 27 | 0 | 17 | 13 | 10.980 |
| Philips Hue | 3.777 | 0 | 0 | 2.585 | 0 | 1 |
| Amazon Echo | 881 | 0 | 0 | 0 | 0 | 0 |
| 2018, 21 Şubat | 3.174 | 62 | 0 | 2.508 | 3 | 83 |
| 2018, 2 Mart | 2.814 | 3.226 | 0 | 2.740 | 0 | 12 |

Pencere sayıları olay sayısı değildir. Kesintisiz tarama Hide and Seek'te kuralla 50, Muhstik'te 85 bölüme iner.

## Ayrılmış kayıtlar için kabul protokolü

`research/ai/acceptance.py` hazır ve kurgu verilerle sınandı. Kayıt ancak şunların **hepsi** varsa açılır:

1. O kayda özel, yazılı kullanıcı izni.
2. Kullanım hakkı ve kabul edilmiş indirme, disk ve süre bütçesi.
3. Özeti commit'lenmiş tek aday.
4. Daha önce yapılmamış değerlendirme; ikinci koşu reddedilir.

Oranlar ancak projenin değişmeyen kapısı geçilirse yazılır: bağımsız etiket, en az 30 olumlu ve 30 normal birim, en az 2 bağımsız kayıt. Çekimserlik kaçırma sayılır.

## Eksik veri

- Bağımsız biri tarafından etiketlenmiş, en az iki ağdan tarama kaydı.
- En az birkaç farklı türde normal cihazdan günler süren kayıt. Elenme nedeni bu eksikle doğrudan ilgili.
