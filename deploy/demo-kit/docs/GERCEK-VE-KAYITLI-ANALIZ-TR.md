# Gerçek Analiz, Kayıtlı Analiz ve Replay Arasındaki Farklar

AğNöbet ekranında bir sonuç gördüğünüzde, onun **nereden geldiğini** her zaman söyleyebilmelisiniz. Aşağıdaki tablo, sunumda karşılaşacağınız beş sonuç türünü ayırır.

| Tür | Ekrandaki etiket | Nasıl üretildi | Sunumda nasıl söylenir |
|---|---|---|---|
| **Gerçek (çevrimdışı) analiz** | Gerçek analiz / motor sürümleri | Suricata ve Zeek bu bilgisayarda o anda PCAP'i işledi. | "Motorlar bu kaydı şimdi analiz etti." |
| **Önceden kaydedilmiş analiz** | Önceden kaydedilmiş analiz | Daha önce gerçek Suricata 8.0.8 ve Zeek 9.0.1 ile üretildi (2026-12-11). Sonuç dosyası SHA-256 ile sabitlenmiştir. | "Bu, daha önce gerçek motorlarla üretilmiş ve değiştirilemeyen kayıtlı sonuçtur; şimdi yeniden çalıştırılmadı." |
| **Offline replay** | `offline_replay` / OFFLINE REPLAY | Kurulumda bulunan sabit bir kayıt canlı IDS hattından geçirildi. Canlı sayaçlara eklenmez. CIC-IDS2017 kesitleri dağıtılmadığı için bu pakette ilgili replay'ler pasiftir. | "Kayıtlı trafik canlı tespit kuralından geçirildi; bu canlı ağ değildir." |
| **Shadow Mode** | Shadow / Gölge | Dedektör çalışır ve aday kaydeder ama **alarm ve olay üretmez**. | "Bu dedektör henüz canlı alarm için doğrulanmadı; yalnız gözlem yapıyor." |
| **Canlı tespit** | CANLI | Yalnız izinli ve izole lab ağında, açık onayla, gerçek zamanlı yakalama. | Bu sunumda **gösterilmez**; koşulları sağlanmadı. |

## Kayıt türleri

| Kayıt | Tür | Motor kanıtı |
|---|---|---|
| `agnobet-lab-fixture.pcap` | Sentetik, projenin kendi üretimi | Kayıtlı Suricata/Zeek analizi var (24 olay, `sid 9000001` kanaryası) |
| `agnobet-detection-scenarios.pcap` | Sentetik, projenin kendi üretimi | Kayıtlı Suricata/Zeek analizi var (837 olay; PortScan, DNS tünelleme, DGA, SSH burst, beaconing, yüksek hacimli çıkış) |
| `cicids2017-portscan` | Kamu veri seti kesiti — **dağıtılmaz** | Katalogda hash ve geçmiş araştırma sonucu. Suricata/Zeek analizi yok; canlı tespit değil. |
| `cicids2017-dos` | Kamu veri seti kesiti — **dağıtılmaz** | Katalogda hash ve geçmiş bağlam. Tespit iddiası yok. |
| `cicids2017-ddos` | Kamu veri seti kesiti — **dağıtılmaz** | Katalogda hash ve geçmiş bağlam. DDoS dedektörü Shadow Mode'da. |

## Sık yapılan hatalar

- **Sentetik kayıt:** sentetik bir kaydı "gerçek saldırı trafiği" diye sunmayın. Bunlar deterministik üreteçlerle oluşturulmuş lab trafiğidir.
- **CIC-IDS2017 sonucu:** CIC-IDS2017 replay sonucunu "Suricata/Zeek bu saldırıyı buldu" diye sunmayın.
- **Shadow aday:** Shadow Mode adaylarını "tespit edilen saldırı" diye sunmayın.
- **Kayıtlı sonuç:** kayıtlı analizi "şimdi çalıştırdık" diye sunmayın.

## Bütünlük nasıl korunuyor?

- **PCAP pinleri:** her PCAP'in SHA-256 değeri uygulamadaki katalogda sabittir. Hash uyuşmazsa kayıt "Kısıtlı" olur ve kullanılmaz.
- **Kayıtlı sonuç pini:** kayıtlı sonuç dosyasının SHA-256 değeri sabittir. Dosya değişirse uygulama onu reddeder.
- **Kit doğrulaması:** USB kitindeki her dosya `MANIFEST-SHA256.txt` ile `scripts\verify-kit.ps1` tarafından doğrulanır.
