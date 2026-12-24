# Bağımsız Doğrulama Protokolü · DETECT-02A

21 Aralık 2026. Bu protokol bağımsız değerlendirme verisinin ne olması gerektiğini ve modellerin hangi sözleşmeyle karşılaştırılacağını tanımlar. Mevcut CSE-CIC-IDS2018 verisi **geliştirme verisi** olarak kalır (`DATASET_LABEL_VALIDATION.md`). Kapı gevşetilmedi.

## 1. Bağımsız veri gereksinimleri

| Gereksinim | Kural | Mevcut 2018 verisi |
|---|---|---|
| Güvenilir etiket kaynağı | Etiket sensör dışından gelmeli: saldırgan tarafı araç günlüğü ya da hedef uygulama günlüğü. Hem dosya hem içerik SHA-256 ile deftere bağlanır. Takvim aralığı tek başına yetmez. | ✗ (takvim) |
| Ayrı oturumlar | Her saldırı sınıfı en az iki ayrı oturumda: farklı gün ya da farklı ağ. Bir oturumun parçaları tek yakalama grubudur. | ✗ (tek grup) |
| Normal trafik ve meşru yük | Her sınıf için negatif kontrol: sıradan web, yoğun ama meşru yük (flash crowd), yedekleme ya da büyük indirme, video akışı. Etiketi de bağımsız doğrulanmış olmalı. | ✗ (kurban normal trafiği 5 sn'de ≤ 37 paket) |
| Eğitim/test ayrımı | Bölme birimi oturum ya da yakalama grubudur. Aynı oturumun ve aynı normal trafik penceresinin iki bölümde yer alması yasak. | Kısmen |
| Sızıntı önleme | Adres, host adı, zaman damgası ve günün saati özellik olamaz. Takvim sınırındaki pencereler (`Embargo`) dışarıda kalır. Eşik yalnız doğrulama bölümünde seçilir. Test bölümü bir kez açılır. | — |
| Sınıf bazında değerlendirme | Her sınıf için ≥ 30 pozitif birim ve ortak ≥ 30 negatif kontrol. Belirsiz birimler ne pozitif ne negatif sayılır. | ✗ |
| Lisans ve köken | Yayıncı, URL, lisans metni, indirme tarihi, dosya SHA-256 değeri. Yeniden dağıtım koşulu yazılı olmalı. | Lisans yerelde kayıtlı değil |

## 2. Akış

1. **Ön kayıt.** Senaryolar, örneklem, birim tanımı, mekanizmalar ve kabul alt sınırları (kullanıcı belirler) koşudan önce bir dosyaya yazılır. Dosyanın SHA-256 değeri raporda yer alır.
2. **Toplama.** Bağımsız etiket üreten kaynak ile sensör ayrı süreçlerdir. Etiket dosyası sensöre verilmez.
3. **Defter.** Her birim `research.validation.lab.Ledger`'a eklenir. Zincir bozuksa rapor üretilmez.
4. **Değerlendirme.** `report()` sınıf başına sayım, oran (yalnız kapı geçerse), çekimserlik, negatif kontrol yanlış adayı ve gecikme türlerini ayrı verir.
5. **Yorum.** Paket, akış ve pencere düzeyindeki sonuçlar karıştırılmaz. Çevrimdışı gecikme canlı gecikme olarak sunulmaz.

## 3. Model eğitim sözleşmesi (kesinleştirildi)

Eğitim **başlatılmadı**. Bu bölüm, onay verildiğinde uyulacak koşullardır.

| Madde | Kural |
|---|---|
| Özellik kaynağı | Yalnız `LIVE_FEATURE_CONTRACT.md`'deki şemalar: `agnobet-pcap-flow-v1` (16), `agnobet-target-window-v1` ve `-relative-v1` (11). Gölge sayaçları ancak sensöre eklendikten ve eşlik testi geçtikten sonra kullanılabilir. |
| Özellik üretimi | Eğitim verisi canlıdakiyle aynı fonksiyonla, aynı snaplen ve aynı durum sınırlarıyla üretilir. `.deflate` kayıtları `deflate_pcap` ile akış hâlinde okunur. |
| Etiket | `ReferenceLabel`. Model girdisi etiket kaynağını görmez. |
| Bölme | Yakalama grubu düzeyinde. Test grubu eğitimde ve eşik seçiminde kullanılmaz. |
| Çıktı | Model `candidate` ya da `no_candidate` ve sürekli bir skor üretir. `verifiedClass` üretmez. Skor varsa PR-AUC hesaplanır. |
| Durum | Kabulden sonra bile önce gölge kipte. Otomatik müdahale yok. |

## 4. Yaklaşımların karşılaştırılması

Dört yaklaşım aynı defterde **ayrı mekanizma** olarak kaydedilir. Aynı birimlerde, aynı kapıyla karşılaştırılır.

| Mekanizma | Örnek | Girdi | Not |
|---|---|---|---|
| Kural tabanlı | V1, `flood_shadow` | Pencere sayaçları | Referans. Eşikler değişmez. |
| Denetimli sınıflandırma | Lojistik regresyon, LightGBM | Akış ya da pencere özellikleri | Ağlar arası aktarım önceden başarısız oldu (2018→2017 AUC 0,50–0,59) |
| Davranışsal anomali | Hedef başına taban çizgisi, `ddos_relative_window` | Göreli pencere özellikleri | Saldırı etiketi gerektirmez, ama bağımsız negatif gerektirir |
| Kanıt birleştirme | Ağ penceresi ve uygulama telemetrisi (`app_telemetry.correlate`) | İki kaynak | En fazla `corroborated` aday. Sınıf doğrulamaz. |

Karşılaştırma ölçütleri:

- sınıf başına recall ve precision,
- negatif kontrol yanlış aday oranı,
- çekimserlik,
- paket zamanı gecikmesi,
- bir mekanizmanın V1'in yakaladığı birimi kaçırdığı durumlar (ayrı listelenir).
