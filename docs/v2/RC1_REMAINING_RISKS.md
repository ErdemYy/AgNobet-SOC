# RC1 Kalan Riskler

22 Aralık 2026 · Önem sırasıyla

| # | Risk | Etki | Öneri |
|---|---|---|---|
| 1 | Şifreli yedekten geri yükleme hiç uçtan uca doğrulanmadı | Veri kaybında kurtarma garanti edilemez. Ana API yığınını ilgilendirir; Windows paketi PostgreSQL kullanmaz | Karar: `v1_local_rehearsal.py` için ayrı onay (gerçek Suricata/Zeek de çalıştırır) |
| 2 | Fiziksel ağda rc.1 hiç çalıştırılmadı | Gerçek trafik yükü, ısınmanın bitişi ve adres maskeleme bilinmiyor | LIVE-03 |
| 3 | Tespit başarısı ölçülmedi | Kaçırma ve yanlış alarm oranı söylenemez | DETECT-02B, ayrı onay |
| 4 | Suricata/Zeek konteyner testleri (7) koşmadı | Motor yükseltmelerinde uyumsuzluk geç görülür | Ayrı onay |
| 5 | Zafiyet taraması yapılmadı | Bilinen açıklar görülmemiş olabilir | İnternet erişimiyle CI adımları |
| 6 | RC1'de CPU önceki sürümden yüksek ölçüldü | Nedeni ayrılamadı | RC2'de eşit koşullu ölçüm |
| 7 | Geliştirme ortamının Python'u `AFET360\.tools` altında | O proje taşınırsa testler ve paketleme durur. Teslim edilen paket kendi Python'unu taşır | Ayrı Python'a geçiş, onayla |
| 8 | `phase5b_database.py restore`, kendi konteyner kuralıyla çelişiyor | Belgelenen geri yükleme komutu izole testte kullanılamıyor | [RC2 listesi](RC2_BACKLOG.md) B6 |
| 9 | Dört küçük arayüz bulgusu | Yanıltıcı ama geçici metinler | [RC2 listesi](RC2_BACKLOG.md) |
| 10 | Gerçek telefon, tablet, Firefox, Safari ve ekran okuyucu denenmedi | Görünüm farkları olabilir | Kullanıcı cihazlarıyla |

**Temizlik notu:** Docker'da bugün oluşmuş altı boş, kullanılmayan adsız birim var. Zamanları önceki UI görevlerindeki test sunucularıyla uyuşuyor. Bu görevde oluşmadıkları için dokunulmadı; kaldırılmaları onay ister.
