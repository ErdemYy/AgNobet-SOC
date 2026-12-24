# Tespit Kapsam Matrisi · RC4

23 Aralık 2026 · 13 tehdit sınıfı, [RC3 matrisindeki](DETECTION_COVERAGE_MATRIX_RC3.md) adlarla. Koddan yeniden çıkarıldı.

**Hiçbir sınıfta bağımsız etiketli doğrulama ve başarı oranı yok.** "Destekleniyor" yalnız kuralın o olayı doğrudan aradığını söyler; ne sıklıkla bulduğunu söylemez.

## Durumlar

| Durum | Anlamı |
|---|---|
| Destekleniyor | Kural pakette etkin ve tanımlı olayı doğrudan arar |
| Kısmi gösterge | Etkin kural olayın yalnız bir belirtisini görür |
| Araştırma | Kod var; Windows alarmı üretmez |
| Veri yetersiz | Ölçüm için etiketli örnek yok veya az. **Bugün 13 sınıfın hepsi böyledir** |
| Desteklenmiyor | Kural veya gerekli görünürlük yok |

## Nerede çalışır

| Bileşen | Etkin mi | Not |
|---|---|---|
| W: Windows motoru, `live_ids.py` | **Etkin** | Sekiz dedektör alarm üretebilir. Kural sürümü tabloda |
| W gölge `ddos_relative_window` 1.0 | Etkin, alarm üretmez | Yalnız gözlem satırı |
| Gölge analiz (G), `ai_shadow.py` | **Kapalı gelir** | Elle açılır, alarm üretmez |
| A: ana sistem motoru, `apps/detector`, `apps/correlator` | Windows paketinde **yok** | Yalnız Docker kurulumunda |
| Suricata 8.0.8, Zeek 9.0.1 | Canlıda **engelli** (`gate: blocked`) | Yalnız dosya analizi |
| `ctu13_botnet_model`, `cicids2017_portscan_model` | Yalnız kayıt satırı | Pakette model yok |

## Sekiz dedektör ve sınıflar

● aradığı sınıf · ○ dolaylı belirti; sınıf adı verilmez

| Dedektör (sürüm) | Kod simgesi | 1 DoS | 2 DDoS | 3 Tarama | 4 Kimlik | 5 DNS tün. | 6 DGA | 7 Botnet | 8 C2 | 9 Sızdırma | 12 Yanal |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| `single_source_flood` 1.0.0 | `SingleSourceFlood` | ● | ○ | | | | | | | | |
| `udp_icmp_flood` 0.1.0 | `UdpIcmpFlood` | ● | ○ | | | | | | | | |
| `distributed_flood` 0.1.0 | `DistributedFlood` | | ● | | | | | | | | |
| `portscan_behavior` 1.0.0 | `PortScan` | | | ● | | | | | | | ○ |
| `auth_abuse_rate` 1.0.0 | `AuthAbuse` | | | | ● | | | | | | ○ |
| `dns_anomaly` 1.0.0 | `DnsAnomaly` | | | | | ● | ● | | | | |
| `beacon_periodicity` 1.0.0 | `Beacon` | | | | | | | ○ | ● | | |
| `outbound_volume` 1.0.0 | `OutboundVolume` | | | | | | | | | ● | |

10, 11 ve 13. sınıfa bağlı alarm üreten dedektör yok. ○ işareti hesapta kullanılmaz: beacon bulgusundan botnet üyeliği çıkarılmaz.

## Aşamalar

| Aşama | Nerede oluşur | Ne değildir |
|---|---|---|
| 1. Gözlem | `LiveIdsPipeline.observe`: paket başlığı bellekte sayılır | Bulgu değil |
| 2. Kural sinyali | Dedektörün `close` adımı, pencere bitince | Alarm değil; kalite düşükse çekimser kalır |
| 3. Alarm | `AlertEngine.ingest`: birleştirme (300 sn), kota (dedektör 10, toplam 30 / dk) | Doğrulanmış olay değil |
| 4. Olay kaydı | `on_alert`: analist inceler | Saldırı kanıtı değil |
| 5. Doğrulanmış olay | **Uygulamada otomatik oluşmaz.** Ağ dışından bağımsız kayıt gerekir | – |

## Sınıflar

Yön "bu bilgisayar"a göredir. Bütün W kuralları paket başlığının ilk 128 baytını görür ve en az bir tam pencere ister.

| # | Sınıf | Durum | Ölçülebilir olay | Yön ve en az veri | Kör nokta |
|---|---|---|---|---|---|
| 1 | DoS | Kısmi gösterge | 10 sn'de tek adresten ≥ 2.000 paket ve ≥ 100 yeni TCP denemesi; veya yanıtsız ≥ 5.000 UDP / ≥ 1.000 ICMP paket/sn | İki yön; UDP/ICMP için 30 sn geçmiş | Düşük hızlı uygulama DoS'u, NAT |
| 2 | DDoS | Kısmi gösterge | Tek hedefe çok sayıda kaynaktan istenmeyen trafik | İki yön ve önceki temas | Sahte adres ve NAT kaynak sayısını bozar |
| 3 | Port taraması | Destekleniyor (hızlı TCP) | 10 sn'de ≥ 20 port veya ≥ 20 uç yoklanır, yanıt yükü az | TCP, tercihen iki yön | Yavaş tarama, UDP taraması, izinli envanter taraması |
| 4 | Kimlik doğrulama suistimali | Kısmi gösterge | 60 sn'de aynı hizmete ≥ 10 bağlantı; açık FTP'de ≥ 5 ret | İstemciden sunucuya; FTP için yanıt yönü | SSH ve RDP giriş sonucu şifrelidir |
| 5 | DNS tünelleme | Kısmi gösterge | 60 sn'de aynı sonekte ≥ 15 uzun, rastgele görünen ad | Açık UDP/53 | DoH, DoT, kesilmiş ad |
| 6 | DGA | Kısmi gösterge | 60 sn'de ≥ 10 farklı var olmayan ad (genel DNS anomalisi) | DNS yanıt yönü | Aile adı verilemez; ayrı kural yalnız A'da |
| 7 | Botnet | **Desteklenmiyor** | Tek uçtan üyelik tanımlanamaz | Birden çok uç ve cihaz etiketi | Periyodik bağlantı üyelik değildir |
| 8 | C2 beaconing | Kısmi gösterge | Aynı hedefe düzenli aralıkla ≥ 8 bağlantı | Giden TCP başlangıcı; en az 8 aralık | Güncelleme ve izleme servisleri de düzenlidir |
| 9 | Veri sızdırma | Kısmi gösterge | 60 sn'de ≥ 8 MiB yükleme ve ≥ 20 kat asimetri | İki yön | İçerik, izin; yedekleme ayrılmaz |
| 10 | ARP sahteciliği | **Desteklenmiyor** | – | ARP çerçevesi | Yakalama süzgeci yalnız `ip or ip6` alır |
| 11 | Şüpheli MITM | **Desteklenmiyor** | – | Sertifika ve ağ geçidi geçmişi | Başlık yeterli değil |
| 12 | Yanal hareket | Araştırma | A: keşiften sonra SSH (`recon_to_ssh`) | Uçlar arası trafik | Diğer cihazların trafiği bu bilgisayardan geçmez |
| 13 | Olağandışı davranış | Araştırma | Hedefin kendi geçmişinden sapma | Uzun süreli normal örnek | Kısa oturum normali öğrenemez |

## Kanıt

Beş kanıt türü birbirinin yerine geçmez. Kısaltmalar: ✓ var, – yok.

| # | Sentetik sözleşme (test) | Dosya girdisi | Önceki normal fiziksel gözlem | Bağımsız etiket | Gerçek olay |
|---|---|---|---|---|---|
| 1 | ✓ `test_threat_detection_phase5b.py::test_unanswered_udp_flood_is_an_unverified_candidate_without_tcp_syn` | 2 CICIDS2017 penceresi; IoT-23: 4 alarm | LIVE-03: 1 alarm, **UNRESOLVED** (B14) | – | – |
| 2 | ✓ `test_distributed_flood.py::test_many_sources_flooding_one_target_alert_live_as_unverified` | IoT-23 mirai: 3 epizot, 0 sinyal | LIVE-03: alarm yok | – | – |
| 3 | ✓ `test_live_ids.py::test_vertical_scan_is_detected_and_benign_sessions_are_not` | 3/3 CICIDS2017 epizodu; IoT-23: 6 epizodun 2'si | LIVE-03: alarm yok | – | – |
| 4 | ✓ `test_threat_detection_phase5a.py::test_ftp_multiline_530_reply_counts_once` | IoT-23: 101 alarm, hiçbiri bu sınıfta etiketli değil | Sınanmadı | – | – |
| 5 | ✓ `test_live_ids.py::test_dns_anomalies_are_general_and_truncated_names_degrade_quality` | – | Sınanmadı | – | – |
| 6 | ✓ aynı test; A: `test_detectors.py::test_dga_like_burst_with_nxdomain` | – | Sınanmadı | – | – |
| 7 | – | CTU-13 modeli başka ağda başarısız | – | – | – |
| 8 | ✓ `test_live_ids.py::test_beacon_needs_regular_intervals` | IoT-23: 6.740 epizot, 17'sinin kendi alarmı var | LIVE-03: 0 sinyal | – | – |
| 9 | ✓ `test_threat_detection_phase5a.py::test_outbound_requires_external_peer_and_asymmetry` | IoT-23: 1 alarm, etiketi yok | LIVE-03: 0 sinyal | – | – |
| 10, 11 | – | – | – | – | – |
| 12 | A: `test_core.py` korelasyon testleri | – | – | – | – |
| 13 | ✓ `test_detectors.py::test_baseline_is_used_only_with_enough_history` (A) | 4 etiketsiz aday | Kısa oturum yetmez | – | – |

IoT-23 sayıları RC4 motorunun geliştirme kayıtlarındaki [gözlem sayılarıdır](DETECTION_VALIDATION_RC4.md); etiketler aynı trafikten türetildi. **Başarı oranı değildir.** Normal loopback koşuları hiçbir satırda saldırı örneği sayılmadı.

## Yanlış okunabilecek noktalar ve gereken doğrulama

| # | Yanlış yorum | Geçerli doğrulama için gereken |
|---|---|---|
| 1, 2 | "Yüksek trafik saldırıdır" | Hizmet kesintisinin ağ dışı kaydı ve yoğun normal hizmet trafiği |
| 3 | "Alarm yok, tarama yok" | Tarayan aracın kendi günlüğü; izinli tarama örnekleri |
| 4 | "Hız, başarısız giriş demektir" | Sunucu kimlik doğrulama günlüğü |
| 5, 6 | "Rastgele ad tünel demektir" | Çözümleyici günlüğü ve bulut adları içeren normal DNS |
| 8 | "Düzenli bağlantı C2'dir" veya "botnettir" | Kontrol sunucusu günlüğü ve normal periyodik servis listesi |
| 9 | "Büyük yükleme sızdırmadır" | Yükleme amacının uçta kaydı |
| 7, 10, 11 | "Alarm yok, sorun yok" | Önce görünürlük: uç envanteri, ARP, sertifika günlüğü |
| 12, 13 | "Araştırma kodu koruma sağlar" | Ayna port, kimlik günlüğü, haftalarca normal örnek |

Veri gelmemesi "sıfır olay" değildir. Uygulama bunu "bilinmiyor" veya "ilgili trafik bekleniyor" diye yazar.

## RC3'ten fark

- Kural, eşik ve kapsam **değişmedi**. Değişen yalnız sunum: her sınıfa tek durum, aşamalar ve çoktan çoğa tablo.
- Bu belgede adı geçen testler, kod simgeleri ve sürümler `research/validation/tests/test_coverage_matrix.py` ile denetlenir.
