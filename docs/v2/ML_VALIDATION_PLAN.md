# AğNöbet 2.0 — ML Doğrulama Planı

Bu belge bir protokoldür; içindeki hiçbir sayı yeni ölçüm değildir. Mevcut ölçümler `docs/ml/model-card.md` ve `docs/ml/evaluation-protocol.md` kaynaklıdır.

## 1. Mevcut durum

| Model | Ölçüm (mevcut belge) | Kapı | Durum |
|---|---|---|---|
| `flow-bro-2026.11.1` (LightGBM, Zeek akışları) | test PR-AUC 0.774 | PR-AUC ≥ 0.80 | Geçemedi → RESEARCH_ONLY |
| `flow-csv-2026.11.1` | özellik paritesi başarısız | parite ≥ %99 | Asla etkinleştirilemez |
| CIC-IDS2017 / CTU-13 Windows araştırma modelleri | Model Lab raporları | — | RESEARCH_ONLY |
| Host anomali taban çizgisi | — | ≥ 12 temiz pencere | Araştırma |

ML'den sinyal üretimi kapalıdır (`signals_from_ml: not_implemented`). Doğrulanmamış hiçbir model gölge moddan çıkamaz.

## 2. Doğrulama kapıları (hepsi geçilmeli)

| # | Kapı | Ölçüt |
|---|---|---|
| G1 | **Özellik paritesi** | Eğitim ve çıkarım özellik çıkarıcıları aynı PCAP üzerinde alan bazında ≥ %99 uyum (`apps/ml/.../parity.py`) |
| G2 | **Sızıntı** | Zaman tabanlı bölme; aynı oturum/host çifti eğitim ve testte birlikte yok; IP/port/zaman damgası gibi kimlik özellikleri çıkarılmış; etiket türetilen alanlar yok |
| G3 | **Lisans** | Veri seti lisansı akademik/ticari kullanıma uygun ve `docs/ml/dataset-catalog.md`'de kayıtlı |
| G4 | **Ağlar arası genelleme** | Eğitim ağı dışındaki en az bir veri setinde (ör. CIC-IDS2017 → CTU-13 veya laboratuvar) değerlendirme; düşüş raporlanır |
| G5 | **Sınıflandırma** | Precision, recall, F1 (sınıf başına ve makro), PR-AUC ≥ 0.80 |
| G6 | **Yanlış alarm** | Temiz trafikte saat başına yanlış alarm ≤ 1 (laboratuvar arka plan trafiği, ≥ 24 saat) |
| G7 | **Kalibrasyon** | Güvenilirlik diyagramı, ECE ≤ 0.05; gerekirse isotonic/Platt |
| G8 | **Drift** | Özellik başına PSI; PSI > 0.2 → uyarı, > 0.3 → model otomatik gölgeye döner |
| G9 | **Çekimser kalma** | Güven eşiği altındaki tahminler "belirsiz" döner; kapsama oranı ve belirsiz oranı raporlanır |
| G10 | **Çıkarım gecikmesi** | p50/p95/p99 akış başına; hedef p95 < 5 ms (hedef donanım belirtilerek) |

## 3. Yaşam döngüsü

`research` → (G1–G5) → `shadow` → (G6–G10, ≥ 7 gün gölge kaydı) → `candidate` (sinyal üretir, "ML adayı" etiketli, olay oluşturmaz) → analist geri bildirimiyle 30 gün → `active` (yönetici onayı + denetim). Her geçiş geri alınabilir.

## 4. Raporlama

* Her çalıştırma: veri seti sürümü + karma, kod commit'i, rastgele tohum, donanım, tüm metrikler ve güven aralıkları (bootstrap).
* Rapor makine okunur JSON + model kartı Markdown; arayüz yalnız bu rapordan okur, sayı uydurmaz.
* Başarısız kapılar silinmez; kartta "başarısız" olarak kalır.

## 5. Yerel doğrulama görevleri (bulutta yapılamaz)

* Npcap ile gerçek trafik üzerinde gölge çıkarım gecikmesi (L-03).
* Laboratuvar arka plan trafiğinde 24 saatlik yanlış alarm ölçümü (L-04).
