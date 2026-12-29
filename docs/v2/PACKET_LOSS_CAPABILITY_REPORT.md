# LIVE-02 · Paket kaybı hangi noktada ölçülebilir?

**Mevcut Windows hattında çekirdek ve arayüz kaybı ölçülemiyor.** İki değer ve kayıp oranı null kalır. Desteklenmiyor ifadesi bu entegrasyon için geçerlidir. Donanımın tüm yetenekleri hakkında karar vermez.

## Kaynak incelemesi

[Npcap pcap_stats](https://npcap.com/guide/wpcap/pcap_stats.html) açık yakalama tanıtıcısının sayaçlarını döndürür. Filtreleme ve platform farkları alım sayısını etkiler. Desteklenmeyen `ps_drop` veya `ps_ifdrop` sıfır görünebilir. Başka bir tanıtıcıdaki istatistik bu oturumun kanıtı olamaz.

[dumpcap kılavuzu](https://www.wireshark.org/docs/man-pages/dumpcap.html) ve kurulu 5.0.0 yardım çıktısı incelendi. [Ürün](../../deploy/professional-live/capture.py) tanıtıcıyı dumpcap içinde tutuyor. `-P -w -` klasik PCAP kayıtlarını tek borudan aktarır. Bu biçimde arayüz istatistik blokları yoktur. `-q` sayım bildirimlerini bastırır, stderr atılır. `-S` ayrı arayüz istatistiği modudur. Mevcut filtreli okumaya ait güvenilir, ayrıştırılmış iki kayıp sayacı sağlamaz. İkinci yakalama, stderr metni toplama, sürücü değişikliği veya PCAPNG geçişi yapılmadı. Yönetici yetkisi ve AdminOnly bu eksikliği gidermez.

| Ölçüm noktası | Kaynak | Yorum |
|---|---|---|
| Uygulamaya ulaşan kayıt | `traffic.accounting.recordsObserved` | Tam PCAP zarfı okunduktan sonra, adres ve IP kabulünden önce. NIC toplamı değildir. |
| İşlenen IP paketi | `packetsProcessed` ve `session.packets` | Yerel kapsamdan geçen IP kaydı. Her dedektörün başarıyla değerlendirdiği anlamına gelmez. |
| Çekirdek tamponu | `kernelDropped` | null, bu boruda desteklenmiyor |
| Arayüz veya sürücü | `interfaceDropped` | null, bu boruda desteklenmiyor |
| Özellik kapasitesi | `featureCapacityDrops` | Özellik hattı ölçüyorsa sayı, yoksa null |
| IDS kapasitesi ve hatası | `idsCapacityEvents`, `idsErrors` | Uygulama olayı ve hata sayısı. Paket biriminde değildir. |
| Ayrıştırma | `parseErrors` | Yakalama okuyucusunun raporladığı hatalar. Kabul edilmeyen her IP kaydı ayrıştırma hatası değildir. |
| Akış tahliyesi | `flowTableEvicted` | Tablo kapasitesinden çıkan akış. Ölçüm yoksa null. |
| Telemetri örnek kaybı | `telemetrySamplesLost` | null, uçtan uca örnek sıra numarası ve teslim doğrulaması yok |

Yeni sayaçlar yalnız runtime-v2 içindedir. Başlamamış oturumda iki kayıt sayacı null, başlayan oturumda ölçülen sıfır geçerlidir. Fark, kapsam dışı veya işlenmekte olan kayıt içerebilir. Fiziksel kayıp tahmini yapılmaz. Örnek aralıkları, tekrarlar ve sayaç sıfırlamaları süreklilik kanıtıdır, düşen paket sayısı değildir.

Gelecekte aynı tanıtıcıyla ilişkilendirilmiş, destek durumunu bildiren ve kontrollü kapanışta da okunabilen kaynak aranmalıdır. Ayrı izinli izole doğrulamada bilinen referansla filtre kapsamı, sayaç başlangıcı ve sıfırlama semantiği gösterilmeden oran yayımlanmamalıdır.
