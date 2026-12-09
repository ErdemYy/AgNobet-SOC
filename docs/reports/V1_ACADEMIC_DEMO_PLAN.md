# AğNöbet v1.0 — 15 dakikalık akademik demo planı

**Plan** · 1 Aralık 2026. Sunum ve kanıt çekimi daha sonraki onaylı koşuma aittir. Aşağıdaki ekranlar mevcut kaynakta bulunur. Ekran görüntüleri, yeni PCAP ve video bu fazda üretilmedi. [Tasarım](V1_PHASE_4L_SECURITY_LAB_DESIGN.md)

## Demo modu ve kanıt kökeni

| Mod | Veri alanı ve kaynak | Ekranda gösterilecek sayılar |
| --- | --- | --- |
| **A · Golden PCAP** | Kendine ait DB/Redis/ACL ve `golden/<run-id>/`. Kabul betiğinin `correlation.pcap` SHA-256 değeri `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Kabul betiği motorları ve config digest’lerini sabitler. | Önceki RC2 kabulü **19.259 paket · 711 Suricata kaydı · 619 Zeek kaydı · 1.330 gözlem · 16 tespit · 3 vaka**. Yörünge sayfaları 1.330 gözlem. [Kabul betiği](../../scripts/v1_local_acceptance.py) · [RC2 kanıtı](V1_RC2_TEST_MATRIX.md) |
| **B · New Controlled Lab** | Ayrı DB/Redis/ACL ve `controlled/<run-id>/`. Onaylı yeni zararsız lab trafiği veya kaynağı etiketli offline sentetik örnekler. | Paket/engine/gözlem/tespit/vaka sayıları **henüz bilinmiyor**. Yalnız kendi run manifesti ve ölçümü sunulur. [Test kartları](V1_SECURITY_LAB_TEST_CASES.md) |

`apps/ingest/tests/data/golden/` arşivindeki gerçek engine günlükleri başka bir deterministik sentetik fixture’a aittir. Arşiv README’si SHA-256 `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`, Suricata 8.0.8 ve Zeek 9.0.1 kaydeder. Bu arşiv parser kanıtı olarak gösterilebilir. RC2 sayıları için ayrı rapor ve `c143…` manifesti kullanılır. [Parser arşivi](../../apps/ingest/tests/data/golden/README.md)

B modu ancak izole koşumu ve kanıtı hazırsa canlı gösterilir. Kararlı kaynak yoksa A modu da önceden hazırlanmış, yetkilendirilmiş kanıt paketi veya yedek video üzerinden sunulur. Her ekran ve sayaç aynı mod, run, UTC aralığı ve scope etiketi taşır. İzleyiciye sunulan vaka ID’si prova sonunda manifestten seçilir.

## 15 dakikalık akış

| Süre | Hocaya kısa açıklama | Açılacak ekran veya işlem | Beklenen görüntü ve başarı kanıtı | Hata halinde |
| --- | --- | --- | --- | --- |
| 00:00–00:45 | “AğNöbet, ağ gözlemlerini açıklanabilir tespit ve incelenebilir vaka kanıtına bağlıyor.” | Overview `/overview` ve açılış kartı | Mod/run etiketi ve üç ana veri seviyesi. | Etiketli açılış karesi. |
| 00:45–01:45 | “İki motor aynı dosyayı okuyor. Redis teslimatı, PostgreSQL kalıcı kayıtları taşıyor.” | Sistem akış diyagramı | PCAP→motor→stream→DB→SOC zinciri. | Yerel diyagram çıktısı. |
| 01:45–02:45 | “Yalnız özel test segmenti ve ayrı demo veri alanı kullanıyoruz.” | Lab ağ diyagramı ve sahiplik manifesti | Egress, loopback, iki modun ayrı veri alanları. | Önceden dışa aktarılmış diyagram ve redakte manifest. |
| 02:45–04:00 | “Bu zararsız canary imza yolunu görünür kılıyor. Davranış kurallarını hazır sentetik kanıtla değerlendirdik.” | LAB-02 kontrol kartı, yetkilendirilmiş B’de normal HTTP ve canary işleminin gösterimi | İki işlem etiketi veya dosyadaki karşılaştırma, varsa pasif kaydın referansı. | Önceden kaydedilmiş klip ve EVE özeti. |
| 04:00–05:00 | “Ekrandaki dosyayı SHA-256 ve paket sayısıyla run’a bağlıyoruz.” | Capture/manifest dosyası. Hazır dosya üzerinde `Get-FileHash -Algorithm SHA256` | Manifest hash’i, dosya boyutu, paket sayısı ve UTC eşleşir. | Redakte edilmiş doğrulama çıktısı. |
| 05:00–06:15 | “Suricata canary için SID veriyor. Zeek bağlantı ve protokol alanlarını çıkarıyor.” | `eve.json`, `conn.log`, `http.log` veya `dns.log` özetleri | SID `9000001`, motor sürümleri, satır referansları ve normalizasyon tablosu. | Aynı run’a ait paketlenmiş motor özeti. |
| 06:15–07:30 | “Bir motor kaydının Telemetry’ye hangi kaynakla geldiğini açıyorum.” | `/telemetry`, motor/run filtresi ve gözlem ayrıntısı | Kaynak, tür, UTC ve observation ID. | Run etiketli ekran ve redakte API JSON. |
| 07:30–08:45 | “Bu sinyal, açıklamadaki şartların ilgili zaman penceresinde sağlanmasıyla üretildi.” | `/detections`, rule ve sinyal ayrıntısı | Rule ID, config sürümü, metrik ve bağlı olaylar. | Önceden dışa aktarılmış sinyal JSON’u. |
| 08:45–10:15 | “Vaka kuralı birbirine uyan sinyalleri kalıcı üyelikle birleştiriyor.” | `/incidents`, vaka ayrıntısı, timeline ve evidence | Vaka ID, kural, sinyal üyeliği ve gözlem referansı. | B’de vaka oluşmadıysa neden ve A’dan ayrı etiketli örnek. |
| 10:15–11:45 | “Bu 3D düzen, kaydedilen bağlantıları ve seçili vakanın kanıt bağını gösteriyor.” | `/orbital`, topology ve incident görünümü | Uç, yön, edge, exact observation ID ve görünür kapsam. | WebGL kaybında SVG/HTML semantik liste ve evidence panel. |
| 11:45–13:00 | “Aynı olayın tekrarı ve yetkisiz erişim, ayrı kabul kontrolleriyle ölçüldü.” | NC-04/05 kanıtı ve iki consumer grubunun özeti | Replay sayaçları, DB delta’ları ve scope dışı 404. | Redakte RC2 tarihsel tablosu ve varsa B sonuç kartı. |
| 13:00–14:00 | “ML ekranındaki inference araştırma kapsamındadır. Uygulanan vaka kuralları ayrı çalışır.” | `/ml`, etiketli mevcut model/inference ekranı | `research_only` etiketi veya kaynakta kayıt sınırı. | Araştırma etiketi ve kayıt modelini gösteren kaynak kartı. |
| 14:00–15:00 | “Bu kapsam yerel ve sentetik. Genel HTTP anomalisi, tüm imzalar veya üretim geçerliliği için burada ölçüm yok.” | Kapanış, yetenek ve negatif kontrol özeti | Veri kökeni, test sonucu ve açık kapılar net. | Tek sayfalık sonuç özeti. |

## Gelecekteki kanıt paketi ve video

| Dosya grubu | İçerik ve kabul |
| --- | --- |
| `manifest.json`, `sha256.txt`, `architecture`, `lab-network` | HEAD, run, mod, UTC, roller, sürümler, config hash, segment sınırı, dosya envanteri ve hash’ler. Tasarım diyagramları kaynak/durum etiketli. |
| `capture.pcap`, `engine-summary.json`, `validation.json` | Varsa onaylı sentetik kayıt, boyut/paket/hash, EVE ve Zeek çıktı sayıları, retler ve satır referansları. |
| `screens/`, `observations.json`, `detections.json`, `incidents.json`, `orbital.json` | Gerçek AğNöbet ekranları, exact ID zinciri, redakte API eşlikçileri, Yörünge incident ve HTML/SVG geri dönüşü. |
| `acceptance.md`, `safety.md`, `limitations.md` | LAB/NC sonucu, kanıt yolu, verinin kapsamı, yanlış pozitif/negatif değerlendirmesi, beklenen boş sonuçlar ve açık durumlar. |
| `fallback.mp4`, `fallback-cues.md` | Onaydan sonra çekilecek yedek video. Sıra mod/manifest → motor özeti → Telemetry → Detection → Incident evidence → Yörünge → replay/404 → ML ve sınırlamalar. |

Yedek video için 4–5 dakika planlanır. İlk kareye mod, run ve UTC etiketi koyun. Aynı vaka ve evidence ID’sini Telemetry’den Yörünge’ye görünür tutun. Son karede araştırma sınırı, kanıt kökü ve ölçüm tarihi bulunsun. Tarayıcı bildirimleri, oturum bilgileri ve kişisel veri çekim kapsamı dışındadır. Dış sunum öncesinde ekran, terminal ve ses kaydını redaksiyon açısından inceleyin.
