# Bağımsız ölçüm · CTU-SME-11 (1.0.0), Experiment-VM-Microsoft-Windows7AD-1

Deney `m14-independent-1` · plan `8fe65b6588bf` · ölçüm özeti `29d341958d69` · bir kez koşuldu

Sonuç **tek bilgisayar ve tek kayıt** içindir. Kesinlik (precision), bu kayıttaki zararlı trafik payına bağlıdır. Puan, saldırı olasılığı değildir. Hiçbir model canlıda açılmaz.

Kaynak: CTU-SME-11 (1.0.0), Experiment-VM-Microsoft-Windows7AD-1. Bendl, Š., Valeros, V., Garcia, S. (2023), Stratosphere Laboratory, CTU Prague; Zenodo. https://doi.org/10.5281/zenodo.7958259. Lisans: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Ham paketler on saniyelik sayısal özetlere çevrildi; yazarlar bu kullanımı onaylamış sayılmaz.

## Karar

| Model | Sonuç | Tutmayan | Ölçülemeyen |
|---|---|---|---|
| LightGBM | Reddedildi: koşulların en az biri tutmadı | K1, K6 | K4 |
| Isolation Forest | Reddedildi: koşulların en az biri tutmadı | K1, K6 | K4 |
| Autoencoder | Reddedildi: tohumlar birbirini tutmadı | K1, K3, K6, K7, A1 | K4 |

K1 (en az altı bilgisayar) tek kaynakla hiçbir zaman tutmaz; bu yüzden buradan kabul çıkmaz.

## Ölçülen süre

| Etiket | Pencere | Puanlanabilir |
|---|---|---|
| Temiz | 19336 | 19335 |
| Zararlı | 247 | 247 |
| Bilinmeyen | 5385 | 5384 |

Eğitim 8640 pencere, sınamadan önce ve en az 610 saniye uzakta. Temiz süre 52,63 saat, saldırı dönemi 14. Bilinmeyen pencere hiçbir yerde temiz sayılmadı.

## Pencere ölçüleri

| Yöntem · tohum | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | TP / FN / FP / TN | Puanlanan zararlı |
|---|---|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 1,000 | 0,700 | 0,824 | 0,892 | 0,983 | 0,0000 | 173 / 74 / 0 / 6535 | 1,000 |
| LightGBM · 20261225 | 1,000 | 0,700 | 0,824 | 0,891 | 0,982 | 0,0000 | 173 / 74 / 0 / 6535 | 1,000 |
| LightGBM · 20261226 | 1,000 | 0,700 | 0,824 | 0,884 | 0,982 | 0,0000 | 173 / 74 / 0 / 6535 | 1,000 |
| Isolation Forest · 20261224 | 1,000 | 0,113 | 0,204 | 0,898 | 0,929 | 0,0000 | 28 / 219 / 0 / 6535 | 1,000 |
| Isolation Forest · 20261225 | 1,000 | 0,425 | 0,597 | 0,893 | 0,931 | 0,0000 | 105 / 142 / 0 / 6535 | 1,000 |
| Isolation Forest · 20261226 | 1,000 | 0,198 | 0,331 | 0,870 | 0,927 | 0,0000 | 49 / 198 / 0 / 6535 | 1,000 |
| Autoencoder · 20261224 | ölçülemedi (hiç işaret yok) | 0,000 | 0,000 | 0,795 | 0,968 | 0,0000 | 0 / 247 / 0 / 6535 | 1,000 |
| Autoencoder · 20261225 | 0,000 | 0,000 | 0,000 | 0,559 | 0,953 | 0,0001 | 0 / 247 / 1 / 6534 | 1,000 |
| Autoencoder · 20261226 | 0,000 | 0,000 | 0,000 | 0,480 | 0,947 | 0,0001 | 0 / 247 / 1 / 6534 | 1,000 |
| Medyan/sapma (referans) | ölçülemedi (hiç işaret yok) | 0,000 | 0,000 | 0,025 | 0,283 | 0,0000 | 0 / 247 / 0 / 6535 | 1,000 |
| Doğrusal (referans) | 0,000 | 0,000 | 0,000 | 0,556 | 0,943 | 0,0017 | 0 / 247 / 11 / 6524 | 1,000 |
| Hedef sayısı (referans) | ölçülemedi (hiç işaret yok) | 0,000 | 0,000 | 0,897 | 0,946 | 0,0000 | 0 / 247 / 0 / 6535 | 1,000 |

Puanlanamayan zararlı pencere kaçırılmış sayılır. PR-AUC'nin şans düzeyi zararlı paydır: 0,036. Kuralların puanı olmadığı için pencere ölçüsü yoktur.

## Saldırı dönemleri ve yanlış uyarı

| Yöntem · tohum | Görülen / dönem | Precision | Recall | F1 | Gecikme, ortanca sn | Yanlış uyarı / saat |
|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 1 / 14 | 0,333 | 0,071 | 0,118 | 60 | 0,08 |
| LightGBM · 20261225 | 1 / 14 | 0,333 | 0,071 | 0,118 | 60 | 0,08 |
| LightGBM · 20261226 | 1 / 14 | 0,333 | 0,071 | 0,118 | 60 | 0,08 |
| Isolation Forest · 20261224 | 1 / 14 | 1,000 | 0,071 | 0,133 | 100 | 0,00 |
| Isolation Forest · 20261225 | 1 / 14 | 1,000 | 0,071 | 0,133 | 890 | 0,00 |
| Isolation Forest · 20261226 | 1 / 14 | 1,000 | 0,071 | 0,133 | 920 | 0,00 |
| Autoencoder · 20261224 | 0 / 14 | ölçülemedi (hiç uyarı yok) | 0,000 | ölçülemedi (hiç uyarı yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Autoencoder · 20261225 | 0 / 14 | 0,000 | 0,000 | ölçülemedi (hiçbiri fark edilmedi) | ölçülemedi (hiçbiri fark edilmedi) | 0,11 |
| Autoencoder · 20261226 | 0 / 14 | 0,000 | 0,000 | ölçülemedi (hiçbiri fark edilmedi) | ölçülemedi (hiçbiri fark edilmedi) | 0,11 |
| Medyan/sapma (referans) | 0 / 14 | ölçülemedi (hiç uyarı yok) | 0,000 | ölçülemedi (hiç uyarı yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Doğrusal (referans) | 0 / 14 | 0,000 | 0,000 | ölçülemedi (hiçbiri fark edilmedi) | ölçülemedi (hiçbiri fark edilmedi) | 0,19 |
| Hedef sayısı (referans) | 0 / 14 | ölçülemedi (hiç uyarı yok) | 0,000 | ölçülemedi (hiç uyarı yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |
| Sekiz V1 kuralı | 13 / 14 | 0,449 | 0,929 | 0,605 | 3073,9 | 0,51 |

## LightGBM, kaydın tamamında

LightGBM başka bilgisayarlarda eğitildi; bu kayıtta hiçbir şey öğrenmedi. Kararı bu yüzden bütün kayıttan verilir, yukarıdaki satırları yalnız karşılaştırma içindir.

| Yöntem · tohum | Precision | Recall | F1 | PR-AUC | ROC-AUC | FPR | TP / FN / FP / TN | Puanlanan zararlı |
|---|---|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 0,941 | 0,626 | 0,752 | 0,832 | 0,973 | 0,0010 | 176 / 105 / 11 / 10769 | 1,000 |
| LightGBM · 20261225 | 0,930 | 0,619 | 0,744 | 0,833 | 0,974 | 0,0012 | 174 / 107 / 13 / 10767 | 1,000 |
| LightGBM · 20261226 | 0,927 | 0,633 | 0,753 | 0,834 | 0,974 | 0,0013 | 178 / 103 / 14 / 10766 | 1,000 |
| Hedef sayısı (referans) | ölçülemedi (hiç işaret yok) | 0,000 | 0,000 | 0,580 | 0,884 | 0,0000 | 0 / 281 / 0 / 10780 | 1,000 |

| Yöntem · tohum | Görülen / dönem | Precision | Recall | F1 | Gecikme, ortanca sn | Yanlış uyarı / saat |
|---|---|---|---|---|---|---|
| LightGBM · 20261224 | 2 / 22 | 0,273 | 0,091 | 0,136 | 40 | 0,10 |
| LightGBM · 20261225 | 1 / 22 | 0,250 | 0,045 | 0,077 | 60 | 0,12 |
| LightGBM · 20261226 | 2 / 22 | 0,273 | 0,091 | 0,136 | 40 | 0,10 |
| Hedef sayısı (referans) | 0 / 22 | ölçülemedi (hiç uyarı yok) | 0,000 | ölçülemedi (hiç uyarı yok) | ölçülemedi (hiçbiri fark edilmedi) | 0,00 |

## Sekiz kurala ek katkı

| Yöntem · tohum | İkisi | Yalnız model | Yalnız kurallar | Hiçbiri | Eklenen yanlış uyarı / saat |
|---|---|---|---|---|---|
| LightGBM · 20261224 | 1 | 0 | 12 | 1 | 0,08 |
| LightGBM · 20261225 | 1 | 0 | 12 | 1 | 0,08 |
| LightGBM · 20261226 | 1 | 0 | 12 | 1 | 0,08 |
| Isolation Forest · 20261224 | 1 | 0 | 12 | 1 | 0,00 |
| Isolation Forest · 20261225 | 1 | 0 | 12 | 1 | 0,00 |
| Isolation Forest · 20261226 | 1 | 0 | 12 | 1 | 0,00 |
| Autoencoder · 20261224 | 0 | 0 | 13 | 1 | 0,00 |
| Autoencoder · 20261225 | 0 | 0 | 13 | 1 | 0,11 |
| Autoencoder · 20261226 | 0 | 0 | 13 | 1 | 0,11 |
| Medyan/sapma (referans) | 0 | 0 | 13 | 1 | 0,00 |
| Doğrusal (referans) | 0 | 0 | 13 | 1 | 0,19 |
| Hedef sayısı (referans) | 0 | 0 | 13 | 1 | 0,00 |

## Maliyet

| Yöntem | Bir puan p50 / p95, ms | İşlemci, ms / pencere | Eklenen bellek, MB |
|---|---|---|---|
| LightGBM | 0,1221 / 0,1341 | 0,119 | 1,9 |
| Isolation Forest | 0,0576 / 0,0634 | 0,059 | 1,2 |
| Autoencoder | 0,0751 / 0,0826 | 0,078 | 0,3 |
| Medyan/sapma (referans) | 0,0044 / 0,0047 | 0,006 | 0,4 |
| Doğrusal (referans) | 0,0319 / 0,0333 | 0,031 | 0,2 |

Süreler özellik çıkarımını içermez. Kuralların maliyeti burada ölçülmedi.

## Belirsizlik

Komşu pencereler birbirine benzer; bu yüzden aralıklar yarım saatlik bloklarla hesaplandı ve JSON dosyasındadır. Yalnız bu kaydın oynaklığını gösterirler, başka bilgisayarları değil.
