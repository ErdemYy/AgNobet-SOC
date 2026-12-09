# AğNöbet · Etiketli PCAP hazırlığı ve hoca gösterimi

Eğitimli yeni Windows adayı henüz hazır değil. Yerel ortak çıkarıcıyı kaynak depoda gösterebilir, gerçek Wi-Fi gözlemi ve önceki çevrimdışı ikili modeller için doğrulanmış Windows adayını açabilirsiniz. [Kabul raporu](reports/V1_VERIFIED_DATASET_TRAINING_AND_LIVE_AI.md) · [Doğrulanmış Windows ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/live-ai-final-20261205/Agnobet-Professional-SOC-Live-AI-Final-Windows.zip)

## Ortak çıkarıcının gösterimi

Proje kökünde çalıştırın. İlk komutta çıktı yolu önceden var olmamalı. Wireshark kurulumundaki Editcap yalnız yerel fixture’ı 128 bayta keser. Testler ağ trafiği üretmez.

```powershell
.venv/Scripts/python.exe -B deploy/professional-live/verify_pcap_features.py .\pcap-parity-demo.json
.venv/Scripts/python.exe -B deploy/professional-live/test_pcap_features.py -v
```

Parite çıktısında özgün PCAP ve akış kopyasının hash’lerini gösterin. Beklenen ölçüm 36 paket, 5 eşleşen akış kaydı ve 16 alanı eşit olan 3 model vektörüdür. Kayıt biterken açık iki UDP akışı abstention olarak görünür. Birim testlerinde eksik başlık, IPv4/IPv6 fragmentation ve UDP timeout sonuçlarını açın. Eşleştiricinin ters yönü, çakışan etiketleri ve tekrar eden float32 model girdilerini reddettiğini gösterin.

## Mevcut SOC’de gerçek gözlem ve model kanıtı

1. Yukarıdaki Windows ZIP’i boş dizine çıkarın ve `Agnobet-Professional-SOC.cmd` dosyasını çalıştırın. Oturuma özel yönetici bilgisi launcher’da görünür.
2. **Canlı Ağ İzleme** ekranında Wi-Fi bağdaştırıcısını seçin. Yetkili ağda yakalama onayını işaretleyip başlatın. Paket sayaçlarını ve bir çift yönlü akışın ayrıntısını açın. Ardından yakalamayı durdurun.
3. **Yapay Zekâ Laboratuvarı** ekranında iki eski LightGBM modelinden birini ve bir çevrimdışı örneği seçin. Tahminin model hash’ini, skorunu, eşiğini ve yerel kanıt kimliğini açın. Ocak testinden gelen **Etiketli test koşusunun kanıtları** ve karışıklık matrisi aynı sayfada görülebilir.
4. **Canlı Ağ İzleme → Windows adayını kapat** düğmesini kullanın. Yeniden başlatırsanız yeni oturum bilgileriyle giriş yapın.

Mevcut model sonuçları ikilidir. Canlı Wi-Fi gözlemleri analiz edilmemiş üstveri olarak görünür. Etiketli DoS satırları ayrı DDoS kabulü sağlamaz. [Ayrıntılı Windows gösterimi](PROFESSOR_LIVE_AI_DEMO_TR.md)

## Akademik verinin erişim adımı

Onaylanan CICIDS2017 pilot girdisi Çarşamba ve Cuma özgün PCAP dosyaları ile GeneratedLabelledFlows arşividir. Yayıncının formu dosya erişiminden önce kişisel kayıt bilgileri ister. Formu tarayıcıda doldurduktan sonra açılan resmî dosya bağlantılarını veya resmî kopyaların yerel yollarını paylaşın. Dosya sınırları ve eşleştirme kabul koşulları raporda yer alır. [CICIDS2017 kayıt formu](https://cicresearch.ca/CICDataset/CIC-IDS-2017/)
