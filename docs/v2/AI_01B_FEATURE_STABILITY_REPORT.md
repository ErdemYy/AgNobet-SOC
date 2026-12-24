# AI-01B · Özellik Kararlılığı

22 Aralık 2026. Yalnız normal pencereler karşılaştırıldı: 2018 ağı ile Hue ve Echo. Bu bir tespit ölçüsü değildir.

**Sonuç:** 37 özelliğin 18'i iki cihazda da kararlı, 16'sı kaymış, 3'ü ağa bağımlı. Yalnız iki IoT cihazı var; bir ofis ağı için geçerli sayılmaz.

Sınırlar önceden yazıldı. **Kararlı:** İki cihazda da sıra ayrılabilirliği 0,75'in altında. **Ağa bağımlı:** En az birinde 0,9 veya üstü. **Kaymış:** Arada kalan.

| Sınıf | Özellikler |
|---|---|
| **Kararlı (18)** | `mean_ip_packet_bytes`, `inbound_byte_share`, `tcp_packet_share`, `udp_packet_share`, `icmp_packet_share`, `packets_per_flow`, `tcp_attempts_out`, `syn_repeat_share`, `attempts_out_refused_share`, `attempts_out_unanswered_share`, `remote_hosts_contacted`, `remote_ports_contacted`, iki "öncekine göre değişim", dört `z_*` |
| **Kaymış (14)** | `packets_per_second`, `ip_bytes_per_second`, `peak_second_packet_share`, `inbound_packet_share`, üç `iat_*`, `active_flows`, `new_flow_share`, `tcp_attempts_in`, `tcp_reset_packet_share`, `remote_hosts`, `top_remote_packet_share`, `remote_host_entropy_bits` |
| **Ölçülemedi (2)** | `attempts_in_refused_share`, `attempts_in_unanswered_share`: bu cihazlara gelen bağlantı denemesi yok. Program bunları "kaymış" içinde sayar |
| **Ağa bağımlı (3)** | `flow_age_mean_s`, `flow_age_max_s`, `local_ports_targeted` |

## Dikkat edilecekler

- **Kararlı, yararlı demek değil.** Bağlantı özelliklerinin çoğu normalde hep sıfır; bu yüzden kararlı görünüyor.
- **`tcp_attempts_out` iki ağda da aynı yönde.** Normalde ortanca 0; saldırıda 2018'de 5, IoT-23'te 4. En umut verici özellik bu.
- **Paket hızı ağa göre değişiyor.** 2018 normalinde saniyede 2,1, iki IoT cihazının normalinde 0,3, IoT-23 zararlısında 3,2 paket (ortanca). Ağaç modellerinin en çok kullandığı özellik de bu.
- **Akış yaşı kayıt uzunluğuna bağlı.** 2018 blokları en çok birkaç saat, buradakiler 112 saate kadar. İstatistiksel modelin Torii adaylarında en büyük katkı buradan geliyor.
- **`local_ports_targeted` ağın konumunu ele veriyor.** 2018 makineleri internete açıktı, IoT cihazları değil.
- **`z_*` sürekli saldırıda sıfıra yakın.** Enfekte cihazın geçmişi zaten kirli.
