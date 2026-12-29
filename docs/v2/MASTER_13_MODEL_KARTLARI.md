# MASTER-13 · Model kartları

26 Aralık 2026 · Deney `m13-three-1` · [Plan](MASTER_13_DENEY_PLANI.md) · [Veri uygunluğu](MASTER_13_VERI_UYGUNLUGU.md) · [Sonuçlar](../evidence/master-13/three-results.json) · [Kurallarla yeniden sayım](../evidence/master-13/three-after.json)

*(28 Aralık 2026: yalnız **Deneysel canlı analiz** ekranında, uyarı üretmeden ve 7 Ocak 2027 sonuna kadar canlı puan gösterebilirler: [karar](MASTER_15B_KARAR.md). Aşağıdaki sonuçlar değişmedi.)*

**Üçü de araştırmadadır. Hiçbiri canlı izlemede çalışmaz, alarm üretmez.** Puan, trafiğin olağandan ne kadar uzak olduğunu, LightGBM'de ise eğitimdeki zararlı yazılım pencerelerine ne kadar benzediğini gösterir; saldırı olasılığı değildir.

## Ortak bilgiler

| Alan | Değer |
|---|---|
| Girdi | 22 ölçüm, `agnobet-deviation-input-v2`, 10 saniyelik pencere, ürünün kendi çıkarıcısı |
| Girdi olmayanlar | Adres, port numarası, ad, saat, gün, cihaz, veri kümesi |
| Puan | Son 60 saniyedeki en az 3 pencerenin ortalaması |
| Eşik | Eğitim gününde, puanlanan bölümü görmemiş modellerle; puanların %1'i üstte kalır |
| Biçim | Düz JSON sayı tablosu; `pickle` ve `joblib` yok. Dosya özeti tutmayan model açılmaz |
| Eğitim ortamı | Yerel CPU, Python 3.12.16, scikit-learn 1.9.1, LightGBM 4.7.0. Uygulama bu kütüphaneleri taşımaz |
| Tohum | 20261224, 20261225, 20261226; üçü de raporlanır |
| Sınama | Altı ofis bilgisayarı (B, D, F, H, J, K), 37,33 temiz saat, 120 **yapay** karışım. Hepsi daha önce görülmüş veri |
| Bağımsız precision, recall, F1, PR-AUC, ROC-AUC | `null`: bağımsız etiketli kayıt yok |

Aşağıdaki üçlü sayılar üç tohumun sırasıyladır.

## A · Isolation Forest

| Alan | Değer |
|---|---|
| Soru | Bu bilgisayarın trafiği kendi olağanından ne kadar farklı? |
| Ayar | 100 ağaç, 256 örnek; her bilgisayara ayrı model |
| Eğitim | Aynı bilgisayarın çarşambası |
| Karar | **NO_ADDED_VALUE** — temiz kontrol yarım saatlerini fazla işaretledi |
| Geçmeyen kapılar | K5, K5b (ikinci tohumda K4 de) |
| İşaretlenen pay, bütün cuma (K2), ortanca · en kötü | %0,94 / 1,66 / 1,56 · %3,27 / 3,94 / 2,70 |
| Yalnız temiz saatlerde, ortanca · en kötü | %0,95 / 1,66 / 1,56 · %2,99 / 5,14 / 2,90 |
| Yanlış olay, saatte (altı bilgisayar birlikte) | 1,02 / 1,71 / 1,07 |
| İşaretli temiz yarım saat | 5 / 7 / 7, toplam 19 |
| İşaretli kontrol yarım saati | 2 / 4 / 3, toplam 12 (sınır 1) |
| Görülen yapay karışım | 101 / 103 / 96, toplam 120 |
| Bir puanın süresi, p50 / p95 | 0,19 / 0,26 ms |
| En büyük dosya | 279 KB |

MASTER-09'daki model bu görevde aynı reçeteyle **yeniden eğitildi**; B, D, F, H, J, K için puan sayısı, işaret sayısı, eşik ve AUC birebir aynı çıktı.

## B · LightGBM

| Alan | Değer |
|---|---|
| Soru | Bu pencere, eğitimdeki zararlı yazılım pencerelerine benziyor mu? |
| Ayar | En çok 400 ağaç, 15 yaprak, erken durdurma; bütün bilgisayarlar için tek model |
| Eğitim | Beş bilgisayarın 11.504 temiz penceresi + dört zararlı yazılım ailesinin pencereleri (aile başına 1.817–3.556) |
| Etiket | IoT-23 yayıncısının akış etiketleri. Sekiz kural etiket üretmez |
| Sınama | Eğitimde hiç olmayan beşinci aile, eğitimde hiç olmayan altı bilgisayarda; beş aile sırayla dışarıda kalır |
| Karar | **NO_ADDED_VALUE** — temiz kontrol yarım saatlerini fazla işaretledi |
| Geçmeyen kapılar | K5, K5b |
| İşaretlenen pay, bütün cuma (K2), ortanca · en kötü | %0,55 / 0,51 / 0,45 · %1,52 / 1,52 / 1,47 |
| Yalnız temiz saatlerde, ortanca · en kötü | %0,61 / 0,52 / 0,49 · %1,88 / 1,63 / 1,73 |
| Yanlış olay, saatte (altı bilgisayar birlikte) | 0,46 / 0,46 / 0,46 (bütün aileleri görmüş model); aile dışarıda bırakılan modellerde 0,32–0,91 |
| İşaretli temiz yarım saat | 1 / 1 / 2, toplam 19 (bütün aileleri görmüş model) |
| İşaretli kontrol yarım saati | 16 / 19 / 17, toplam 60 (sınır 6) |
| Görülen yapay karışım | 105 / 104 / 104, toplam 120 |
| Bir puanın süresi, p50 / p95 | 0,17–0,40 / 0,21–0,52 ms |
| En büyük dosya | 358 KB |

- **Hiç görmediği aile:** hakai, hide_and_seek ve muhstik 24/24, mirai 19/24, torii 14 / 13 / 13 (24'te).
- **Referanslar:** lojistik regresyon 96, yalnız hedef sayısı 39 karışım gördü. Yani kazanç yalnız "kaç farklı adrese bağlandı" sayısından gelmiyor.
- **Neden yine de reddedildi:** 60 kontrol, 12 yarım saatin beş ayrı modelle ölçülmesidir. K5, yarım saatte üç pencereyi (30 saniye) işaret saymaya yeter bulur. Bütün aileleri görmüş modelle temiz günde yarım saat ölçütü 1 / 1 / 2, toplam 19'dur. Sınır sonuçtan sonra gevşetilmedi.
- **Çok sınıflı model yok:** her aileden tek kayıt var.

## C · Autoencoder

| Alan | Değer |
|---|---|
| Soru | Trafik, olağan ölçümlerin öğrenilen ilişkisiyle yeniden kurulabiliyor mu? |
| Ayar | 22→12→4→12→22, tanh; en çok 400 tur, 15 turda iyileşme yoksa durur; ek paket kurulmadı |
| Eğitim | Aynı bilgisayarın çarşambası; son %15'i yalnız durma anını belirler |
| Karar | **REJECTED_LOAD** — normal trafikte çok fazla işaret |
| Geçmeyen kapılar | K2, K4, K5, K5b; ek kural A2 |
| İşaretlenen pay, bütün cuma (K2), ortanca · en kötü | %4,17 / 7,47 / 3,20 · %47,6 / 43,2 / 45,6 |
| Yalnız temiz saatlerde, ortanca · en kötü | %5,16 / 8,57 / 4,02 · %54,2 / 48,6 / 51,9 |
| Yanlış olay, saatte (altı bilgisayar birlikte) | 2,63 / 3,05 / 2,33 |
| İşaretli temiz yarım saat | 6 / 5 / 4, toplam 19 |
| İşaretli kontrol yarım saati | 5 / 6 / 4, toplam 12 |
| Görülen yapay karışım | 106 / 108 / 103, toplam 120 |
| Bir puanın süresi, p50 / p95 | 0,22 / 0,27 ms |
| En büyük dosya | 16,7 KB |

Doğrusal yeniden kurmadan (96) ve ormandan (101) biraz daha çok karışım gördü, ama bunu normal trafiği çok daha fazla işaretleyerek yaptı. Bir bilgisayarda cumanın neredeyse yarısını işaretledi. Ek yararı maliyetini karşılamadığı için araştırmada kaldı.

## Karşılaştırma için: aday olmayanlar

| Yöntem | Görülen karışım | Yanlış olay, saatte | Not |
|---|---:|---:|---|
| Sekiz V1 kuralı | 72 | 0,24 | Ana motor. 37,33 temiz saatte 9 uyarı |
| Medyan/sapma | 82 | 0,70 | K4, K5b, K7 |
| Doğrusal yeniden kurma | 96 | 2,84 | REJECTED_LOAD |
| Lojistik regresyon | 96 | 0,67 | K5, K5b |
| Hedef sayısı | 39 | 0,56 | K5b, K6, K7 |

## Uygulamadaki örnek dosyalar

Model denemeleri ekranı dört gerçek dosya kullanır: orman, autoencoder, medyan/sapma ve `hide_and_seek`i **hiç görmemiş** LightGBM. Dosyalar yalnız bu bilgisayardadır; Git'te ve pakette yalnız kimlikleri ve özetleri vardır. `PINNED_MODELS` boştur.
