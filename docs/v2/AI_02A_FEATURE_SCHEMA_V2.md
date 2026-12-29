# AI-02A Özellik Şeması v2

22 Aralık 2026. Şema `agnobet-live-window-v2`, kod `research/ai/features2.py`, kanıt `docs/evidence/ai-02a/features-v2.json`. Araştırma içindir; hiçbir model bu şemayla eğitilmedi.

## Özet

- v1'in 37 özelliği ve modelleri aynen duruyor. v2'nin ayrı bir özeti var; bir model yalnız kendi şemasıyla çalışır.
- v2 adayı **42 özellik**: v1'den 34, yeni 8.
- Yeni değerler eski modellere verilmedi.

## v2'de eklenenler

| Özellik | Tanım | Yanıtladığı soru | Karar |
|---|---|---|---|
| `contact_interval_cv_min` | Cihazın döndüğü adresler içinde en düzenli aralığın değişkenliği (en az 8 temas) | Periyodik bağlantı, aralık değişkenliği | Alındı |
| `attempt_targets_1m` | Son 1 dakikada denenen farklı adres | Hedef yayılımı, kısa | Alındı |
| `attempt_targets_10m` | Son 10 dakikada denenen farklı adres | Hedef yayılımı, uzun | Alındı |
| `new_target_share` | Denenen adreslerden son 10 dakikada görülmemiş olanların payı | Hedef çeşitliliği, geçmişe göre sapma | Alındı |
| `attempts_answered_share_1m` | Son 1 dakikadaki denemelerden yanıtlananların payı | Bağlantı sonucu | Alındı |
| `one_way_peer_share` | Yalnız tek yönde konuşulan adreslerin payı | Yön asimetrisi | Alındı |
| `long_flow_share` | En az 60 sn süren akışların payı | Akış süresi dağılımı | Alındı |
| `log_packets_1m_vs_10m` | ln(son 1 dk ortalaması / son 10 dk ortalaması) | Kısa ve uzun dönem farkı | Alındı |
| `targets_per_port_max` | Tek bağlantı noktasında denenen en çok adres | Yatay tarama | **Elendi:** `tcp_attempts_out` ile neredeyse aynı (0,96) |

Eleme kuralları sonuçlar görülmeden yazıldı ve saldırı etiketi kullanmıyor: normal ağları ayıran (≥ 0,9) veya başka bir özelliği yineleyen (≥ 0,95) özellik elenir.

**Ortak nitelikler.** Hepsi başlıktan, 128 baytlık görünümle ve canlı hesaplanabilir. Pencere bittikten sonraki paket değeri değiştiremez; yalnız v1'deki gibi 3 saniyelik yanıt payı var. Adresler yalnız bellekte ayırt etmek için kullanılır, çıktıya yazılmaz. Ek maliyet, seyrek trafikte toplam sürenin yaklaşık %13'ü (profil ölçümü).

**Eksik veri nedenleri:** `no_contact`, `too_few_contacts`, `no_connection_attempt`, `reverse_direction_not_seen`, `history_too_short`, `peer_memory_capacity`. Hiçbiri sıfırla doldurulmaz.

## Dikkat edilecekler

- **Düzenlilik tek başına ayırt etmiyor.** Ortanca değişkenlik Hue'da 0,01, Torii'de 0,06, 2018 normalinde 0,19. Normal cihaz da düzenli olabilir.
- `new_target_share` normalde az ölçülüyor (Hue'da 111, Echo'da 154 pencere) ve iki ağda kayıyor (0,81).
- `attempts_answered_share_1m` normalde neredeyse hep 1, taramada 0. Normal çeşitlilik az olduğu için iyimser görünebilir.
- `long_flow_share` Torii'de hep 1. Bu tek kampanyadan geliyor; genellenemez.
- `one_way_peer_share`, `inbound_packet_share` ile yakın (−0,94), sınırın hemen altında.
- Yeni özelliklerin aktarılabilirliği yalnız iki IoT cihazıyla sınandı. Kesin yargı **belirlenemedi**.

## v1'den çıkarılanlar

| Özellik | Neden |
|---|---|
| `flow_age_mean_s`, `flow_age_max_s` | Kayıt uzadıkça büyüyor; yerine `long_flow_share` |
| `local_ports_targeted` | Davranışı değil, cihazın dışarıdan erişilebilirliğini gösteriyor |

## 37 özelliğin incelemesi

Hepsi için: kaynak paket başlığı, canlı hesaplanabilir, 128 baytla uyumlu (90.863 pencerede aynı). Aktarılabilirlik AI-01B ölçümüdür: 18 kararlı, 16 kaymış, 3 ağa bağımlı. Sınıflar yeniden değerlendirildi ve değişmedi.

Maliyet: *sayaç* ve *akan toplam* paket başına sabit; *akış tablosu*, *küme* ve *sözlük* paket başına bir arama ve bellek ister; *10 dk geçmiş* pencere başına sıralama ister.

| Özellik | Tanım | Maliyet | Eksik kaldığı durum | Aktarılabilirlik | Kimlik sızıntısı riski | İlgili V1 kuralı |
|---|---|---|---|---|---|---|
| `packets_per_second` | paket / gözlenen süre | sayaç | süre < 1 sn | kaymış | ağ yükü | sel kuralları |
| `ip_bytes_per_second` | IP baytı / süre | sayaç | uzunluk yok | kaymış | ağ yükü | büyük gönderim |
| `mean_ip_packet_bytes` | IP baytı / paket | sayaç | uzunluk yok | kararlı | düşük | – |
| `peak_second_packet_share` | en yoğun saniyenin payı | sayaç | yarım pencere, saat geri | kaymış | ağ yükü | – |
| `inbound_packet_share` | gelen paket / paket | sayaç | – | kaymış | sensör konumu | sel kuralları |
| `inbound_byte_share` | gelen bayt / bayt | sayaç | uzunluk yok | kararlı | sensör konumu | büyük gönderim |
| `tcp_packet_share` | TCP / paket | sayaç | – | kararlı | düşük | – |
| `udp_packet_share` | UDP / paket | sayaç | – | kararlı | düşük | UDP/ICMP seli |
| `icmp_packet_share` | ICMP / paket | sayaç | – | kararlı | düşük | UDP/ICMP seli |
| `iat_mean_ms` | paket arası ortalama | akan toplam | < 3 paket | kaymış | ağ yükü | – |
| `iat_cv` | paket arası sapma / ortalama | akan toplam | < 3 paket | kaymış | ağ yükü | – |
| `iat_max_ms` | en uzun sessizlik | akan toplam | < 3 paket | kaymış | ağ yükü | – |
| `active_flows` | penceredeki akış sayısı | akış tablosu | sınır doldu | kaymış | ağ yükü | sel kuralları |
| `packets_per_flow` | taşıma paketi / akış | akış tablosu | akış yok | kararlı | düşük | – |
| `new_flow_share` | bu pencerede başlayan / akış | akış tablosu | ilk 30 sn | kaymış | ağ yükü | – |
| `flow_age_mean_s` | başlangıcı görülen akışların ortalama yaşı | akış tablosu | ilk 30 sn | **ağa bağımlı** | kayıt uzunluğu | – |
| `flow_age_max_s` | en yaşlı akış | akış tablosu | ilk 30 sn | **ağa bağımlı** | kayıt uzunluğu | – |
| `tcp_attempts_out` | cihazın başlattığı SYN sayısı | akış tablosu | eksik başlık | kararlı | düşük | port tarama |
| `tcp_attempts_in` | cihaza gelen SYN sayısı | akış tablosu | eksik başlık | kaymış | dışarıdan erişim | SYN seli |
| `syn_repeat_share` | yinelenen SYN / SYN | akış tablosu | SYN yok | kararlı | düşük | – |
| `tcp_reset_packet_share` | RST / TCP | sayaç | TCP yok | kaymış | dışarıdan erişim | – |
| `attempts_out_refused_share` | reddedilen / giden deneme | akış tablosu | deneme yok, dönüş görülmedi | kararlı | düşük | port tarama |
| `attempts_out_unanswered_share` | yanıtsız / giden deneme | akış tablosu | deneme yok, dönüş görülmedi | kararlı | düşük | port tarama |
| `attempts_in_refused_share` | reddedilen / gelen deneme | akış tablosu | deneme yok | kaymış | dışarıdan erişim | port tarama |
| `attempts_in_unanswered_share` | yanıtsız / gelen deneme | akış tablosu | deneme yok | kaymış | dışarıdan erişim | SYN seli |
| `remote_hosts` | görülen uzak adres sayısı | küme | sınır doldu | kaymış | ağ yükü | dağıtık sel |
| `remote_hosts_contacted` | cihazın akış açtığı adres sayısı | küme | ilk 30 sn | kararlı | düşük | port tarama |
| `remote_ports_contacted` | hedeflenen uzak nokta sayısı | küme | ilk 30 sn | kararlı | düşük | port tarama |
| `local_ports_targeted` | cihazda hedeflenen nokta sayısı | küme | ilk 30 sn | **ağa bağımlı** | dışarıdan erişim | port tarama |
| `top_remote_packet_share` | en yoğun adresin payı | sözlük | sınır doldu | kaymış | ağ yükü | sel kuralları |
| `remote_host_entropy_bits` | adres dağılımının entropisi | sözlük | sınır doldu | kaymış | ağ yükü | dağıtık sel |
| `log_packets_vs_previous` | ln(paket / önceki pencere) | önceki pencere | önceki pencere yok | kararlı | düşük | – |
| `log_bytes_vs_previous` | ln(bayt / önceki pencere) | önceki pencere | önceki pencere yok | kararlı | düşük | – |
| `z_packets` | kendi geçmişine göre dayanıklı sapma | 10 dk geçmiş | < 12 pencere | kararlı | düşük | – |
| `z_bytes` | aynı, bayt | 10 dk geçmiş | < 12 pencere | kararlı | düşük | – |
| `z_remote_hosts` | aynı, uzak adres | 10 dk geçmiş | < 12 pencere | kararlı | düşük | – |
| `z_tcp_attempts` | aynı, deneme sayısı | 10 dk geçmiş | < 12 pencere | kararlı | düşük | – |

"Kimlik sızıntısı riski", özelliğin davranış yerine ağı, sensör konumunu veya kaydı tanıma olasılığıdır. "Ağ yükü" yazanlar yoğun ve sakin ağı ayırabilir. Hiçbir özellik etiketi doğrudan içermiyor.

`attempts_in_refused_share` ve `attempts_in_unanswered_share` normal IoT cihazlarında hiç ölçülemedi; "kaymış" sınıfı onlar için kanıt değil, belirsizliktir.

## Eklenmeyenler

| Fikir | Neden |
|---|---|
| Bağlantı aralığının uzunluğu | Tek kampanyanın ayarını ezberletir (Hakai 80 sn, Muhstik 11 sn) |
| Temiz döneme göre sapma | Temiz olduğu bilinen dönem yok; enfekte cihazın geçmişi kirli |
| Aralık dağılımının başka ölçüleri | Var olan değişkenliği yineler |
