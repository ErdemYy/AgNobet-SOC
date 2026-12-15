<div align="center">

# AğNöbet

### Ağ Tespit ve Müdahale Platformu · Network Detection & Response Platform

**Ağını izle. Tehditleri keşfet. Güvende kal.**

Yerel bir SOC (Güvenlik Operasyon Merkezi): gerçek ağ trafiğini pasif olarak izler,
saldırı davranışlarını canlı tespit eder ve bütün bunları kendi bilgisayarında,
buluta hiçbir şey göndermeden yapar.

[![Next.js](https://img.shields.io/badge/Next.js-16.4-black?logo=next.js)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6.0-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org/)
[![Suricata](https://img.shields.io/badge/Suricata-8.0-EF3B2D)](https://suricata.io/)
[![Zeek](https://img.shields.io/badge/Zeek-9.0-4A90D9)](https://zeek.org/)
[![Tests](https://img.shields.io/badge/tests-749%20backend%20%2B%20719%20web-brightgreen)]()
[![Platform](https://img.shields.io/badge/platform-Windows%2011-0078D6?logo=windows)]()

</div>

---

![Genel Bakış](docs/screenshots/01-overview.jpg)

---

## AğNöbet nedir?

AğNöbet, kendi ağını izlemek isteyen bir kullanıcı için tasarlanmış, **yerel ve
gizlilik öncelikli** bir ağ güvenliği izleme platformudur. Wi-Fi veya Ethernet
bağdaştırıcısındaki trafiği pasif olarak dinler, yalnızca başlık metaverisini işler
ve port taraması, kaba kuvvet, C2 beacon, veri sızdırma, DoS ve dağıtık DDoS gibi
saldırı davranışlarını gerçek zamanlı yakalar.

Öne çıkan tasarım ilkeleri:

- **Her şey yerel.** Arka uç yalnızca `127.0.0.1` üzerinde çalışır. Hiçbir veri buluta gitmez.
- **Yalnız pasif metaveri.** Paket içeriği, DNS adları, parolalar ve mesajlar toplanmaz; ham PCAP yazılmaz. Uç noktalar HMAC ile maskelenir.
- **Otomatik engelleme yok.** Sistem yalnızca alarm üretir; trafiği kesmez.
- **Dürüst etiketleme.** Gerçek ağda doğrulanmamış dedektörlerin alarmları açıkça "Doğrulanmamış" etiketi taşır.

---

## Ekranlar

### Canlı Ağ İzleme Stüdyosu
Pasif trafik özeti, protokol dağılımı, ağ cihazları ve kaynak→hedef bağlantıları — hepsi gerçek zamanlı.

![Canlı Ağ İzleme](docs/screenshots/02-live-monitoring.jpg)

### Saldırı Test Laboratuvarı
Tek tıkla 9 saldırı senaryosu, bilgisayarın içindeki izole loopback ağında (`127.77.0.0/24`) çalışır; gerçek ağa paket çıkmaz. Gerçek Npcap yakalaması ve canlı dedektörler sonucu değerlendirir — tespitin çalıştığının tekrarlanabilir kanıtı.

![Saldırı Test Laboratuvarı](docs/screenshots/03-attack-lab.jpg)

### Tespit Sinyalleri
Suricata ve Zeek gözlemlerinden üretilen, açıklanabilir tespit hipotezleri. Her sinyal, önem derecesi ve dedektörüyle filtrelenebilir.

![Tespitler](docs/screenshots/04-detections.jpg)

### Makine Öğrenmesi (araştırma / gölge)
Araştırma modelleri trafiği gölgede izler ama **asla sinyal, olay oluşturmaz veya engelleme yapmaz**. Değerlendirme metrikleri ve model kayıtları şeffaf biçimde listelenir.

![Makine Öğrenmesi](docs/screenshots/05-machine-learning.jpg)

### Tehdit İstihbaratı
Göstergeler ve ağ gözlemleriyle eşleşmeler; her kayıt sağlayıcısını, lisansını ve gözlem kaynağını taşır.

![Tehdit İstihbaratı](docs/screenshots/06-threat-intel.jpg)

---

## Canlı dedektörler

Alarm üretebilen sekiz davranışsal dedektör, tumbling pencere modeliyle çalışır:

| Dedektör | Yakaladığı davranış |
|---|---|
| `portscan_behavior` | Tek kaynaktan çok porta tarama |
| `auth_abuse_rate` | Yoğun kimlik doğrulama / bağlantı denemeleri |
| `beacon_periodicity` | Periyodik C2 beacon bağlantıları |
| `dns_anomaly` | DNS tünelleme / DGA benzeri sorgular |
| `outbound_volume` | Dışa doğru büyük veri sızdırma |
| `single_source_flood` | Tek kaynak flood (DoS) |
| `udp_icmp_flood` | UDP / ICMP flood |
| `distributed_flood` | Dağıtık flood (DDoS) — en az 20 kaynak |

Laboratuvar ölçümünde 8 saldırının 8'i tespit edildi, normal trafikte 0 yanlış alarm.

---

## Mimari

Monorepo (pnpm) birden fazla uygulama ve ortak paket içerir:

```
apps/
  web/            Next.js 16 · React 19 · TypeScript · Tailwind (SOC arayüzü)
  api/            Python arka uç · PostgreSQL · Alembic migration
  detector/       Davranışsal tespit servisleri
  correlator/     Sinyal → olay korelasyonu
  ingest/         Akış alımı
  intel/          Tehdit istihbaratı eşleştirme
  ml/             Araştırma / gölge ML modelleri
  tablet-android/ Salt-okunur tablet izleyici
deploy/
  professional-live/   Paketlenmiş Windows canlı SOC motoru (Python · Suricata · Zeek · Npcap)
packages/
  schema/         Ortak tip ve şema tanımları
  config/         Ortak yapılandırma
```

**Canlı yakalama yığını:** Npcap (AdminOnly) · Suricata 8.0 · Zeek 9.0 · pasif başlık
analizi. Büyük PCAP'ler bellek güvenlik kapısıyla parça parça analiz edilir.

**Tablet köprüsü:** İsteğe bağlı, salt-okunur HTTPS köprüsü; yalnız Windows ağı
*Private* iken, TLS ve tek kullanımlık eşleştirme koduyla çalışır. Tablet hiçbir şey
başlatamaz veya ayar değiştiremez.

---

## Güvenlik ve gizlilik

- Arka uç yalnızca `127.0.0.1`'e bağlanır; dışarıdan erişilemez.
- Pasif metaveri dışında hiçbir şey saklanmaz — ham paket, içerik, DNS adı, parola yok.
- Uç noktalar (IP/MAC) raporlarda HMAC ile anonimleştirilir.
- İlk açılışta yönetici ve analist parolaları bir kez gösterilir; şifrelenmiş olarak saklanır.
- Oturum çerezi tarayıcı betiklerinden okunamaz; CSRF ve Origin kuralları uygulanır.
- Bağımlılık taramaları temiz (`pnpm audit`: bilinen açık yok).

---

## Durum ve sınırlamalar

Bu proje bir **araştırma ve eğitim** platformudur. Dürüstlük adına açıkça belirtilir:

- **Dedektörler gerçek ağda doğrulanmamıştır.** Laboratuvarda kanıtlanmıştır, ancak etiketli gerçek ağ verisiyle henüz doğrulanmamıştır; alarmlar "Doğrulanmamış" etiketi taşır.
- **ML yalnız araştırma/gölge amaçlıdır.** Operasyonel çıkarım kapalıdır; model asla alarm veya olay üretmez.
- **Üretim dağıtımı onaylanmaz.** Fazları kabul eden kullanıcının kendisidir.

> **Yalnızca kendi ağında ve izlemeye yetkili olduğun ağlarda kullan.** Başkasının
> ağını izlemek veya ona test trafiği göndermek yasal sorun doğurabilir.

---

## Teknoloji yığını

**Önyüz:** Next.js 16 · React 19 · TypeScript · Tailwind CSS 4 · Vitest
**Arka uç:** Python 3.12 · PostgreSQL · Alembic
**Ağ motorları:** Suricata 8.0 · Zeek 9.0 · Npcap
**Tablet:** Android (salt-okunur izleyici)
**Araçlar:** pnpm monorepo · 749 backend + 719 web testi

---

## Geçmiş

Faz faz geliştirme günlüğü ve teknik kararlar için: [docs/PHASE_HISTORY_TR.md](docs/PHASE_HISTORY_TR.md).

---

<div align="center">

**AğNöbet** · Ağ Tespit ve Müdahale Platformu

</div>
