# Kontrollü Doğrulama Laboratuvarı Mimarisi · DETECT-02A

21 Aralık 2026. Bu aşamada yalnız **çevrimdışı** bileşenler yazıldı ve mevcut kayıtlarla sınandı. Mevcut Attack Lab (`deploy/professional-live/attack_lab.py`) ile güvenlik laboratuvarı (`deploy/security-lab`) çalıştırılmadı ve değiştirilmedi. Yeni saldırı üretim aracı yazılmadı. Gerçek izole laboratuvar koşusu ayrı kullanıcı onayı bekler (`DETECT_02B_ACCEPTANCE_CARD.md`).

## 1. Katmanlar

```
Senaryo kaydı ──► Oturum ──► Defter (hash zinciri) ──► Kapılı değerlendirme ──► Rapor
   (sürümlü)       │                                       (METRIC_GATE)
                   ├─ Bağımsız referans etiketi (sensör dışı)
                   ├─ Sensör görünürlüğü (kökenden beyan)
                   ├─ Gözlem (dedektör kararı)
                   └─ Gecikme sözleşmesi (türler ayrı)
```

| Bileşen | Kod | Görev |
|---|---|---|
| Senaryo kaydı | `research/validation/lab.py` `Scenario`, `ScenarioRegistry` | Kimlik ve sürüm. Tanımı değişen senaryonun sürümü artmak zorunda. Saldırı senaryosu sınıf taşır; negatif kontrol taşımaz ve dedektör beklemez. Gerekli kapsama (`both_directions`) beyan edilir. |
| Referans etiketi | `ReferenceLabel` | Kaynak türü (`independent`, `schedule_context`, `constructed`), sınıf, başlangıç anı, referans dosyasının SHA-256 değeri, yakalama grubu |
| Oturum kimliği | `Session.session_id` | Senaryo, sürüm, mekanizma, girdi ve referans özetinden türetilen UUIDv5. Aynı girdi aynı kimliği verir. |
| Görünürlük | `Visibility` | Kapsama, snaplen, sağlık ve düşen paket sayısı. Ölçülmediyse `None` olur, sıfır yazılmaz. Dedektör çıktısından türetilmez. |
| Gözlem | `Observation` | `candidate`, `no_candidate` ya da `abstain`. Gözlenen sınıf, dedektörler ve karar penceresinin paket zamanı. |
| Gecikme sözleşmesi | `latency()` | Üç tür ayrı raporlanır, biri ötekine çevrilmez (§3). |
| Bütünlük | `Ledger` | Yalnız ekleme yapılır. Her kayıt önceki kaydın hash'ini taşır. Düzenleme, silme ve yer değiştirme `verify` ile yakalanır. Zincir bozuksa rapor üretilmez. |
| Değerlendirme | `evaluate()`, `report()` | Sınıf bazında karar sayımları ve negatif kontrol yanlış adayları. Oranlar yalnız kapı geçilirse hesaplanır. PR-AUC kural kararlarında `null`. |
| Çevrimdışı besleme | `research/validation/offline_fixtures.py` | DETECT-01A sentetik senaryoları ve DETECT-01B 2018 kanıtı |

## 2. Kapı

Kapı DETECT-01A/01B ile aynıdır ve bir test ile sabitlenmiştir (`test_gate_is_the_preregistered_one`). Dört koşul:

- etiket kaynağı `independent`,
- sınıf başına en az 30 pozitif birim,
- en az 30 negatif kontrol,
- en az 2 yakalama grubu.

Bir koşul eksikse oranlar `null` kalır ve engelleyiciler listelenir. Bellek içi bir aritmetik fixture'ı (gerçek veri değil) formüllerin doğru olduğunu ve her koşulun tek başına kapıyı kapattığını sınar.

## 3. Gecikme sözleşmesi

| Tür | Tanım | Bugün |
|---|---|---|
| `packet_time` | Karar penceresinin sonu (paket zamanı) eksi **referansın** saldırı başlangıcı | Sentetikte ölçülüyor (10 sn). 2018'de takvim birim başına başlangıç vermediği için ölçülemiyor. |
| `offline_processing` | Çevrimdışı replay'in duvar saati süresi | İsteğe bağlı (`timed`). Varsayılan kapalı, çünkü rapor tekrarlanabilir olmalı. |
| `live_wallclock` | Canlı sensörde paketin gelişinden alarmın kaydına | **Ölçülmedi.** Yalnız onaylı canlı laboratuvarda doldurulabilir. |

## 4. Mevcut kayıtlarla doğrulama

Kanıt: `docs/evidence/detect-02a/validation-lab-report.json` (Git LF SHA-256 `2d02872a…5c9258`). İki ardışık koşu aynı dosyayı üretir.

| Girdi | Oturum | Etiket | Yakalama grubu | Kapı |
|---|---:|---|---:|---|
| Sentetik (13 senaryo × V1/gölge) | 26 | `constructed` | 1 | NOT_MET |
| CSE-CIC-IDS2018 (126 birim × 3 mekanizma) | 378 | `schedule_context` | 1 | NOT_MET |

2018 negatif kontrollerinde 90 birimin hiçbirinde yanlış aday yok. Kapı geçilmediği için yanlış alarm oranı `null`.

## 5. Gerçek izole laboratuvara geçiş (onay bekliyor)

1. Mevcut Attack Lab yalnız `127.77.0.0/24` loopback ağında, `verify_isolation` geçtikten sonra çalışır. Bu güvenlik sınırları değişmez.
2. Bağımsız etiket için laboratuvar koşusunun **saldırgan tarafı günlüğü** gerekir: senaryo kimliği, başlangıç, bitiş, hedef, hız. Bu günlük `ReferenceLabel(source="independent")` olur ve SHA-256 değeriyle deftere bağlanır. Dedektör çıktısı etiket üretemez.
3. Her senaryo, en az iki ayrı laboratuvar oturumunda tekrarlanmalı. Oturumlar farklı yakalama grupları sayılır.
4. Negatif kontroller her sınıf için zorunlu: normal web yükü, yoğun ama meşru yük, yedekleme benzeri büyük aktarım.
5. Canlı gecikme yalnız bu koşuda ve aynı saatle ölçülür.

## 6. Kaynak bütçesi

Ayrıntı `RESOURCE_BUDGET_REPORT.md`'de. Özet: çevrimdışı değerlendirme tek çekirdekte 64 MB altında çalışır.
