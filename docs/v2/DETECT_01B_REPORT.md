# DETECT-01B Raporu

21 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `00c46bc`

## Özet

| Konu | Karar |
|---|---|
| Yerel CSE-CIC-IDS2018 kayıtları bağımsız değerlendirmeye uygun mu? | **Hayır.** Bozulmamışlar (7/7 üye CRC ve boyut doğrulandı), ama etiket yalnız takvim aralığından geliyor. Tek ağdan, tek günden, tek kurbandan geliyorlar ve proje içinde daha önce kullanıldılar. **Geliştirme verisi** olarak işaretlendi. |
| Metrik kapısı | `NOT_MET`. Precision, recall, F1 ve PR-AUC hesaplanmadı. Kapı gevşetilmedi. |
| V1 değişti mi? | Hayır. Eşik, alarm politikası ve API sözleşmesi aynı. |
| Model | Eğitilmedi, etkinleştirilmedi. Botnet modeli kapalı. |
| Canlı saldırı doğrulaması, üretim onayı | Verilmedi |

## Yapılanlar

1. **Salt okunur okuyucu** (`research/detection/deflate_pcap.py`).
   - Ham DEFLATE ZIP üyelerini bellekte, akış hâlinde açar.
   - En çok 1 MiB girdi ve 4 MiB çıktı tutar.
   - CRC-32 ve boyutu manifestle karşılaştırır.
   - Kesik üye ve fazladan baytta hata verir.
   - Diske yazmaz.
   - 18,3 GB'lık `part_1` diske açılmadı; disk %95 dolu.
2. **Envanter ve köken** (`DATASET_PROVENANCE_REPORT.md`): biçim, bütünlük, kaynak URL'leri, etiket kökeni, zaman aralıkları ve önceki kullanım. Kanıt: `docs/evidence/detect-01b/deflate-integrity.json`.
3. **Etiket güvenilirliği** (`DATASET_LABEL_VALIDATION.md`): yedi soru, beş veri kümesi için yanıtlandı.
4. **Gölge inceleme.** `FloodReview` akış sınıfı eklendi. DETECT-01A kanıtı bayt bayt aynı üretildi.
5. **2018 değerlendirmesi** (`research/detection/cic2018_eval.py`):
   - ön kayıtlı örneklem, 126 birim,
   - V1 ve gölge aynı birimde,
   - iki kapsama beyanı.
   - Kanıt: `docs/evidence/detect-01b/cic2018-eval.json`. Sonuçlar `DETECTION_POLICY_EVALUATION.md` §3'te.
6. **Arayüz kanıt dürüstlüğü.** Yalnız görüntüleme değişti:
   - Flood alarmları "Kaynağı doğrulanmamış flood adayı" başlığıyla gösterilir.
   - Kalitesi bozuk pencerede "Kanıt yetersiz" çipi çıkar.
7. **Özellik sözleşmesi ve AI-01 planı** (`LIVE_FEATURE_CONTRACT.md`, `AI_01_TRAINING_PLAN.md`). Bütün indirme ve eğitim adımları onay bekliyor.

## Ana bulgular (2018, geliştirme verisi, birim = 10 sn hedef penceresi)

- **Benign:** 90 birimin hiçbirinde aday çıkmadı. Ne V1 ne gölge. Negatifler kolay negatiflerdir; kurbanda 5 sn'de en çok 37 paket var.
- **HOIC:** 30 birimin 10'unda V1 aday üretti ve sınıfı yanlış olarak DoS verdi. Gölge de aynı 10 birimde aday üretti, sınıf vermedi.
  - Tetiklenen pencereler V1'in 2.000 paket eşiğinin hemen üstünde.
  - Kaçan 19 birim 1.148–1.914 paket aralığında.
  - Bir birimde takvim etiketi olduğu hâlde trafik yok.
- **LOIC-UDP:** 6 birimin 6'sında da V1 aday üretti. Gölge iki yön beyanıyla aday verdi, kapsam bilinmezken çekimser kaldı.
- **DDoS kuralı hiç tetiklenmedi.** Görünür kaynak sayısı HOIC'de 10–14, LOIC-UDP'de 9–11; eşik 20.

## Çözülen sorunlar

- `.deflate` kayıtlarının güvenli okunması ve bütünlük doğrulaması
- Arayüzde kesin DoS/DDoS gösterimi yerine kaynağı doğrulanmamış flood adayı
- Eksik veya bozuk pencerede kanıt yetersizliği gösterimi
- UDP port eşlemesi ve yalnız yön belirsizliğinde çekimserlik (gölgede)
- Ham SYN, benzersiz ve yanıtlanmış denemenin ayrı ölçülmesi (gölgede)

## Kalan engeller

1. **Bağımsız etiketli veri yok.** Gerekenler: saldırgan veya uygulama günlüğü, en az iki bağımsız yakalama, zor negatifler. Edinmek indirme ya da izole lab gerektirir ve onaya tabidir.
2. **Dağıtıklık ölçülemiyor.** Görünür kaynak sayısı DDoS'u ayırmıyor; iki gerçek DDoS kaydında da 20'nin altında.
3. **Uygulama katmanı flood'u (HOIC) ve düşük hızlı DoS.** Hacim kuralının kapsamı dışında. Uygulama veya proxy telemetrisi gerekir.
4. **V1 motoru hâlâ `single_source_dos_candidate` üretiyor.** Motor tarafında sınıf adı değişikliği alarm politikası kararıdır.
5. **ICMP flood için etiketli veri yok.**
6. **`paket_c_windows.json` etiketlerini üreten betik kayıp.** Ayrıca lisans koşulları yerelde kayıtlı değil.

## Testler

| Paket | Sonuç |
|---|---|
| Araştırma ve fixture araçları (`research/detection/tests`, `scripts/test_v2_fixture_tools.py`) | 129 geçti. 12'si yeni (`test_detect01b.py`). |
| Windows arka uç (`deploy/professional-live`, DNS testi hariç) | 745 geçti, 21 atlandı, 1 hariç tutuldu. DETECT-01A ile aynı; atlananlar yükseltilmiş yetki gerektiriyor. |
| Web: TypeScript, ESLint, Vitest, build | Hepsi geçti. Vitest: 56 dosya, 786 test. |
| DETECT-01A benchmark kanıtı | Yeniden üretildi, bayt bayt aynı (`ebe30d4f…`) |
| Ruff (yeni dosyalar), Mypy (`research/detection`) | Temiz |

Docker gerektiren ana API pytest ve web E2E çalıştırılmadı. API değişmedi; web değişikliği yalnız bileşen düzeyinde.

## Güvenlik sınırları

- Fiziksel yakalama, saldırı trafiği, aktif tarama ve ağ replay'i yapılmadı.
- Model aktivasyonu ve otomatik engelleme yapılmadı.
- Güvenlik kontrolleri gevşetilmedi.
- Mevcut veri dosyaları değiştirilmedi.
- Yeni indirme yapılmadı.
- Push ve merge yapılmadı.
