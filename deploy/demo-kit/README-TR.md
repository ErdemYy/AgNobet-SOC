# AğNöbet Demo Kit (USB)

Bu klasör AğNöbet bitirme projesi sunumu için taşınabilir bir pakettir.

> **Önemli:**
> - Bu klasör uygulamayı, Suricata'yı veya Zeek'i USB'den **çalıştırmaz**.
> - Motorlar sunum bilgisayarında kurulu olmalıdır.
> - Motor yoksa Demo Studio **önceden kaydedilmiş analiz** sonuçlarını açıkça bu etiketle gösterir.

## İçerik

| Klasör | İçerik |
|---|---|
| `scenarios/` | 10 senaryonun tanımı (`scenarios.json`) |
| `pcap/` | Kayıt listesi (`RECORDINGS.json`), lisans ve atıf bilgisi; izin verildiyse PCAP dosyaları |
| `reports/` | Faz raporları ve Demo Studio final raporu |
| `presentation/` | Türkçe sunum rehberi (Markdown, HTML ve varsa PDF) |
| `fallback/` | Hash ile sabitlenmiş kayıtlı analiz sonuçları |
| `scripts/` | `verify-kit.ps1` (hash doğrulama), `check-readiness.ps1` (salt okunur hazırlık) |

## Kullanım

1. **Hash'leri doğrulayın:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
   ```
2. **Bilgisayarı kontrol edin.** Bu adım hiçbir şeyi başlatmaz:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
   ```
3. **AğNöbet'i ayrı bir sunum profiliyle başlatın.**
4. **Demo Studio'yu açın:** Demo Studio → PCAP Analiz Merkezi → PCAP/PCAPNG seç. Ardından USB'deki `pcap/` klasöründen bir kayıt seçin.

## Kayıtlar hakkında

- **Sentetik lab kayıtları:** Proje içindeki deterministik üreteçlerle üretilmiştir ve "Sentetik" olarak etiketlenir. Gerçek yakalama değildir.
- **CIC-IDS2017 kesitleri:**
  - Kaynak UNB Canadian Institute for Cybersecurity'dir.
  - Atıf koşuluyla yeniden dağıtım serbesttir (`pcap/CITATION-CICIDS2017.txt`).
  - Bu kesitler canlı IDS replay içindir; Suricata/Zeek çevrimdışı senaryosu olarak sunulmaz.
- **UDP/ICMP flood:** Bu senaryo için kitte PCAP **yoktur**. Yalnız pencere değerlendirme kanıtı vardır.
