# AğNöbet · Hoca gösterimi

Windows x64 adayını boş bir dizine çıkarın ve `Agnobet-Professional-SOC.cmd` dosyasını çalıştırın. Başlatıcı yerel SOC adresini ve o oturuma özel giriş bilgilerini gösterir. Yakalama için `admin` hesabıyla giriş yapın. Windows adayı yalnız yerel bilgisayardan erişilir. Alttaki adımlarda yakalama için kurulu Npcap ve Wireshark, çevrimdışı tahmin için paketteki LightGBM kullanılır.

## 1. Gerçek Wi-Fi gözlemi

1. **Canlı Ağ İzleme** ekranını açın. Hazır durumdaki Wi-Fi bağdaştırıcısını seçin ve yalnız yetkili ağda yakalama onayını işaretleyin.
2. **Yakalamayı Başlat** düğmesine basın. Gerekirse ağın normal kullanımıyla birkaç paket oluşmasını bekleyin.
3. Paket ve bayt sayısını, TCP/UDP dağılımını ve aktif bağlantıları gösterin. Aktif bağlantının zaman damgasına tıklayıp maskeli uçları, iki yönün paket ve IP bayt sayaçlarını, gözlem süresini ve görülebilen TCP bayraklarını açın. Başlığı eksik akışlarda ilgili alan bilinmiyor olarak kalır.
4. **Yakalamayı Durdur** düğmesine basın. Yakalama kendiliğinden 60 saniyede veya 100.000 pakette sonlanır. Canlı sayfa gözlem gösterir ve canlı model tahmini feature paritesi kapısında bloke kalır.

## 2. Gerçek model tahmini ve kanıt

1. **Model Lab** sayfasında `flow-bro-2026.11.1` ve `flow-csv-2026.11.1` kayıtlarının artefakt hash’lerini açın.
2. Varsayılan `http_exchange` sentetik feature örneğiyle **Tahmin çalıştır** düğmesine basın. İki model de arşivlenmiş ağırlıklarını kullanarak ikili sonuç üretir. Bro modelinde örneğin beklenen skoru yaklaşık 0,998035, sınıfı `attack` olur.
3. CSV modelini ve `unanswered_tcp` örneğini seçin. **Doğrulamayı Çalıştır** düğmesine basın. Bu regresyonda CSV için beklenen skor 0 ve sınıf `benign`. Aynı örneğe Bro farklı bir sonuç verebilir. Sonucun model hash’ini, fixture hash’ini ve yerel tahmin kanıtı kimliğini açın.
4. **Etiketli test koşusunun kanıtları** altında Normal, Negatif kontrol, DoS ve Reconnaissance sonuçlarını açın. Bu sonuçlar sürüm hazırlanırken Ocak test bölümünden seçilen dört kayda model ayrı ayrı çağrılarak üretildi. Açılır satırda beklenen ve gözlenen ikili sınıf, kalibre edilmiş skor, eşik, süre, model/test/fixture hash’leri ve kanıt kimliği bulunur. İki model arasında geçiş yaparak sonuçları karşılaştırın.
5. **Model değerlendirmesi** alanındaki karışıklık matrisi, sınıf başına precision/recall/F1, Macro F1, dengeli doğruluk, ROC-AUC, PR-AUC ve Brier skorunu inceleyin. Tüm Ocak testi ile eğitim, doğrulama ve kalibrasyonda görülmeyen tekil feature vektörleri için verilen alt kümeyi karşılaştırın.

DoS ve Reconnaissance, doğrulama verisinin etiketleridir. Tahmin sınıfları `benign` ve `attack` ile sınırlıdır. DDoS ve çok sınıflı tahmin bloke. Tehdit laboratuvarının kayıtları yerel araştırma kanıtıdır. Canlı yakalama veya çevrimdışı tahmin SOC tespiti ya da vaka kaydı oluşturmaz.

## 3. Arayüz ve kapanış

Orijinal menüden **Tespitler**, **Vakalar**, **Telemetri** ve **Yörünge** sayfalarını açın. Yörünge’nin boş yerel veri durumunu veya **İllüstratif küre** görünümünü gösterin. Başlıktan TR/EN değiştirin. **Canlı Ağ İzleme** sayfasında **Yerel SOC’yi Kapat** düğmesini kullanın veya başlatıcıda Ctrl+C tuşlayın. Yeniden başlattığınızda yeni oturum bilgilerini kullanın. Aynı yerel profil önceki tahmin kanıtlarını saklar.

## Kaynak depoda çevrimdışı tekrar

Var olan yerel akademik test bölümleriyle proje kökünden çalıştırın. Çıktılar için önceden var olmayan dosya yolları kullanın.

```powershell
.venv/Scripts/python.exe -B deploy/professional-live/verify_flow_parity.py .\flow-parity.json
.venv/Scripts/python.exe -B deploy/professional-live/verify_evaluation.py data/ml .\evaluation-local.json
```

Ham veri, feature vektörleri ve PCAP dosyaları Windows paketine dahil edilmedi. UNSW-NB15 akademik kullanım koşulları ve atıf için gerekli beş yayın veri yayımcısının sayfasında listelenir. [UNSW-NB15](https://research.unsw.edu.au/projects/unsw-nb15-dataset)
