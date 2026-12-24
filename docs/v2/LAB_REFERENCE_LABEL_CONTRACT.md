# Laboratuvar Bağımsız Referans Etiket Sözleşmesi

21 Aralık 2026 · DETECT-02A.1 · Şema `agnobet-lab-reference-label-v1` · Kod `research/validation/reference_log.py`

## 1. Amaç

Bir lab koşusunda **ne olması gerektiğini** sensörden bağımsız olarak kaydetmek. Günlüğü senaryoyu çalıştıran taraf yazar: üreteç sarmalayıcısı ya da operatör. Sensör, IDS ve alarm deposu bu günlüğe yazmaz. Etiket hiçbir zaman dedektör çıktısından türetilmez.

## 2. Kayıt (JSONL, satır başına bir kayıt)

| Alan | Anlam |
|---|---|
| `schema` | `agnobet-lab-reference-label-v1` |
| `seq` | 0'dan başlayan sıra numarası |
| `runGroup` | Oturum grubu (bağımsız yakalama birimi, ör. `lab/2026-12-22/a`). Kapı için en az 2 grup gerekir. |
| `scenarioId`, `scenarioVersion` | Senaryo kaydındaki kimlik, ör. `attack_lab/syn_flood` v1 |
| `expectedClass` | Önceden kayıtlı beklenen sınıf. Negatif kontrolde `null`. |
| `referenceSource` | `attacker_generator_log` → `independent`. `operator_schedule` → `schedule_context`. `synthetic_fixture` → `constructed`. |
| `preregistrationSha256` | Koşu öncesi dondurulan ön kayıt özeti |
| `startedUtc`, `endedUtc` | ISO-8601, `Z` ile biten UTC. Yalnız paket zamanıyla hizalama içindir. |
| `clock.domain`, `clock.startedMonotonic`, `clock.endedMonotonic` | Tek bir monotonik saat alanı. **Süreler yalnız buradan** hesaplanır. |
| `visibility` | `coverage` (`unknown` / `incomplete` / `both_directions`), `snaplen`, `path` (`loopback` / `unknown`). Kaynaktan beyan edilir, sensör çıktısından çıkarılmaz. |
| `completion` | `completed`, `aborted`, `failed_precheck` ya da `cancelled` |
| `counters` | En çok 16 adlandırılmış sayı (ör. planlanan süre, hedeflenen hız). Yalnız üreteç tarafı değerleri. |
| `prev`, `hash` | SHA-256 zinciri; başlangıç değeri 64 sıfır |

## 3. Kurallar

1. Doğrulama katıdır; hatada kayıt reddedilir. Anahtar kümesi tam eşleşmelidir.
2. Kaydın herhangi bir derinliğinde sensör alanı bulunursa reddedilir: `detector`, `signals`, `alerts`, `verdict`, `detected`, `missed`, `unexpected`, `observedClass`, `capturedPackets`, `windowSha256`.
3. `completed` bir koşunun iki saatte de bitişi olmalıdır. Monotonik saat geri gidemez.
4. UTC süresi ile monotonik süre 0,5 sn'den fazla ayrışırsa duvar saati atlamış sayılır. Koşu kullanılmaz (`wall_clock_step`).
5. Tamamlanmamış ya da saati atlamış koşular silinmez. Gerekçesiyle raporda kalır.
6. Tek bir bozuk satır, sıra değişikliği ya da eksik satır bütün günlüğü reddeder (`load`).
7. Yazıcı (`ReferenceLogWriter`) her kaydı `fsync` ile ekler. Var olan günlüğü yeniden açarken önce zinciri doğrular.

## 4. Lab etiketine dönüşüm

`to_reference()` kaydı `lab.ReferenceLabel` nesnesine çevirir:

| Etiket alanı | Kaynağı |
|---|---|
| `source` | Yukarıdaki eşleme. **Yalnız `attacker_generator_log` bağımsızdır.** |
| `onset` | `startedUtc` |
| `capture_group` | `runGroup` |
| `reference_sha256` | Günlük başı ile kayıt özetinin özeti |

## 5. Doğrulama durumu

- Yalnız statik fixture ile doğrulandı: `research/validation/fixtures/reference_log_synthetic.jsonl`, 7 kayıt, kaynak `synthetic_fixture`.
- Bu fixture kapıyı hiçbir zaman açamaz.
- Testler kurcalama, sıra değişikliği, eksik satır, sensör alanı sızması, saat atlaması ve yeniden açmayı kapsar.

**Henüz yapılmadı:**

- Yazıcı Attack Lab üretecine bağlanmadı.
- Gerçek bir koşuda `attacker_generator_log` kaydı üretilmedi.

Bu bağlantı Attack Lab ürün kodunu değiştirir; DETECT-02B öncesi ayrı adım olarak bekliyor.

## PHASE1-FIX eki · 22 Aralık 2026

- İsteğe bağlı `preregistration` alanı: `id`, `status`, `sealed`. `preregistrationSha256` zorunlu kalır.
- `sealed` yalnız `status = final` iken `true` olabilir. Alan varken özet sıfır olamaz.
- `counters.generatorStarted`: üreteç başladıysa 1, başlamadan durdurulduysa 0.
- Eski kayıtlar geçerli kalır, ama ön kayda bağlı sayılmaz.
