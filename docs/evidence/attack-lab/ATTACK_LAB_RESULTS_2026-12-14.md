# Saldırı Test Laboratuvarı · doğrulama sonucu (2026-12-14)

Paket: AgNobet SOC v1.6.0 (kurulum paketi), geçici bir profil, "Tümünü çalıştır" düğmesi.
Ortam: izole loopback lab 127.77.0.0/24 · Npcap loopback bağdaştırıcısı. Her çalıştırmadan önce yönlendirme tablosuyla izolasyon doğrulandı; gerçek ağa paket çıkmadı.

Tespit edilen saldırı: **8/8** · Normal trafikte yanlış alarm: **0** · Saldırılarda beklenmeyen ek sinyal: **0**

| Senaryo | Beklenen | Sonuç | Tespit süresi (sn) | Yakalanan paket | Üretilen trafik |
|---|---|---|---|---|---|
| Normal trafik (yanlış alarm kontrolü) | alarm yok | pass | — | 282 | webRequests=20, dnsQueries=10, uploadBytes=200000, sinkBytes=200000 |
| Port tarama | Port tarama | pass | 8.2 | 320 | portsProbed=150 |
| SSH parola deneme | Kimlik doğrulama kötüye kullanımı | pass | 49.0 | 344 | loginAttempts=30 |
| DNS tünelleme / DGA | DNS anomalisi | pass | 18.5 | 80 | queries=40, nxdomainAnswers=40 |
| Beacon (C2 periyodik bağlantı) | Beacon / C2 | pass | 84.0 | 106 | connections=9, intervalSeconds=10.5 |
| Veri sızdırma (büyük yükleme) | Dışa veri yükleme | pass | 11.7 | 1160 | uploadedBytes=25165824, sinkBytes=25165824 |
| SYN flood (tek kaynak DoS) | Tek kaynak flood (DoS) | pass | 13.1 | 9244 | connectionAttempts=4500, perSecond=300 |
| UDP flood | UDP/ICMP flood | pass | 41.3 | 145101 | warmupRequests=6, udpPackets=175880, floodSeconds=22.0, achievedPerSecond=7995, targetPerSecond=8000 |
| Dağıtık DDoS | Dağıtık flood (DDoS) | pass | 11.5 | 33100 | udpPackets=24000, synAttempts=3000, sources=40 |

Tespit süresi: saldırı trafiğinin başlangıcından sinyali üreten pencerenin kapanışına kadar.
Sınır: canlı yakalama bu bilgisayarda saniyede ~5.700 paket işliyor; UDP flood senaryosunda gönderilen paketlerin bir kısmı işlenmeden düştü (yakalanan paket sütunu). Tespit yine gerçekleşti; ayrıca üç ayrı denemede 3/3.
