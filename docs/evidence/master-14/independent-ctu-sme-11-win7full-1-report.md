# Bağımsız ölçüm · CTU-SME-11 (1.0.0), Experiment-VM-Microsoft-Windows7full-1

Deney `m14-independent-1` · plan `aa9a4987edee` · ölçüm özeti `b6372e74f761` · bir kez koşuldu

Sonuç **tek bilgisayar ve tek kayıt** içindir. Kesinlik (precision), bu kayıttaki zararlı trafik payına bağlıdır. Puan, saldırı olasılığı değildir. Hiçbir model canlıda açılmaz.

Kaynak: CTU-SME-11 (1.0.0), Experiment-VM-Microsoft-Windows7full-1. Bendl, Š., Valeros, V., Garcia, S. (2023), Stratosphere Laboratory, CTU Prague; Zenodo. https://doi.org/10.5281/zenodo.7958259. Lisans: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Ham paketler on saniyelik sayısal özetlere çevrildi; yazarlar bu kullanımı onaylamış sayılmaz.

## Karar

| Model | Sonuç | Tutmayan | Ölçülemeyen |
|---|---|---|---|
| LightGBM | Etiketli veri yetmedi, karar verilemez | K1, N1 | K4, K6 |
| Isolation Forest | Etiketli veri yetmedi, karar verilemez | K1, K3, K7, N1 | K2, K4, K5, K6, N2 |
| Autoencoder | Etiketli veri yetmedi, karar verilemez | K1, K7, N1, A1 | K2, K4, K5, K6, N2, A2 |

K1 (en az altı bilgisayar) tek kaynakla hiçbir zaman tutmaz; bu yüzden buradan kabul çıkmaz.

## Ölçülen süre

| Etiket | Pencere | Puanlanabilir |
|---|---|---|
| Temiz | 7898 | 7897 |
| Bilinmeyen | 1918 | 1918 |

Eğitim 3979 pencere, sınamadan önce ve en az 610 saniye uzakta. Temiz süre 21,94 saat, saldırı dönemi 0. Bilinmeyen pencere hiçbir yerde temiz sayılmadı.

## Pencere ölçüleri

| Yöntem · tohum | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | TP / FN / FP / TN | Puanlanan zararlı |
|---|---|---|---|---|---|---|---|---|
| LightGBM · 20261224 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| LightGBM · 20261225 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| LightGBM · 20261226 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Isolation Forest · 20261224 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Isolation Forest · 20261225 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Isolation Forest · 20261226 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Autoencoder · 20261224 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Autoencoder · 20261225 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Autoencoder · 20261226 | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Medyan/sapma (referans) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Doğrusal (referans) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |
| Hedef sayısı (referans) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | ölçülemedi (zararlı pencere yok) | 0,0000 | 0 / 0 / 0 / 1173 | ölçülemedi (zararlı pencere yok) |

Puanlanamayan zararlı pencere kaçırılmış sayılır. PR-AUC'nin şans düzeyi zararlı paydır: ölçülemedi (zararlı pencere yok). Kuralların puanı olmadığı için pencere ölçüsü yoktur.

## Saldırı dönemleri ve yanlış uyarı

| Yöntem · tohum | Görülen / dönem | Precision | Recall | F1 | Gecikme, ortanca sn | Yanlış uyarı / saat |
|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 0 / 0 | 0,000 | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,05 |
| LightGBM · 20261225 | 0 / 0 | 0,000 | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,05 |
| LightGBM · 20261226 | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Isolation Forest · 20261224 | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Isolation Forest · 20261225 | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Isolation Forest · 20261226 | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Autoencoder · 20261224 | 0 / 0 | 0,000 | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,05 |
| Autoencoder · 20261225 | 0 / 0 | 0,000 | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,05 |
| Autoencoder · 20261226 | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Medyan/sapma (referans) | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Doğrusal (referans) | 0 / 0 | 0,000 | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,05 |
| Hedef sayısı (referans) | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Sekiz V1 kuralı | 0 / 0 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (saldırı dönemi yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |

## LightGBM, kaydın tamamında

LightGBM başka bilgisayarlarda eğitildi; bu kayıtta hiçbir şey öğrenmedi. Kararı bu yüzden bütün kayıttan verilir, yukarıdaki satırları yalnız karşılaştırma içindir.

| Yöntem · tohum | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | TP / FN / FP / TN | Puanlanan zararlı |
|---|---|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 0,984 | 0,020 | 0,039 | 0,985 | 0,905 | 0,0028 | 727 / 35962 / 12 / 4220 | 1,000 |
| LightGBM · 20261225 | 0,983 | 0,017 | 0,034 | 0,978 | 0,868 | 0,0026 | 636 / 36053 / 11 / 4221 | 1,000 |
| LightGBM · 20261226 | 0,983 | 0,017 | 0,033 | 0,983 | 0,897 | 0,0026 | 625 / 36064 / 11 / 4221 | 1,000 |
| Hedef sayısı (referans) | ölçülemedi (hiç işaret yok) | 0,000 | 0,000 | 0,894 | 0,425 | 0,0000 | 0 / 36689 / 0 / 4232 | 1,000 |

| Yöntem · tohum | Görülen / dönem | Precision | Recall | F1 | Gecikme, ortanca sn | Yanlış uyarı / saat |
|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 1 / 2 | 0,964 | ölçülemedi (saldırı dönemi çok az) | ölçülemedi (saldırı dönemi çok az) | 1830 | 0,09 |
| LightGBM · 20261225 | 1 / 2 | 0,925 | ölçülemedi (saldırı dönemi çok az) | ölçülemedi (saldırı dönemi çok az) | 10680 | 0,09 |
| LightGBM · 20261226 | 1 / 2 | 0,949 | ölçülemedi (saldırı dönemi çok az) | ölçülemedi (saldırı dönemi çok az) | 10680 | 0,06 |
| Hedef sayısı (referans) | 0 / 2 | ölçülemedi (hiç uyarı yok) | ölçülemedi (saldırı dönemi çok az) | ölçülemedi (saldırı dönemi çok az) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |

## Sekiz kurala ek katkı

| Yöntem · tohum | İkisi | Yalnız model | Yalnız kurallar | Hiçbiri | Eklenen yanlış uyarı / saat |
|---|---|---|---|---|---|
| LightGBM · 20261224 | 0 | 0 | 0 | 0 | 0,05 |
| LightGBM · 20261225 | 0 | 0 | 0 | 0 | 0,05 |
| LightGBM · 20261226 | 0 | 0 | 0 | 0 | 0,00 |
| Isolation Forest · 20261224 | 0 | 0 | 0 | 0 | 0,00 |
| Isolation Forest · 20261225 | 0 | 0 | 0 | 0 | 0,00 |
| Isolation Forest · 20261226 | 0 | 0 | 0 | 0 | 0,00 |
| Autoencoder · 20261224 | 0 | 0 | 0 | 0 | 0,05 |
| Autoencoder · 20261225 | 0 | 0 | 0 | 0 | 0,05 |
| Autoencoder · 20261226 | 0 | 0 | 0 | 0 | 0,00 |
| Medyan/sapma (referans) | 0 | 0 | 0 | 0 | 0,00 |
| Doğrusal (referans) | 0 | 0 | 0 | 0 | 0,05 |
| Hedef sayısı (referans) | 0 | 0 | 0 | 0 | 0,00 |

## Maliyet

| Yöntem | Bir puan p50 / p95, ms | İşlemci, ms / pencere | Eklenen bellek, MB |
|---|---|---|---|
| LightGBM | 0,1207 / 0,1346 | 0,125 | 1,8 |
| Isolation Forest | 0,0552 / 0,063 | 0,056 | 1,5 |
| Autoencoder | 0,0732 / 0,0771 | 0,075 | 0,3 |
| Medyan/sapma (referans) | 0,0043 / 0,0045 | 0,003 | 0,2 |
| Doğrusal (referans) | 0,0315 / 0,0342 | 0,031 | 0,2 |

Süreler özellik çıkarımını içermez. Kuralların maliyeti burada ölçülmedi.

## Belirsizlik

Komşu pencereler birbirine benzer; bu yüzden aralıklar yarım saatlik bloklarla hesaplandı ve JSON dosyasındadır. Yalnız bu kaydın oynaklığını gösterirler, başka bilgisayarları değil.
