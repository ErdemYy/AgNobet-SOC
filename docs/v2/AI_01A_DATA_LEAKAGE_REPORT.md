# AI-01A · Veri Sızıntısı ve Etiket Güvenilirliği

22 Aralık 2026.

**Sonuç:** Denetlenen teknik sızıntı yollarında sorun görülmedi. Ama bu veriyle **bağımsız genelleme ölçülemez**: tek ağ, iki gün, dört saldırı olayı.

## Ayrım

| Kural | Uygulama |
|---|---|
| Rastgele satır ayrımı yok | Bütün saldırı olayı, ardından bütün gün dışarıda |
| Aynı olayın bütün cihazları birlikte | Üç bot cihazının sabah pencereleri aynı bölümde |
| Geçmiş sınırı aşmaz | Blok başına yeni çıkarıcı, aynı cihazın blokları arasında en az 10 dakika |
| Kalibrasyon ayrı | Eğitim bloklarının ilk normal pencereleri; çevresinde 10 dakikalık boşluk |
| Ön işleme | Ortanca, ölçek ve eşik test verisini görmeden belirlenir |
| Girdi | IP, MAC, saat, veri seti, senaryo ve sensör kimliği yok |

Etiket bilgileri vektörün yanında sayılır. Test, saldırgan adresi değişince etiketin değiştiğini ama model girdisinin aynı kaldığını gösterir.

## Kalan bağlar

- **Aynı ağ ve gün:** Olay katlarında iki tarafta da aynı günler var. Gün katlarında test günü ayrıdır, ama ağ aynıdır.
- **Aynı kampanya:** İki bot olayı aynı araç ve saldırgandır; iki sel aynı kurbana, ortak saldırgan adreslerinden yapıldı.
- **Ortak vektörler:** Dört katta 2 birebir aynı vektör iki bölümde de bulunuyor; çıkarılmadı.
- **Kalibrasyon:** Eşik, aynı günlerin normal verisinden geliyor; iyimser olabilir.
- Hazır karşılaştırma arayüzü bu nedenlerle altı katın hepsinde `NOT_COMPARABLE` döndü. Kapı gevşetilmedi; geliştirme sayımları ayrı üretildi.

## Etiket güvenilirliği

| Bulgu | Sayı |
|---|---|
| Takvim ile saldırgan trafiği çelişen pencere | 3.119 / 12.508 (%25) |
| HOIC takviminde saldırgan trafiği olmayan pencere | 32 |
| Saldırı penceresinde saldırgan paketlerinin ortanca payı | Bot %60–85, sel %100'e yakın |

Bot, takvim bittikten sonra da konuşmayı sürdürdü. Yalnız takvime dayanan bir çalışma bu pencereleri "normal" sayardı. Burada kullanılmadılar. Bu seçim aynı zamanda işi kolaylaştırır: belirsiz pencereler gerçek kullanımda atılamaz.

Etiket hâlâ bağımsız değildir. `METRIC_GATE`: **NOT_MET** (`label_source_schedule_context`; dört katta ayrıca yetersiz bağımsız kayıt).

## Normal referansın güvenilirliği

Isolation Forest ve istatistiksel model yalnız normal pencerelerle eğitildi.

- 5.988 normal pencerenin **4.108'inde (%69)** internetten gelen istenmemiş bağlantı denemesi var. "Normal", saldırısız demek değil.
- Normal veri, benzetilmiş kullanıcı davranışı ve sunucu trafiğidir; ev veya ofis ağı değildir.
- Bot cihazlarının normal pencereleri, saldırı gününde bulaşma öncesi ve sonrasından gelir.

**Değerlendirme:** Bu referans geliştirme için kullanılabilir, gerçek bir ağın normalini temsil etmez.
