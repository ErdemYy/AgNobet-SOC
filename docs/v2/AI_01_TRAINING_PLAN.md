# AI-01 Eğitim Planı · DETECT-01B

21 Aralık 2026. **Bu belge bir plandır.** Bu turda model eğitilmedi, veri indirilmedi, model etkinleştirilmedi. Botnet modeli kapalı kalır (`gate: blocked`). Aşağıdaki her indirme ve eğitim adımı, gerekçe ve kaynak ihtiyacıyla birlikte ayrıca kullanıcı onayı bekler.

> **22 Aralık 2026:** Yeni ortak şema `agnobet-live-window-v1` ve model arayüzü hazır; eğitim onayı hâlâ yok. Bölme ve etiket kuralları geçerli. [AI_01_FEATURE_PIPELINE_REPORT.md](AI_01_FEATURE_PIPELINE_REPORT.md) · [AI_01_DATA_REQUIREMENTS.md](AI_01_DATA_REQUIREMENTS.md)

> **AI-01A, 22 Aralık 2026:** İlk geliştirme eğitimi yapıldı; etkinleştirme yok. [AI_01A_TRAINING_REPORT.md](AI_01A_TRAINING_REPORT.md)

## 1. Amaç ve kapsam

Amaç, yalnız canlı sensörün ürettiği özelliklerle (`LIVE_FEATURE_CONTRACT.md`) çalışan bir **gölge** model adayı geliştirmektir. Aday, V1 kural setinin yerine değil yanına konur. Hiçbir zaman otomatik engelleme yapmaz.

Öncelik sırası:

1. **Hedef pencere flood adayı** (`agnobet-target-window-v1` ve gölge ek özellikleri). V1'in kaçırdığı ya da yanlış sınıfladığı pencereler üzerinde.
2. **Akış düzeyinde botnet/C2** (`agnobet-pcap-flow-v1`). Önceki ağlar arası test başarısız oldu: 663 akıştan 13'ü yakalandı, alan kökeni AUC 0,993. Yeni veri olmadan yeniden denenmez.

## 2. Özellik sözleşmesi

- **Yalnız** `agnobet-pcap-flow-v1` (16), `agnobet-target-window-v1` ve `-relative-v1` (11) ile `flood_shadow` ek sayaçları kullanılır: `syn_raw`, `syn_unique`, `syn_answered`, `udp_prior`, `udp_unmatched`, kalite bayrakları.
- Ek sayaçlar canlıya eklenmeden onlarla eğitilen model canlıya taşınamaz. Önce sensör tarafında uygulanmaları ve `verify_pcap_features` benzeri bir eşlik testi gerekir.
- Adres, zaman ve host kimliği yasaktır.

## 3. Veri uyumluluğu

| Veri | Sözleşmeye uyum | Kullanım |
|---|---|---|
| CSE-CIC-IDS2018 21 Şubat (yerel, bütün) | PCAP'ten aynı kodla üretilebilir | **Yalnız geliştirme.** Önceden incelendi, tek yakalama, takvim etiketi. |
| CICIDS2017 Cuma (yerel kesitler) | PCAP'ten | Geliştirme ve 2018'den çapraz gün denemesi. Bağımsız değil. |
| CTU-13 Sc6/Sc12 (yerel) | PCAP'ten, botnet | Geliştirme |
| UNSW-NB15 | **Uyumsuz** (Zeek conn) | Kullanılmaz |
| Bağımsız kabul verisi | **Yok** | Edinilmesi gerekir (§7) |

## 4. Ağlar arası ayrım ve sızıntı önleme

1. Bölme birimi **yakalama** ya da **saldırı oturumu**dur. Pencere ya da akış düzeyinde rastgele bölme yapılmaz.
2. Aynı ağdan, aynı günden ve aynı kurbandan gelen bütün parçalar tek grup sayılır (`cic2018_eval.CAPTURE_GROUP`).
3. Normal trafik pencereleri de gruplara göre ayrılır. Aynı Benign pencere eğitimde ve testte yer almaz.
4. Takvim sınırlarının çevresi (`Embargo`) iki bölümün de dışında tutulur.
5. Eşik ve kalibrasyon yalnız doğrulama bölümünde seçilir. Test bölümü bir kez, sonda açılır.
6. Kabul testi verisi geliştirme sırasında **hiç okunmaz**. Okuyucu (`deflate_pcap`) yalnız açıkça adı verilen üyeleri açar.

## 5. Etiket kalitesi

- Takvim etiketi zayıf etikettir. Her pozitif birim için saldırı payı (hedefe gelen paketlerin ne kadarının saldırı aracından geldiği) ölçülmeden sonuç raporlanmaz.
- Bağımsız olay referansı olmayan veriyle elde edilen her sonuç "geliştirme" etiketiyle raporlanır.

## 6. Model alternatifleri

| Seçenek | Artı | Eksi |
|---|---|---|
| Eşik kuralı ve gölge karar ağacı (bugünkü `flood_shadow`) | Açıklanabilir, eğitim gerektirmez | Elle tasarım |
| Lojistik regresyon (göreli pencere özellikleri) | Az veriyle kararlı, kalibre edilebilir | Doğrusal |
| LightGBM | Önceki altyapı hazır (`model_lab`) | Ağlar arası aktarımda başarısız oldu (2018→2017 AUC 0,59) |
| Hedef başına tek sınıf taban çizgisi (ör. robust z-skoru, Isolation Forest) | Saldırı etiketi gerektirmez | Flash crowd'u ayıramaz. Bağımsız negatif gerekir. |

**Öneri:** Önce lojistik regresyon ve tek sınıf taban çizgisi denenir. LightGBM ancak bunlar ağlar arası doğrulamada başarısız olursa ve yeterli veri varsa denenir.

## 7. Bağımsız kabul ölçütleri (kullanıcıyla birlikte belirlenecek)

Önceden kaydedilecek ve sonuç görüldükten sonra değiştirilmeyecek koşullar:

1. `METRIC_GATE` geçilmeli: bağımsız etiket, en az 30 pozitif birim, en az 30 negatif birim, en az 2 bağımsız yakalama.
2. Test yakalaması eğitimde kullanılan hiçbir ağdan, günden ya da oturumdan gelmemeli.
3. Sınıf başına precision, recall, F1, PR-AUC, yanlış alarm ve çekimserlik birlikte raporlanmalı.
4. V1 ile aynı birimde karşılaştırılmalı. Model V1'in doğru bulduğu bir birimi kaçırıyorsa ayrıca gösterilmeli.
5. Sayısal alt sınırlar (ör. en düşük recall, en yüksek yanlış alarm oranı) **kullanıcı tarafından** belirlenir. Bu belge bir sayı önermez.

## 8. Onay gerektiren adımlar ve kaynak ihtiyacı

| Adım | Gerekçe | Kaynak | Durum |
|---|---|---|---|
| A. Bağımsız ikinci DDoS yakalaması edinme (farklı ağ ve kurban, saldırgan günlüğüyle) | Kapının "bağımsız etiket" ve "≥ 2 yakalama" koşulları | Bilinmiyor. Aday kaynak, boyut ve lisans önce yayıncı sayfasından okunmalı. Disk: `C:`'de 29 GB boş, akış hâlinde işlenmeli. | **Onay bekliyor** |
| B. İzole laboratuvarda etiketli flood ve zor negatif üretimi | Saldırgan tarafı günlüğü bağımsız etiket sağlar | Mevcut sanal lab (`lab_live`). Fiziksel ağ yok. | **Onay bekliyor.** Güvenlik sınırı nedeniyle bu turda yapılmadı. |
| C. Ek sayaçların canlı sensöre eklenmesi (gölge) | Özellik sözleşmesi | Kod değişikliği ve eşlik testi | **Onay bekliyor** |
| D. Lojistik regresyon ve taban çizgisi eğitimi (yalnız geliştirme verisi) | Model alternatifi | CPU, < 1 GB RAM, dakikalar | **Onay bekliyor** |
| E. Bağımsız kabul testi | Kabul | A veya B'ye bağlı | A veya B olmadan yapılamaz |
