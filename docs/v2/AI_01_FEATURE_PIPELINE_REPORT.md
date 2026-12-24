# AI-01 · Canlı Uyumlu Özellik Altyapısı

22 Aralık 2026. **Model eğitilmedi, veri indirilmedi, hiçbir model etkinleştirilmedi.**

**Sonuç:** Canlı sensör ile kayıtların aynı kodla işlendiği `agnobet-live-window-v1` özellik çıkarımı çalışıyor. Yerel gerçek kayıtlarda her pencere, tam boy paketle ve canlıdaki 128 baytlık görünümle aynı çıktı.

## Birim

Bir yerel cihaz × 10 saniyelik pencere, 3 saniye gecikme payı. Şema özeti `656146b9…920d0d3831` testte sabitlenmiştir; özellik değişirse yeni sürüm gerekir.

## 37 özellik

| Grup | Özellikler |
|---|---|
| Yoğunluk | `packets_per_second`, `ip_bytes_per_second`, `mean_ip_packet_bytes`, `peak_second_packet_share` |
| Yön | `inbound_packet_share`, `inbound_byte_share` |
| Protokol | `tcp_packet_share`, `udp_packet_share`, `icmp_packet_share` |
| Paketler arası süre | `iat_mean_ms`, `iat_cv`, `iat_max_ms` |
| Akış | `active_flows`, `packets_per_flow`, `new_flow_share`, `flow_age_mean_s`, `flow_age_max_s` |
| Bağlantı | `tcp_attempts_out`, `tcp_attempts_in`, `syn_repeat_share`, `tcp_reset_packet_share` |
| Başarısız bağlantı | `attempts_out_refused_share`, `attempts_out_unanswered_share`, `attempts_in_refused_share`, `attempts_in_unanswered_share` |
| Hedef çeşitliliği | `remote_hosts`, `remote_hosts_contacted`, `remote_ports_contacted`, `local_ports_targeted`, `top_remote_packet_share`, `remote_host_entropy_bits` |
| Zaman içinde değişim | `log_packets_vs_previous`, `log_bytes_vs_previous` |
| Normalden sapma | `z_packets`, `z_bytes`, `z_remote_hosts`, `z_tcp_attempts` |

- **Eksik değer:** Sıfırla doldurulmaz; `None` ve gerekçesi yazılır, modele `NaN` gider.
- **Isınma:** Sapma özellikleri en az 12 önceki pencere (2 dakika) ister.
- **Görünürlük ve veri kalitesi:** Kısmi pencere, eksik başlık, tek yönlü görünürlük, bildirilen kayıp. Bunlar vektörün yanında taşınır ama model girdisi **değildir**; yakalama ortamını ele verip etiket sızdırabilirler.
- **Girdi olmayanlar:** IP, MAC, kullanıcı, port numarası, saat, veri seti adı, etiket.

## Eşlik kanıtı

[Kanıt](../evidence/ai-01/dataset-compatibility.json)

- Ürünün gerçek okuyucusundan (`Capture.consume`) sahte boru üzerinden geçen kayıtlarla kayıt dosyası yolu aynı vektörü verdi.
- 11 yerel kayıttaki 12.120 pencerenin tamamı iki görünümde aynı; sözleşme ihlali 0.
- Adresler ve başlangıç zamanı değiştirilince vektörler değişmedi.
- **Gösterilmeyen:** Eşlik canlı bir yakalama ile ölçülmedi ve çıkarıcı ürüne bağlanmadı.

Hız ve bellek: bu makinede yaklaşık 40.000 paket/sn (tek süreç). 150.000 paketlik iki ölçümde tepe bellek artışı görülmedi; durum tabloları ayrıca sayıca sınırlıdır. Canlı sensörle birlikte yük ölçülmedi.

## Sızıntı kontrolleri

`leakage.py`: yasak alan adları, sözleşmeye uymayan vektör, eğitim ve testte ortak grup, birebir aynı vektörler, tek özellikle ayrılabilirlik. Normal ve botnet bulaşmış iki 2018 cihazı arasında hiçbir özellik 0,9 sınırını geçmedi; en yükseği `flow_age_max_s` 0,84. Bu, sızıntı olmadığının kanıtı değildir: tek ağ ve tek gündür. Bu sayı bir tespit başarısı da değildir.

## Model karşılaştırma arayüzü

`models.py` dört aileyi aynı vektör ve aynı kuralla karşılaştırır: LightGBM, Random Forest, Isolation Forest ve açıklanabilir istatistiksel davranış modeli. Yeni bağımlılık eklenmedi.

- Eşik yalnız normal doğrulama verisinden seçilir; saldırıda çekimserlik kaçırma sayılır.
- Veri hazır değilse sonuç `NOT_COMPARABLE` olur ve sayı üretilmez.
- `fit`, kayıtlı kullanıcı onayı olmadan `TrainingNotApproved` verir. Bu bir yanlışlık korumasıdır, güvenlik sınırı değildir.
- **Çalıştırılmayan:** Üç kütüphane modelinin gerçek eğitim yolu; eğitim onaylı değil.

## Bağımsızlık

Araştırma kodu alarm motorunu içe aktarmaz ve ürün paketinde yoktur. Attack Lab profili içindeki dosyalar `PermissionError` ile reddedilir; böylece ön kayıtlı değerlendirme verisi geliştirmeye giremez. Mühür sağlam.

## Testler

`research/ai`: 22 test. Ruff ve `mypy --strict` temiz.

## Sınırlar

- 10 saniyelik pencereler uzun aralıklı C2 işaretini tek başına göstermez.
- İçerik, DNS adı, TLS bilgisi ve süreç kimliği sensörde yok.
- Aynı cihazdaki sanal ağ ve donanım parçalama desteği başlık okunamayan paketler üretebilir; pencere bayrakla işaretlenir.
- IP parçaları ve NAT arkasındaki cihazlar ayrıştırılamaz.
