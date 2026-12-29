# Tespit Kapsam Matrisi · LIVE-04A

> Güncel sürüm: [rc.3 matrisi](DETECTION_COVERAGE_MATRIX_RC3.md).

23 Aralık 2026 · 13 tehdit sınıfı. **Hiçbir sınıfın ölçülmüş başarı oranı, bağımsız doğrulaması veya fiziksel ağda saldırı doğrulaması yok.** Kod ve veri ayrıntıları için [önceki matris](DETECTION_COVERAGE_MATRIX.md).

W: Windows motoru. A: ana (sunucu) motoru; Windows paketinde çalışmaz.

| # | Sınıf | Uygulanmış dedektör | Sentetik regresyon | Kayıtlı veri incelemesi | Bağımsız doğrulama | Fiziksel ağ doğrulaması | Bilinen sınırlamalar |
|---|---|---|---|---|---|---|---|
| 1 | DoS | W `single_source_flood`, `udp_icmp_flood`. Düşük hızlı uygulama DoS'u: **yok** | Var | 2 CICIDS2017 penceresi; oran için yetersiz | Yok | Yok. LIVE-03'te 1 alarm, **UNRESOLVED** | Kısa meşru bağlantıları SYN yığılmasından [ayıramıyor](DNS_ALARM_INVESTIGATION.md). [DETECT-03B](DETECT_03B_REPORT.md) yanıt oranını yalnız gösterir |
| 2 | DDoS | W `distributed_flood`; `ddos_relative_window` gölge | Var | CICIDS2017 kesiti; sınıf doğrulanamadı | Yok | Yok | NAT ve sahte adres kaynak sayısını bozar |
| 3 | Port taraması | W `portscan_behavior`; A | Var | 3/3 kayıtlı epizot. IoT-23'te etiketli 49.774 tarama penceresinde eski motorun tarama kuralı **0** | Yok | Yok | Yatay tarama kaçıyor, UDP yok. Yetkili envanter taraması ayrılmıyor |
| 4 | Kimlik doğrulama suistimali | W `auth_abuse_rate`; A | Var | Yok | Yok | Yok. LIVE-03'te ilgili trafik gelmedi | Şifreli oturumda giriş sonucu görünmez |
| 5 | DNS tünelleme | W `dns_anomaly`; A | Var | Yok | Yok | Yok | Yalnız açık DNS. DoH/DoT görünmez |
| 6 | DGA | A `dga`; W'de özel kural yok, genel `dns_anomaly` | Var | Yok | Yok | Yok | Aile ve dil ayrımı sınanmadı |
| 7 | Botnet | **Yok**; yalnız dolaylı beacon ve IOC göstergesi | Yok | CTU-13 araştırma modeli başka ağa genellenemedi (663 akıştan 13) | Yok | Yok | Tek uçtan üyelik kurulamaz |
| 8 | C2 beaconing | W `beacon_periodicity`; A | Var | 630 periyodik sinyal, 0 C2 eşleşmesi | Yok | Yok. LIVE-03'te 0 sinyal | Periyodik olmak C2 kanıtı değildir |
| 9 | Veri sızdırma | W `outbound_volume`; A | Var | Yok | Yok | Yok. LIVE-03'te 0 sinyal | Yedekleme ve eşitleme ayrılmıyor |
| 10 | ARP sahteciliği | **Yok** | Yok | Yok | Yok | Yok | Yakalama süzgeci ARP'yi dışlar |
| 11 | Şüpheli MITM | **Yok** | Yok | Yok | Yok | Yok | Uç sertifika günlüğü gerekir |
| 12 | Yanal hareket | A prototip korelasyon; W'de **yok** | Var (yalnız A) | Yok | Yok | Yok | Diğer iki uç arasındaki trafik görünmez |
| 13 | Olağandışı davranış | A `robust_z`; W yalnız gölge | Var | 4 etiketsiz gölge aday | Yok | Yok | Kısa oturum normal davranışı öğrenemez |

## Okuma notu

- **Sentetik regresyon** beklenen davranışın sabit kaldığını gösterir, tespit başarısını değil.
- LIVE-03'te dedektörlerin **çalıştığı** görüldü. Saldırı ve bağımsız etiket olmadığından "Fiziksel ağ doğrulaması" her satırda yoktur.
- IoT-23 sonucu DETECT-03A öncesi motorla ([AI-02A](AI_02A_DETECTION_COMPARISON.md)) alındı. Bugünkü motorun aynı kayıtlardaki sınıf sonucu bu matriste yok; eski sayı bugünkü motora aktarılmamalı.
- Desteklenmeyen: ARP sahteciliği, MITM, botnet ve düşük hızlı uygulama DoS'u.
