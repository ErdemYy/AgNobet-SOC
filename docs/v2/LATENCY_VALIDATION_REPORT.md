# Gecikme Ölçümünün Doğrulanması

22 Aralık 2026. Mühürlü dosyalar, karar kuralları ve 300 saniyelik alarm birleştirmesi değişmedi.

**Sonuç:** Başka oturuma veya koşuya ait ölçüm artık değerlendirmeden önce reddediliyor. Alarm zinciri paketli uygulamada sentetik kayıtla uçtan uca doğrulandı. Gerçek saldırı alarmıyla ölçülmüş gecikme **yok**.

## Bağımsız denetim

`research/validation/latency_check.py` salt okunurdur ve iz üreticisini çağırmaz. Ham referans günlüğü, koşu arşivi ve sayfa dışa aktarımlarından yeniden hesaplar.

| Konu | Reddedilen durum |
|---|---|
| Oturum | Damga, sayfa veya arşiv kaydı koşunun sunucu sürecinden değilse |
| Değerlendirme birimi | Karar koşunun başlangıcı ile sonraki koşu arasında değilse, dedektör senaryoya ait değilse |
| Eksik ve fazla iz | Tamamlanan saldırı koşusunun izi yoksa veya birden fazlaysa |
| Tekrarlanan alarm | Bir alarm birden çok koşuya yazıldıysa, dışa aktarımlar çelişiyorsa |
| Saat | Eksik, geçersiz veya imkânsız sıralı damga; bildirilmeyen saat adımı |
| Görünürlük | İzdeki sekme durumu ham kayıttan farklıysa |
| Değer | Bildirilen süre ham damgalardan çıkmıyorsa |
| Kaynak | Sentetik ve kaydedilmiş veri karıştıysa |

Ölçülemeyen koşular gerekçesiyle sayılır: `merged_into_open_alert`, `not_detected`, K5 gerekçeleri. Birleşme gerekçesi, önceki açık alarmın birden çok kez tekrarlanmış olmasına dayanan bir çıkarımdır.

Çıktı toplam koşuyu, ölçülen sayıyı, senaryo bazında kapsam yüzdesini ve şu ifadeyi içerir: gecikme yalnız ölçülen koşuları temsil eder, diğerlerinin benzer olduğu varsayılmaz.

**Gösterilen açık:** Testte başka oturumun izi bir koşuya yapıştırıldı. Mühürlü çalışma bunu `NOT_EVALUABLE` saymadı, yeni denetim reddetti. Bu yüzden Faz 2'de denetim `usable: true` vermeden gecikme sonucu raporlanmamalıdır. Mühürlü hüküm bu denetimi kendiliğinden çağırmaz; bu bir çalışma kuralıdır.

```
python -m research.validation.latency_check <profil> <izler.json> <dışa-aktarım.json...>
```

## Sentetik uçtan uca zincir

LATENCY-RC1 paketinin kendi Python'u, dedektörü, alarm deposu, API'si ve web arayüzü kullanıldı. Yapay paket kayıtları bellekte dedektöre verildi; hiçbir paket gönderilmedi veya yakalanmadı. Yakalama ve laboratuvar başlatma bu süreçte kapalıydı.

[Kanıt](../evidence/release-candidate/latency-rc1-synthetic-chain.json)

| Adım | Sonuç |
|---|---|
| Dedektör kararı | `distributed_flood` |
| Alarm kaydı | 1 alarm; ikinci pencere 300 sn içinde birleşti |
| REST | `lab_live` altında 1 alarm, gerçek `live` kaynağında 0 |
| Arayüz | Satır görünür damgası aldı |
| İz ve denetim | Tutarlı; 2 koşunun 1'i ölçüldü (%50), diğeri `merged_into_open_alert` |
| Gerçek veri gibi sunulunca | Reddedildi (`synthetic_and_recorded_data_mixed`) |
| Mühürlü çalışma | `NOT_EVALUABLE`: sentetik kayıt sonuca giremez |

Zincirde görünme süresi 2,97 sn çıktı. **Bu bir performans sonucu değildir:** tek sentetik alarmdır ve sensörün paket okuma aşamasını temsil etmez.

## Testler

`test_latency_check.py` ve `test_latency_traces.py`: 38 test geçti. 180 koşuluk kurgu kayıtlarda denetim sorunsuz izleri kabul etti ve ölçülen sayısı mühürlü çalışmanınkiyle aynı çıktı.

## Sınırlar

- Mühürlü kuralda en az ölçüm sayısı yok. Kapsam yüzdesi bu yüzden sonuçla birlikte verilmelidir.
- Birleştirme nedeniyle Faz 2'de saldırı koşularının çoğu ölçülemez kalır (önceki benzetim: 84'te 28–38).
- Dışa aktarımların kendisi imzalı değildir; denetim tutarsızlığı bulur, bilerek ve tutarlı biçimde uydurulmuş dosyayı bulamaz.
