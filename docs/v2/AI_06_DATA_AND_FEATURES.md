# AI-06 · Veri ve özellik eşliği

23 Aralık 2026 · Kararlar: [ana rapor](MASTER_06_REPORT.md) · Deney: [plan](MASTER_06_EXPERIMENT_PLAN.md), [sonuç](AI_06_MODEL_COMPARISON.md)

**Kısa yanıt:** AIT akış tablosu ürünün paket özelliklerini karşılamıyor. 46 özellik adının **hiçbiri EXACT değil**. Ürün yolu `INCOMPATIBLE` döndürür. Araştırma yolu ayrı bir şemayla (`agnobet-flow-start-v1`) ve yalnız `FLOW_RESEARCH_ONLY` etiketiyle çalışır.

## Yayıncı kayıtları (erişim: 23 Aralık 2026)

| Kayıt | DOI | Tarih | Lisans | İçerik | Köken |
|---|---|---|---|---|---|
| AIT-LDS V2.0 | [10.5281/zenodo.5789064](https://zenodo.org/records/5789064) | 2022-02-24 | CC BY-NC-SA 4.0 | 8 ortam, PCAP + günlük, arşiv başına 7–26,5 GB | Özgün simülasyon |
| AIT-LDS V2.1 | [10.5281/zenodo.19483937](https://zenodo.org/records/19483937) | 2026-04-09 | CC BY-NC-SA 4.0 | Aynı 8 arşiv (**md5 aynı**) ve PCAP'siz kopyaları | V2.0 ile aynı kayıtlar |
| AIT Netflow v2 | [10.5281/zenodo.13168643](https://zenodo.org/records/13168643) | 2024-08-02 | CC BY 4.0 | 8 ortam, etiketli akış CSV'leri | V2.0 PCAP'lerinden Tstat ile türetilmiş |

Üçü **tek veri ailesidir**. Sürüm veya biçim değişikliği bağımsızlık sağlamaz; [AI-02C sözleşmesi](AI_02C_READINESS_M06.md) bunu kodda da uygular. Lisanslar farklıdır: indirilen akış kaydı CC BY 4.0'dır, V2.0 paketleri indirilmedi.

**Atıf:** Landauer ve ark., "Maintainable Log Datasets for Evaluation of Intrusion Detection Systems", IEEE TDSC 20(4), 3466–3482. Landauer ve ark., IEEE Trans. Reliability 70(1), 402–415, doi 10.1109/TR.2020.3031317. Tstat: Trevisan ve ark., IEEE Communications Magazine 55(3), 2017, 163–169.

## İndirme

| Dosya | Bayt | SHA-256 | md5 |
|---|---:|---|---|
| README.md | 2.104 | `b66b9971…12e55e` | eşleşti |
| label_info.txt | 986 | `87f1d877…62248f` | eşleşti |
| russellmitchell_netflows.zip | 20.849.591 | `760e37d2…5b0186` | eşleşti |
| fox_netflows.zip | 25.870.023 | `e2bfacdf…928381` | eşleşti |

Toplam **46.722.704 / 55.000.000 bayt**, tek deneme. Konum: `%LOCALAPPDATA%\AgNobet\ai-research\ait-netflow-v2` (45 MB, Git dışında). Tam özetler `flow_source.py` ve [sonuç dosyasında](../evidence/master-06/flow-results.json) sabittir.

Erişim notu: Zenodo ilk üç metadata isteğini 403 ile reddetti ("unusual traffic"). İstekler tarayıcı benzeri bir istemci adı taşıyordu. İndirme o anda bırakıldı; sonraki tek denetim, curl'ün kendi adıyla 200 döndürdü. Vekil sunucu, hesap veya başka bir dolaşma yolu kullanılmadı.

## Gruplar ve önceki kullanım

| Ortam | Rol | Önceki kullanım |
|---|---|---|
| russellmitchell, fox | Geliştirme | Bu görevden önce yok. Artık **görülmüş** |
| harrison, santos, shaw, wardbeck, wheeler, wilson | Ayrılmış aday | Bu bilgisayarda dosyası yok; bu depoda önceki AI aşamalarında kullanım kaydı bulunmadı. Kod adlarıyla reddeder |

IoT-23 21-1, 42-1, 7-1 açılmadı.

## Uzlaştırma

| | russellmitchell | fox |
|---|---:|---:|
| Okunan satır (= dosyadaki toplam) | 377.704 | 351.908 |
| Bozuk satır | 0 | 0 |
| Yinelenen (aynı bağlantı başka ölçüm noktasında) | 50.115 | 76.248 |
| Bunların etiketi farklı olan (UNKNOWN sayıldı) | 1 | 1 |
| Kalan akış | 327.589 | 275.660 |
| İç ağ cihazı içermeyen akış (dışlandı) | 23.552 | 20.954 |
| Uygun: normal etiketli pencere | 110.524 | 118.967 |
| Uygun: yatay tarama penceresi | 121 | 21 |
| Başka kötücül pencere (yalnız sayıldı) | 69 | 437 |
| Çekimser: bilinmeyen etiket | 2 | 2 |
| Çekimser: eksik ilk/son pencere | 5 | 6 |
| İzlenen cihaz | 14 | 15 |
| Tarayan cihaz | 1 | 1 |
| Tarama olayı | 1 | 1 |
| Taramanın süresi (sn) | 1.210 | 210 |
| Gözlem süresi (saat) | 96,0 | 120,0 |
| Tarayan cihazın normal pencereleri | 9.994 | 10.898 |

- Satırlar tam ayrışıyor: okunan = kalan + yinelenen + bozuk. Kod bunu her çalışmada denetler.
- **Olay düzeyinde destek yalnız birdir.** 121 ve 21 pencere, ortam başına tek cihazın tek taramasıdır; bağımsız örnek sayılmaz.
- Çekimser pencereler anonim kimlikleriyle (ortam, cihaz sırası, pencere sırası) sonuç dosyasındadır.

## Etiket kalitesi

Etiketler yayıncınındır. README yalnız bir talimat listesi (`simulation_list.csv`) ve not defteri anar; kural ayrıntısını vermez. Verideki desen, etiketin büyük ölçüde **zaman aralığı ve uçlara göre** atandığını düşündürüyor; bu bizim çıkarımımızdır. Bağımsız sayılmaz:

| Bulgu | Uygulanan karar |
|---|---|
| `dirb_scan` ve `host_discover_dmz` posta sunucuları arasındaki akışlarda da var | Başka kötücül; hedefe katılmadı |
| `dns_brute_force_start`: bir saniyede tek hedefin 800'den çok portu | Adı ile davranışı farklı; başka kötücül |
| `data exfiltration` yayıncının saldırı penceresinden önce, simülasyon başında başlıyor | Başka kötücül; ölçülmedi |
| `update/command on unassigned port` normal listesinde ama saldırganın makinesine gidiyor | **UNKNOWN** |
| `benign DNS - attacker requesting updates` | **UNKNOWN** |
| Listede olmayan etiket | **UNKNOWN**, asla normal değil |

- Birebir eşleme dosyası: `flow_contract.LABELS`; deney tanımında dondurulmuştur.
- Tek pozitif sınıf `host_discover_local`: VPN düğümünden iç ağa yatay makine keşfi (80/443). Aynı düğüm normal trafiğe de sahip.
- "Normal" burada yayıncının normal saydığı demektir; bağımsız doğrulanmış normal değildir.

## Zaman ve yön

- `first` akışın ilk paketinin UTC milisaniyesidir; yayıncının saldırı saatleriyle uyuşuyor.
- Tstat satırı akış **bitince** yazar. Paket, bayt, süre, SYN ve RST sayıları bütün akışın toplamıdır. SYN-ACK veya RST yanıtının zamanı yoktur.
- `c_` bağlantıyı başlatan, `s_` yanıtlayandır. Cihaz yönü buna ve iç ağ bölgesine (dmz, firewall, intranet) göre kuruldu.
- Tstat'ın resmî sayfası okunamadı (sertifika başka bir ada ait; denetim kapatılmadı). Alan anlamları [Tstat kaynak ağacındaki açıklamalardan](https://github.com/pragmagrid/tstat/blob/master/src/process/log_tcp_complete_all.py) ve verinin kendisinden alındı.

## Okuyucunun sınırları

Yalnız üç beklenen CSV akış halinde okunur, diske çıkarılmaz. Beklenmeyen üye, yol kaçışı, şifreli üye, aşırı veya bildirilenden büyük genişleme, eksik sütun, binde birden çok bozuk satır ve onaysız ortam adı okumayı durdurur. Özellik koduna yalnız uçlar, port, başlangıç, bölge ve etiket ulaşır; akış toplamları **hiç okunmaz**. IP, cihaz numarası ve saat model girdisi değildir.

## Özellik eşliği

| Düzey | v1 (37) | v2 seçili (42) |
|---|---:|---:|
| EXACT | 0 | 0 |
| APPROXIMATE | 6 | 8 |
| UNAVAILABLE | 7 | 8 |
| LEAKAGE_RISK | 24 | 26 |

v2 şemasında 43 özellik var; `targets_per_port_max` seçilmediği için 42'si kullanılıyor. İki sürümün birleşimi 46 addır.

Hepsinde tür ondalık sayı veya eksik; eksik değer nedeniyle `NaN` olur, sıfır yapılmaz. Üründe her değer pencere bitiminden 3 saniye sonra bilinir. Gerekçeler: [feature-parity.json](../evidence/master-06/feature-parity.json).

| v1 | v2 | Özellik | Birim | Yön | Pencere | Gereken akış alanı | Akışta bilinme anı | Düzey |
|---:|---:|---|---|---|---|---|---|---|
| 1 | 1 | `packets_per_second` | 1/s | iki yön | 10 s | c_pkts_all, s_pkts_all | akış bitince | LEAKAGE_RISK |
| 2 | 2 | `ip_bytes_per_second` | B/s | iki yön | 10 s | c_bytes_all, s_bytes_all | akış bitince | LEAKAGE_RISK |
| 3 | 3 | `mean_ip_packet_bytes` | B | iki yön | 10 s | c_bytes_all / c_pkts_all | akış bitince | LEAKAGE_RISK |
| 4 | 4 | `peak_second_packet_share` | share | iki yön | 10 s | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 5 | 5 | `inbound_packet_share` | share | gelen | 10 s | c_pkts_all, s_pkts_all | akış bitince | LEAKAGE_RISK |
| 6 | 6 | `inbound_byte_share` | share | gelen | 10 s | c_bytes_all, s_bytes_all | akış bitince | LEAKAGE_RISK |
| 7 | 7 | `tcp_packet_share` | share | iki yön | 10 s | packet totals per protocol | akış bitince | LEAKAGE_RISK |
| 8 | 8 | `udp_packet_share` | share | iki yön | 10 s | packet totals per protocol | akış bitince | LEAKAGE_RISK |
| 9 | 9 | `icmp_packet_share` | share | iki yön | 10 s | ICMP packets | hiçbir zaman | UNAVAILABLE |
| 10 | 10 | `iat_mean_ms` | ms | iki yön | 10 s | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 11 | 11 | `iat_cv` | ratio | iki yön | 10 s | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 12 | 12 | `iat_max_ms` | ms | iki yön | 10 s | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 13 | 13 | `active_flows` | count | iki yön | 10 s | first and last | akış bitince | LEAKAGE_RISK |
| 14 | 14 | `packets_per_flow` | ratio | iki yön | 10 s | c_pkts_all, s_pkts_all | akış bitince | LEAKAGE_RISK |
| 15 | 15 | `new_flow_share` | share | iki yön | 10 s | first and last | akış bitince | LEAKAGE_RISK |
| 16 | – | `flow_age_mean_s` | s | iki yön | 10 s | durat | akış bitince | LEAKAGE_RISK |
| 17 | – | `flow_age_max_s` | s | iki yön | 10 s | durat | akış bitince | LEAKAGE_RISK |
| 18 | 16 | `tcp_attempts_out` | count | giden | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| 19 | 17 | `tcp_attempts_in` | count | gelen | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| 20 | 18 | `syn_repeat_share` | share | iki yön | 10 s | c_syn_cnt | akış bitince | LEAKAGE_RISK |
| 21 | 19 | `tcp_reset_packet_share` | share | iki yön | 10 s | c_rst_cnt, s_rst_cnt | akış bitince | LEAKAGE_RISK |
| 22 | 20 | `attempts_out_refused_share` | share | giden | 10 s | s_rst_cnt | akış bitince | LEAKAGE_RISK |
| 23 | 21 | `attempts_out_unanswered_share` | share | giden | 10 s | s_pkts_all, s_syn_cnt | akış bitince | LEAKAGE_RISK |
| 24 | 22 | `attempts_in_refused_share` | share | gelen | 10 s | s_rst_cnt | akış bitince | LEAKAGE_RISK |
| 25 | 23 | `attempts_in_unanswered_share` | share | gelen | 10 s | s_pkts_all, s_syn_cnt | akış bitince | LEAKAGE_RISK |
| 26 | 24 | `remote_hosts` | count | iki yön | 10 s | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 27 | 25 | `remote_hosts_contacted` | count | giden | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| 28 | 26 | `remote_ports_contacted` | count | giden | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| 29 | – | `local_ports_targeted` | count | gelen | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| 30 | 27 | `top_remote_packet_share` | share | iki yön | 10 s | packet totals per peer | akış bitince | LEAKAGE_RISK |
| 31 | 28 | `remote_host_entropy_bits` | bit | iki yön | 10 s | packet totals per peer | akış bitince | LEAKAGE_RISK |
| 32 | 29 | `log_packets_vs_previous` | ln ratio | iki yön | 10 s + the window before | packet totals | akış bitince | LEAKAGE_RISK |
| 33 | 30 | `log_bytes_vs_previous` | ln ratio | iki yön | 10 s + the window before | byte totals | akış bitince | LEAKAGE_RISK |
| 34 | 31 | `z_packets` | robust z | iki yön | 2 to 10 min of own past | packet totals | akış bitince | LEAKAGE_RISK |
| 35 | 32 | `z_bytes` | robust z | iki yön | 2 to 10 min of own past | byte totals | akış bitince | LEAKAGE_RISK |
| 36 | 33 | `z_remote_hosts` | robust z | iki yön | 2 to 10 min of own past | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| 37 | 34 | `z_tcp_attempts` | robust z | iki yön | 2 to 10 min of own past | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| – | 35 | `contact_interval_cv_min` | ratio | iki yön | up to 1 h of contacts | time of each packet inside a flow | hiçbir zaman | UNAVAILABLE |
| – | – | `targets_per_port_max` | count | giden | 10 s | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| – | 36 | `attempt_targets_1m` | count | giden | 1 min | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| – | 37 | `attempt_targets_10m` | count | giden | 10 min | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| – | 38 | `new_target_share` | share | giden | 10 s against 10 min | first packet of the flow (tstat first / c_first_abs) | akış başlangıcı | APPROXIMATE |
| – | 39 | `attempts_answered_share_1m` | share | iki yön | 1 min | s_syn_cnt | akış bitince | LEAKAGE_RISK |
| – | 40 | `one_way_peer_share` | share | iki yön | 10 s | c_pkts_all, s_pkts_all | akış bitince | LEAKAGE_RISK |
| – | 41 | `long_flow_share` | share | iki yön | flow age, cut at 60 s | durat | akış bitince | LEAKAGE_RISK |
| – | 42 | `log_packets_1m_vs_10m` | ln ratio | iki yön | 1 min against 10 min | packet totals | akış bitince | LEAKAGE_RISK |

APPROXIMATE nedeni: akış sayımı Tstat'ındır, bizim çözücünün gördüğü SYN değildir; ölçüm noktaları birleştirilmiştir ve yeniden kullanılan portlar farklı sayılabilir.

## Araştırma şeması `agnobet-flow-start-v1`

17 özellik; hepsi yalnız akış başlangıcı ve geçmişten: giden/gelen TCP ve UDP başlangıç sayıları, hedef ve port sayıları, port başına en çok hedef, hedef başına en çok port, 1 ve 10 dakikalık hedefler, 10 dakikalık portlar, yeni hedef payı, hedef dağılımının entropisi, en yoğun saniyenin payı, başlangıç aralığının ortalaması ve değişkenliği, 1/10 dakika oranı. Gelecekteki akışın geçmiş bir değeri değiştirmediği testlidir.
