# MASTER-12B · Modem markasından bağımsız cihaz algılama

27 Aralık 2026 · Dal `master-12/device-inventory` · MASTER-12'nin devamı

Bağlı belgeler: [cihaz envanteri](MASTER_12_DEVICE_INVENTORY.md) · [ağ haritası](MASTER_12_NETWORK_MAP.md) · [API](MASTER_07_INVENTORY_API.md) · [test raporu](MASTER_12_TEST_REPORT.md) · [entegrasyon](MASTER_12_INTEGRATION_HANDOFF.md)

**Durum:** Kod ve çevrimdışı testler tamam. **Hiçbiri gerçek ağda denenmedi**; bütün sonuçlar uydurma verilerledir. Trafik kaydına, Docker'a, ağ ayarlarına ve MASTER-14 dosyalarına dokunulmadı.

## Kısa cevap

- AğNöbet cihazları modeme bağlanmadan, modem markasını bilmeden listeler. Modem listesi yalnız ek bir kaynaktır.
- Modem listesi olmadan **ağdaki toplam cihaz sayısı bilinemez** ve bir cihazın bağlı olduğu **kesinleşemez**. Ekran bunu yazar.
- Cihaz görmek için iki koşul değişmedi: izleme izni açık olmalı ve kimlik için "Windows'un cihaz belleği" kaynağı açılmalı.

## Modemden bağımsız çalışanlar

| Özellik | Kaynak | Modem gerekir mi |
|---|---|---|
| Bağlantı türü: Wi-Fi, kablo, mobil hat, VPN | Windows bağdaştırıcı listesi | Hayır |
| Ağ değişimini fark etme ve ağları ayırma | Windows bağdaştırıcı listesi, ağ geçidinin izi | Hayır |
| Cihaz listesi | Windows komşu önbelleği, bu bilgisayarın trafiği | Hayır |
| Yeni cihaz bildirimi ve geçmişi | Cihaz hafızası | Hayır |
| Ağ başına ayrı geçmiş, ad ve yer | Kullanıcı ve cihaz hafızası | Hayır |
| Yazıcı ve bazı bilgisayarları tanıma | Windows'ta kurulu yazıcılar, zaten yapılmış bağlantılar | Hayır |
| "Bağlı, doğrulandı" durumu ve toplam sayı | Kullanıcının verdiği güncel liste | **Evet** (veya erişim noktası) |

Bağlantı bilgisi yalnız sayfa açıkken veya izleme sürerken, 5 saniyede bir okunur. İzleme kapalıyken de görünür.

## Kesin, güçlü, olası, tahmin

| Bilgi | Düzey | Neden |
|---|---|---|
| Wi-Fi, kablo, mobil hat | Kesin | Windows bildirir |
| Ağ geçidi | Kesin | Windows'un kullandığı çıkış noktası |
| Kullanıcının yazdığı ad ve tür | Kesin | Kişinin sözü her kaynağın üstündedir |
| "Bağlı, doğrulandı" | Kesin | Yalnız iki dakikadan yeni liste ile |
| Windows'ta kurulu ağ yazıcısı | Güçlü kanıt | Yazıcının adresi eşleşir; adres el değiştirmiş olabilir |
| Yazıcı (515, 631, 9100) ve bilgisayar (3389) | Olası | Bu bilgisayar o hizmeti kullanmış ve cevap almış |
| Verilen listedeki tür | Olası | Listeyi hazırlayanın sözü |
| VPN açık | Tahmin | Sürücü adı veya tünel türü |
| Telefonun paylaştığı internet | Tahmin | Bilinen adresler; bir modem de aynısını kullanabilir |
| Üreticiden çıkan tür | Tahmin | Tür yerine yazılmaz; "Bilinmeyen" yanında ayrı durur |
| Telefon, tablet, akıllı televizyon | Çoğunlukla **bilinmez** | Pasif kaynaklarda güvenilir kanıt yok; kullanıcı yazar veya liste söyler |

Aynı güçteki kaynaklar çelişirse tür yazılmaz ve çelişki söylenir. Birçok tür cihaz yapan üreticiler (Apple, Samsung, Google, Xiaomi, HP, Canon) tahmin için bile kullanılmaz.

## Ağ değişince

1. Yeni ağın kayıtları listeye alınmadan önce çıkış noktası, izlenen ağınkiyle karşılaştırılır.
2. Farklıysa okuma atılır, önbellek temizlenir, ekran "Ağ değişti" der. Yeni ağ için izleme yeniden başlatılır.
3. Emin olunamıyorsa da okuma kullanılmaz (`network_not_confirmed`).
4. Bildirimler, öğrenme süresi ve geçmiş ağa aittir. Aynı cihaz iki ağda iki ayrı kayıttır.
5. Değişiklik iki okumada aynı kalırsa sayılır; IPv6 önekinin veya kiralanan adresin yenilenmesi ağ değişimi değildir.

## Cihaz durumları

| Ekrandaki ad | Anlamı |
|---|---|
| Bağlı, doğrulandı | Güncel liste "bağlı" diyor |
| Şu sıralar görülen | Son bir dakikada trafik görüldü veya Windows "erişilebilir" diyor |
| Daha önce görülen | Hafızada var, şu anda görülmüyor |
| Yeni | Bu ağda ilk kez görüldü, henüz bakılmadı |
| Durumu belirsiz | Kayıtta var, bağlı olup olmadığı bilinmiyor |

"Çevrimdışı" diye bir durum yoktur; trafik üretmeyen cihaz böyle gösterilmez. Yalnız ağ geçidi görülüyorsa ekran, ağın cihazları birbirinden gizliyor olabileceğini söyler.

## Bildirimler

- Yeni cihaz bir kez bildirilir. On dakika içinde gelenler tek bildirimdir; gizli adres kullananlar bir gün boyunca toplanır.
- Bildirim saldırı demez, hiçbir şeyi engellemez ve tanınan cihazın uyarılarını susturmaz.
- Geçmiş hangi ağ, kaç cihaz, bakıldı mı sorularını yanıtlar. Bildirim kapalıyken olanlar "bildirim kapalıydı" diye yazılır.

## Gizlilik ve saklama

| Veri | Süre |
|---|---|
| Ağ kaydı | Son görülmeden sonra 90 gün; ad veya yer verilmişse 365 gün; en çok 64 ağ |
| Bildirim geçmişi | 90 gün, en çok 200 kayıt |
| Cihaz kaydı | MASTER-12'deki gibi: 14, 90 veya 365 gün |
| Bağlantı değişiklikleri | Yalnız bellekte, son 20 |

- Hafıza varsayılan kapalıdır ve kayıtlar hesaba özeldir. Ham IP, MAC ve Windows'taki Wi-Fi adı saklanmaz; Wi-Fi adı hiç okunmaz, ağa adı kullanıcı verir.
- "Ağı unut" cihazlarını ve bildirimlerini birlikte siler. Tablet ad verebilir, silemez.
- Yalnız okunan iki yeni yerel kaynak: Windows'un ağ yazıcısı listesi (kayıt defteri) ve kurulu Wireshark'ın üretici listesi (`tshark -G manuf`, yakalama değildir). Ağa hiçbir şey gönderilmez.

## Bilinen sınırlar

- Komşu önbelleği ağdaki her cihazı içermez.
- Modemde çalışan veya tanınmayan sürücü kullanan VPN görülmez. Ekran "VPN yok" demez, "VPN görülmedi" der.
- Her açılışta farklı donanım adresi kullanan bir telefon paylaşımı her seferinde yeni ağ gibi görünebilir.
- Gizli adresli telefon, adresini değiştirince yeni cihaz gibi görünür.
- Bu bilgisayarın kendi paylaştığı internete bağlananlar listelenmez.
- Ağ geçidi aynı kalan iki ağ (örneğin aynı modemin misafir ağı) tek ağ sayılabilir.

## Test sonuçları

| Denetim | Sonuç |
|---|---|
| Sunucu: ağ ortamları, hafıza, envanter, modem çevirici, paket modülleri, tek yakalama | 200 geçti |
| Sunucu: canlı ağ, kullanıcı, yetki, kaynak bütünlüğü, tablet, paket kuralları | 189 geçti, 5 atlandı |
| Arayüz birim testleri (tamamı) | 1169 geçti |
| TypeScript, ESLint, renk karşıtlığı, Ruff | Temiz, yeni bulgu yok |
| Ekran: 320, 390, 820, 1366, 1440 piksel (uydurma veriyle) | Yatay taşma yok |

| İstenen durum | Test (`test_network_environments.py`) |
|---|---|
| Ev ağı, Ethernet, mobil hotspot | `test_the_kind_of_link_is_told_with_its_ground`, `test_a_cable_in_the_hotspot_range_is_no_hotspot` |
| Ağ değişimi | `test_devices_of_the_next_network_never_enter_the_record_of_the_last`, `test_each_network_has_its_own_history_and_name` |
| Cihaz izolasyonu | `test_an_access_point_that_keeps_devices_apart` |
| VPN | `test_a_vpn_is_no_network_of_devices_and_says_what_it_carries` |
| IPv4 ve IPv6, 100'den çok cihaz | `test_150_devices_with_two_addresses_each` |
| Rastgele MAC | `test_private_addresses_are_gathered_for_a_day` |
| Eksik veri, kaynak kesintisi | `test_a_source_that_fails_is_unknown_and_not_offline`, `test_a_reading_without_the_gateway_is_not_used` |
| Sessiz cihaz | `test_a_silent_device_is_never_called_offline` |

## Kayıttan sonraya kalanlar

1. Gerçek Windows bağdaştırıcı ve yazıcı listesi okuması. Bellek düzeni SDK başlığıyla karşılaştırıldı, gerçek çağrı yapılmadı.
2. Gerçek ev ağı, telefon paylaşımı, kablo ve VPN arasında geçiş.
3. Bütün sunucu testleri, `e2e-windows`, `next build`, paketleme.
4. Gerçek tablette ağ adı verme ve silmenin reddedilmesi.
