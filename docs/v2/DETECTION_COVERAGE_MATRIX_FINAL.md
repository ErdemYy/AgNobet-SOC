# Tespit Kapsam Matrisi · Son durum

23 Aralık 2026 · Başlangıç: [RC4 matrisi](DETECTION_COVERAGE_MATRIX_RC4.md). Kuralların eşikleri, aşamaları ve kanıt türleri orada; burada değişen ve eklenen yazar.

**Doğrudan destek artmadı.** 13 sınıfın dağılımı RC4 ile aynı: 1 destekleniyor, 7 kısmi gösterge, 2 araştırma, 3 desteklenmiyor. Hiçbir sınıfta bağımsız etiketli doğrulama ve başarı oranı yok.

## Ne eklendi

- **Her sınıf için çevrimdışı ikinci denetim** (`research/coverage`). Bir kural sinyalini, sinyalin göremediği ikinci kayıtla karşılaştırır: sunucu oturum günlüğü, hizmet sağlığı, komşuluk geçmişi gibi.
- **Arayüzde kapsam tablosu.** "Tespitler" sayfası 13 sınıfı, neyin görüldüğünü ve neyin görülmediğini Türkçe ve İngilizce gösterir (`threat_coverage.py`).
- **Kayıtlı analiz kuralları artık "Etkin" görünmüyor.** Windows sürümünde yalnız "Yalnız kayıtlı analiz" veya "Henüz çalışmadı" yazar.

İkinci denetim **ürüne girmez**, alarm üretmez ve hiçbir yanıtında "doğrulanmış saldırı" yoktur. Yalnız anonim etiket kabul eder; tabloda adres, MAC veya alan adı varsa tamamı reddedilir.

| Yanıt | Anlamı |
|---|---|
| `insufficient` | Karar için gereken veri yok; eksik olan adıyla yazılır |
| `nothing_seen` | Bakılan tabloda belirti yok |
| `expected` | Belirti var, ama bildirilen olağan bir iş açıklıyor |
| `indicator` | Tek taraflı belirti |
| `corroborated` | İki ayrı kayıt aynı şeyi gösteriyor; yine de saldırı kanıtı değil |

## Sınıflar

| # | Sınıf | Windows durumu | Windows kuralı | Yalnız ana sistem | Araştırma işlevi | Gereken girdi | Kayıtlı gözlem |
|---|---|---|---|---|---|---|---|
| 1 | DoS | Kısmi gösterge | `SingleSourceFlood`, `UdpIcmpFlood` | – | `availability.assess_dos` | 10 sn özet, yanıt sayımı, hizmet sağlığı kaydı | LIVE-03: 1 alarm (B14, UNRESOLVED) |
| 2 | DDoS | Kısmi gösterge | `DistributedFlood` | – | `availability.assess_ddos` | Hedefin yanında ölçüm, önceki temas, hizmet sağlığı | IoT-23: 3 epizotta 0 sinyal; kayıt tek bir gönderenin yanında alınmış |
| 3 | Port taraması | Destekleniyor (hızlı TCP) | `PortScan` | `port_scan` | `scan_rule.assess_scan` | TCP başlıkları, yanıt yönü; bağlantı denemesi kayıtları | CICIDS2017: 3/3 epizot; IoT-23: 6 epizodun 2'si (geliştirme verisi) |
| 4 | Kimlik doğrulama suistimali | Kısmi gösterge | `AuthAbuse` | `ssh_bruteforce` | `identity.assess_auth` | Sunucunun kendi oturum günlüğü | IoT-23: 101 alarm, etiketi yok; yanlış alarm denemez |
| 5 | DNS tünelleme | Kısmi gösterge | `DnsAnomaly` | `dns_tunneling` | `names.assess_dns` | Açık DNS üst verisi, kesilme payı, tanınan hizmetler | Yok |
| 6 | DGA | Kısmi gösterge | `DnsAnomaly` | `dga` | `names.assess_dns` | Yanıt kodları ve ad çeşitliliği | Yok |
| 7 | Botnet | Desteklenmiyor | – | – | `periodic.assess_botnet` | Birden çok cihaz ve en az iki bağımsız kaynak | Yok |
| 8 | C2 beaconing | Kısmi gösterge | `Beacon` | `beaconing` | `periodic.assess_beacon` | En az 8 bağlantı başlangıcı (7 aralık) | IoT-23: 6.740 epizodun 17'sinde alarm (geliştirme verisi) |
| 9 | Veri sızdırma | Kısmi gösterge | `OutboundVolume` | `outbound_transfer` | `volume.assess_upload` | İki yönün bayt sayısı, sabit listeden etkinlik adı | IoT-23: 1 alarm, etiketsiz |
| 10 | ARP sahteciliği | Desteklenmiyor | – | – | `gateway.assess_neighbours` | Maskeli komşuluk değişim kaydı, en az 24 saat geçmiş | Yok |
| 11 | Şüpheli MITM | Desteklenmiyor | – | – | `gateway.assess_mitm` | Sertifika olayları ve ağ geçidi geçmişi | Yok |
| 12 | Yanal hareket | Araştırma | – | `recon_to_ssh` | `identity.assess_lateral` | İki cihazın görünürlüğü ve sunucu oturum günlüğü | Yok |
| 13 | Olağandışı davranış | Araştırma | – | – | `volume.assess_behaviour` | En az 14 gün, aynı rol, aynı gün türü ve saat dilimi | Yok |

| # | Olumlu sözleşme | Normal karşı örnek | Eksik veya bozuk veri |
|---|---|---|---|
| 1 | `test_dos_volume_and_a_service_in_trouble_agree` | `test_dos_busy_but_healthy_service_is_no_attack` | `test_dos_a_reply_share_nobody_could_see_is_null_and_not_zero` |
| 2 | `test_ddos_many_new_sources_and_a_service_in_trouble_agree` | `test_ddos_a_crowd_of_known_visitors_is_named` | `test_ddos_one_participant_cannot_judge_the_whole` |
| 3 | `test_scan_both_measures_together_flag_a_wide_and_repeated_probe` | `test_scan_ordinary_repeats_and_many_ordinary_targets_stay_quiet` | `test_scan_a_source_without_attempts_is_not_evaluable` |
| 4 | `test_auth_failed_logins_in_the_server_record_support_the_alarm` | `test_auth_many_accepted_logins_are_ordinary_use` | `test_auth_without_a_usable_record_there_is_no_label` |
| 5 | `test_dns_encoded_names_are_an_anomaly_and_not_a_proven_tunnel` | `test_dns_long_cdn_names_are_ordinary` | `test_dns_encrypted_or_cut_names_give_no_answer` |
| 6 | `test_dga_random_missing_names_have_no_family` | `test_dga_a_wrong_search_suffix_and_ordinary_names_are_not_dga` | `test_dga_needs_response_codes_and_variety` |
| 7 | `test_botnet_devices_and_independent_sources_must_agree` | `test_botnet_one_device_or_one_sign_is_never_membership` | `test_botnet_one_computer_or_one_source_gives_no_answer` |
| 8 | `test_beacon_eight_starts_are_seven_intervals` | `test_beacon_a_declared_update_service_is_ordinary` | `test_beacon_a_short_session_waits` |
| 9 | `test_upload_a_large_one_sided_transfer_says_nothing_about_content` | `test_upload_a_declared_backup_is_ordinary` | `test_upload_half_a_conversation_and_free_text_are_refused` |
| 10 | `test_arp_one_device_claims_the_gateway_too` | `test_arp_dhcp_and_a_known_standby_gateway_are_ordinary` | `test_arp_without_history_there_is_no_answer` |
| 11 | `test_mitm_certificates_and_gateway_change_together` | `test_mitm_renewal_proxy_and_network_change_are_ordinary` | `test_mitm_without_histories_there_is_no_answer` |
| 12 | `test_lateral_an_accepted_login_after_the_scan_agrees` | `test_lateral_announced_maintenance_and_wrong_order_are_not_findings` | `test_lateral_one_computer_does_not_see_the_network` |
| 13 | `test_behaviour_a_value_far_from_its_own_past_is_only_an_indicator` | `test_behaviour_an_ordinary_day_and_another_time_of_day` | `test_behaviour_waits_until_there_is_a_baseline` |

Testler `research/coverage/tests` içinde. Tablodaki örnekler uydurmadır: hesabın ve reddin çalıştığını gösterir, bir kuralın ne sıklıkla bulduğunu göstermez. Araştırma eşikleri (14 gün, 24 saat, 5–10 dakika) mühendislik varsayımıdır.

Bir kayıt için tekrar: `python -m research.coverage.registry c2_beacon tablo.json`

## İncelenen açık sorular

### DDoS: IoT-23'te 3 epizotta neden 0 sinyal?

Kanıt: [ddos-vantage.json](../evidence/master-final/ddos-vantage.json).

- Kayıt **saldırıya katılan cihazın** yanında alınmış. Etiketli 78.273 paketin hepsi bu cihazdan çıkıyor.
- Hedefte görünen kaynak sayısı en çok **1**. `distributed_flood` en az 20 kaynak ister, bu yüzden sinyal veremez.
- Paket sayısı koşulu üç epizotta da sağlanıyor (pencere başına 6.573, 7.653 ve 18.482; gereken 3.000).
- Bir epizotta üç pencerenin ölçüm kalitesi de düşük.
- Diğer iki epizotta başka kurallar uyardı: `outbound_volume` ve `single_source_flood`. Bunlar DDoS tespiti sayılmadı.

Sonuç: eksik olan eşik değil, gözlem noktası. **Kural değiştirilmedi.**

### Port taraması: iki eşikli kural

Aday **REJECTED** ([ayrıntı](MODEL_DECISION_FINAL.md)). Yalın yayılma kuralına göre daha çok tarama buldu, ama normal kayıtta 1 olay işaretledi. Önceden konan sınır 0'dı.

### B14

LIVE-03'ten kalan tek sayı 10 saniyede 3.940 paket. Bağlantı denemesi, yanıt ve hizmet kaydı saklanmadı. `assess_dos` bu veriyle `insufficient` döner. **UNRESOLVED** kalır.

### Kimlik doğrulama: 101 alarm

Sunucu günlüğü olmadığı için bu alarmların etiketi yok. `assess_auth` günlük yokken `insufficient` döner; "yanlış alarm" demez.

## Alarm politikası

Birleştirme, kota ve 128 bayt görünümü tam sınırlarında yeniden sınandı (`test_alert_window_boundaries.py`). Davranış değişmedi:

- Birleştirme son pencereden sayılır: 300 sn dahil birleşir, 300,001 sn yeni alarmdır. Beş dakikada bir yinelenen etkinlik tek alarmda uzar.
- Kota yalnız yeni alarmı sayar: dedektör başına 10, toplam 30 / dakika. Kotaya takılan sinyal sayaçta görünür.
- Taramada ilk 128 bayt ile tam paket aynı sinyali verir.

## RC4'ten farklar

| Konu | RC4 | Son durum |
|---|---|---|
| Destek dağılımı | 1 / 7 / 2 / 3 | Aynı |
| Kural, eşik, sürüm | – | Değişmedi |
| C2 için gereken örnek | "en az 8 aralık" yazıyordu | **Düzeltildi:** 8 başlangıç, yani 7 aralık. Kod hep böyleydi |
| Eksik veriye yanıt | Motorda | Motorda ve 13 ikinci denetimde |
| Kapsamın görünürlüğü | Belgede | Belgede ve arayüzde |
