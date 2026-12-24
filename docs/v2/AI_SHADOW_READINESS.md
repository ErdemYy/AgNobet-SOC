# Gölge Çalışma Hazırlığı

22 Aralık 2026. "Gölge çalışma": sonucu alarm üretmeyen, yalnız kaydedilen canlı deneme.

> **23 Aralık 2026 güncellemesi:** yol [AI-03 ile bağlandı](AI_03_SHADOW_REPORT.md) ve kapalı gelir. Alarm yolundan ayrı süreç, kuyruk ve kayıt var; bellek ve V1 yükü çevrimdışı ölçüldü. Fiziksel gözlem, bağımsız etiket ve kullanıcının ağından normal referans hâlâ yok. Aşağısı önceki durumdur.

**O günkü karar: Hazır değil.** Hiçbir model veya araştırma kuralı ürüne bağlı değildi.

| Koşul | AI-01B | Bugün |
|---|---|---|
| Çevrimdışı özellik eşliği | Var | Var, 90.863 pencere |
| Canlı yakalamada eşlik | Ölçülmedi | Ölçülmedi |
| Yoğun trafikte hız | Yetersiz | Az akışlı selde yeterli; tarama ve çok akışta 28.000–52.000 paket/sn |
| En uzun duraklama | Ölçülmedi | Tablo dolunca 0,8 sn; azaltılmalı |
| Bellek sınırı | Var | Var; en kötü durumda 381 MiB |
| Sensörün yanında yük | Ölçülmedi | Ölçülmedi |
| Farklı ağda genelleme | Gösterilemedi | Gösterilemedi |
| Bağımsız etiket | NOT_MET | NOT_MET |
| Kullanıcının ağından normal referans | Yok | Yok |
| Alarm yolundan ayrılık | Tasarlanmadı | Tasarlanmadı |
| Kullanıcı onayı | Yok | Yok |

## İlk aday

Bir gün gölge çalışma yapılacaksa ilk aday model değil, **yayılım kuralı** olmalı. Eğitim istemiyor, tek cümleyle açıklanıyor ve eldeki kayıtlarda ağaç modelleriyle aynı düzeyde.

## Önce gerekenler

1. V1 kapasite sorununun giderilmesi: gölge kural da aynı trafikte çalışacak.
2. Duraklamanın azaltılması ve sensör yanında CPU, RAM ve paket kaybı ölçümü (yakalama onayı ister).
3. Sonucu yalnız araştırma kaydına yazan, alarm ve engelleme yoluna bağlanamayan ayrı bir süreç.
4. Kullanıcının ağında, izinle, normal davranış kaydı.
