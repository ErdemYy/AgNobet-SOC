# Lisans ve Veri Kaynakları

Bu belge, kitteki ve AğNöbet Demo Studio'daki beş kaydın kaynağını, lisansını ve kitte PCAP olarak bulunup bulunmadığını açıklar. Her kaydın kesin SHA-256 değeri `pcap/RECORDINGS.json` ve `docs/KAYIT-VE-SENARYO-KATALOGU-TR.md` dosyalarındadır.

## 1. Projenin kendi sentetik kayıtları (kitte PCAP olarak var)

| Kayıt | Üretici | Lisans | Doğrulama |
|---|---|---|---|
| `agnobet-lab-fixture.pcap` | `agnobet_ingest.fixture.write_fixture` (bu depodaki deterministik üretici) | Projenin kendi çalışması | Üretici 2026-12-12'de yeniden çalıştırıldı; çıktı **bayt bayt aynı** (SHA-256 pin eşleşti). |
| `agnobet-detection-scenarios.pcap` | `agnobet_detector.scenario.write_scenarios` (bu depodaki deterministik üretici) | Projenin kendi çalışması | Üretici 2026-12-12'de yeniden çalıştırıldı; çıktı **bayt bayt aynı** (SHA-256 pin eşleşti). |

Bu kayıtlar:
- gerçek bir ağdan yakalanmamıştır;
- gerçek kişi, cihaz veya kurum trafiği içermez;
- **gerçek saldırı kaydı değildir**, sentetik lab trafiğidir.


## 2. CIC-IDS2017 kesitleri (kitte PCAP olarak YOK)

**Kesitler:** `cicids2017-portscan`, `cicids2017-dos`, `cicids2017-ddos`.

**Kaynak:** Canadian Institute for Cybersecurity, University of New Brunswick (UNB CIC). Veri setinin sayfası: https://www.unb.ca/cic/datasets/ids-2017.html

**Zorunlu atıf:**

> Iman Sharafaldin, Arash Habibi Lashkari, Ali A. Ghorbani, "Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization", 4th International Conference on Information Systems Security and Privacy (ICISSP), Portugal, January 2018.

### Lisans doğrulaması (2026-12-12)

- **Sayfanın söylediği:** Yayıncının sayfası okundu. Sayfa, veri setini kullananların yukarıdaki makaleye **atıf yapmasını** istiyor ve veri setini "araştırmacılara açık" olarak tanımlıyor.
- **Sayfanın söylemediği:** Sayfa **yeniden dağıtım, yeniden yayımlama veya yansılama hakkında hiçbir ifade içermiyor**.
- **Repodaki kayıt doğrulanamadı:** Projenin önceki fazlarında kaydedilen "atıf koşuluyla yeniden dağıtım serbest" ifadesi bugün yayıncı kaynağından **doğrulanamadı**.
- **Kitteki sonuç:** Bu nedenle bu fazın kuralı ("lisans şartları doğrulanmıyorsa dahil etme") uygulandı. CIC-IDS2017 PCAP baytları `--include-pcap` verilse bile kite **kopyalanmaz**. Kitte yalnız hash'leri, boyutları, kaynağı ve atıf metni vardır (`pcap/CITATION-CICIDS2017.txt`).
- **Windows paketi (Faz 4J-R kararı, seçenek b):** Bu kesitler yeni Windows paketine de **konmaz**. Paket politikası onları tam boyut ve SHA-256 ile tanır; herhangi bir yol, ad veya uzantıyla pakete girerse paketleme durur. Önceki rc1/rc2 paketleri değiştirilmedi ve bu kesitleri içerir; bunlar yeniden dağıtılmamalıdır.

### Sunumda nasıl gösterilir?

- **Uygulamadaki görünüm:** Katalog bu kayıtların hash'ini, kaynağını ve geçmiş araştırma sonuçlarını korur, ancak **"Dağıtıma dahil değil"** diye işaretler. İlgili replay düğmeleri pasiftir; Demo Studio sağlığı yalnız iki zorunlu proje kaydına göre değerlendirilir.
- **Suricata/Zeek iddiası yok:** Bu kesitler Suricata veya Zeek ile analiz edilmiş gibi **sunulmaz**.
- **DDoS kesiti:** DDoS dedektörü Shadow Mode'dadır; canlı alarm üretmez.

## 3. Motorlar ve üçüncü taraf yazılım

- **Kitte yazılım yok:** Bu kit Suricata, Zeek, Npcap, Wireshark/TShark, Python veya Node.js **içermez**.
- **Kurulum gerektiren motorlar:** Suricata (GPLv2), Zeek (BSD lisansı) ve Npcap (kendi lisansı) sunum bilgisayarına kendi resmî kurulumlarıyla yüklenir.
- **Uygulamanın içindekiler:** AğNöbet Windows paketindeki Python ve Node.js çalışma zamanları ile yazı tipleri kendi lisans dosyalarıyla birlikte gelir.

## 4. Kitte bulunmayanlar

Bu kit şunları **içermez**:
- parola, token veya anahtar;
- kullanıcı profili;
- gerçek SOC verisi;
- canlı yakalama;
- yakalama izni veya attestasyon.

Bu durum kit oluşturulurken otomatik olarak taranır; bulgu varsa kit oluşturulmaz.
