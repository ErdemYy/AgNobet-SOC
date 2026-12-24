# Tespit Kapsam Matrisi · RC3

23 Aralık 2026 · 13 tehdit sınıfı. **Hiçbir sınıfta bağımsız etiketli doğrulama veya doğrulanmış saldırı kanıtı yok.** Önceki: [LIVE-04A](DETECTION_COVERAGE_MATRIX_LIVE_04A.md).

W: Windows motoru. A: ana sistem motoru, Windows paketinde çalışmaz. G: gölge analiz; kapalı gelir, alarm üretmez.

## Kapsam

| # | Sınıf | V1 ve ana motor | Kurulu dış motor | Model | Araştırma |
|---|---|---|---|---|---|
| 1 | DoS | W `single_source_flood`, `udp_icmp_flood` | Yok | Yok | AI-01A modelleri; genellemedi |
| 2 | DDoS | W `distributed_flood` | Yok | Yok | `ddos_relative_window` gölge |
| 3 | Port taraması | W `portscan_behavior`; A | Suricata aday kuralı `9000101`, etkin değil | Yok | G yayılım kuralı; [RF ve LightGBM elendi](AI_02B_TRAINING_REPORT.md) |
| 4 | Kimlik doğrulama suistimali | W `auth_abuse_rate`; A | Yalnız Zeek SSH kaydı | Yok | Yok |
| 5 | DNS tünelleme | W `dns_anomaly`; A | Yalnız Zeek DNS kaydı | Yok | Yok |
| 6 | DGA | A `dga` | Yalnız Zeek DNS kaydı | Yok | Yok |
| 7 | Botnet | **Yok** | Yok | Yok | CTU-13 modeli başka ağda başarısız |
| 8 | C2 beaconing | W `beacon_periodicity`; A | Yok | Yok | Yok |
| 9 | Veri sızdırma | W `outbound_volume`; A | Yok | Yok | Yok |
| 10 | ARP sahteciliği | **Yok** | Yok | Yok | Yok |
| 11 | Şüpheli MITM | **Yok** | Yok | Yok | Yok |
| 12 | Yanal hareket | A prototip korelasyon | Yok | Yok | Yok |
| 13 | Olağandışı davranış | A `robust_z` | Yok | A `flow-bro` deneysel, alarm üretmez | W gölge |

## Kanıt

| # | Sentetik | Kayıttan tekrar okuma | Bağımsız etiket | Fiziksel normal trafik | Doğrulanmış saldırı |
|---|---|---|---|---|---|
| 1 | Var | 2 CICIDS2017 penceresi | Yok | LIVE-03: 1 alarm, UNRESOLVED | Yok |
| 2 | Var | Sınıf doğrulanamadı | Yok | LIVE-03: alarm yok | Yok |
| 3 | Var | IoT-23: V1 tarama kuralı 49.774 etiketli pencerede 0; yayılım kuralı 42.941 | Yok | LIVE-03: alarm yok | Yok |
| 4, 5, 6 | Var | Yok | Yok | Sınanmadı | Yok |
| 7, 10, 11 | Yok | Yok | Yok | Yok | Yok |
| 8 | Var | 630 sinyal, 0 C2 eşleşmesi | Yok | LIVE-03: 0 sinyal | Yok |
| 9 | Var | Yok | Yok | LIVE-03: 0 sinyal | Yok |
| 12 | Var (yalnız A) | Yok | Yok | Yok | Yok |
| 13 | Var | 4 etiketsiz aday | Yok | Kısa oturum yetmez | Yok |

3. satırdaki kayıtlar kural seçilirken görülmüştü; sayı başarı oranı değildir. Beacon sinyali botnet üyeliği kanıtı sayılmaz.

## Eksik sınıflar için gerekenler (yalnız savunma)

| Sınıf | Görünürlük | Kanıt |
|---|---|---|
| ARP sahteciliği | ARP çerçeveleri, IP–MAC geçmişi, DHCP kaydı | Ağ geçidinin bilinen adresi, onaylı cihaz listesi |
| MITM | Uçta sertifika günlüğü, DNS ve ağ geçidi değişimi | Beklenen sertifika zinciri; kurumsal vekil sunucu listesi |
| Botnet | Birden çok uç, ad çözümleme, IOC eşleşmesi | Bağımsız cihaz ve aile etiketi |
| Yanal hareket | Diğer cihazlar arasındaki trafik (ayna port), kimlik kayıtları | İki bağımsız kayıtla zincir |
| Düşük hızlı DoS | Hizmet sağlığı, eşzamanlı oturum | Hizmet kesintisinin ayrı kaydı |
