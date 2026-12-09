# AğNöbet profesyonel SOC gösterimi

ZIP’i boş bir klasöre çıkarın ve **Agnobet-Professional-SOC.cmd** dosyasını çalıştırın. Başlatıcı konsolunda bu oturumun yerel yönetici ve analist giriş bilgileri görünür. Konsolu açık bırakın. SOC yalnızca bu bilgisayardaki loopback adresini dinler.

1. **Genel Bakış** ekranında SOC panosunu açın. Tespit ve vaka sayaçları yerel profilin kayıtlarını gösterir.
2. **Canlı Ağ İzleme** ekranında yetkili olduğunuz Wi-Fi adaptörünü seçin ve yakalama onayını verin. Wireshark ve çalışan Npcap gerekir. Yakalama pasiftir ve en fazla 60 saniye veya 100.000 paket sürer. Paket ve akış sayaçları **LIVE** kaynaklıdır. Canlı saldırı sınıflandırması kapalıdır.
3. **Model Laboratuvarı → OFFLINE REPLAY → PortScan** ile paket içindeki CICIDS2017 başlık kesitini çalıştırın. Son kanıtı açıp giriş ve model özetlerini, vektör sayısını ve kalibre tahmin örneklerini gösterin. Bu tahminler **RESEARCH** modeline aittir.
4. **RESEARCH · Önceki PortScan kampanya testi** başlığını açın. Aynı laboratuvardaki ayrı kampanya testinde 71 PortScan akışının 55’i yakalandı ve F1 0,8730 oldu. Matris satırları gerçek sınıfı, sütunları tahmini gösterir.
5. **DoS kayıt bağlamı** ve **DDoS kayıt bağlamı** düğmeleri kayıt üzerinden beş saniyelik hedef trafik ölçümlerini hesaplar. Bu bölümün sonuçları paket/s, görünen kaynak ve akış sayısı gözlemleridir.
6. **Yörünge** ekranında illüstratif küreyi açın. Örnek küre ve Model Laboratuvarı’nın sentetik girdileri **DEMO** kaynağıdır.
7. **Canlı Ağ İzleme → Windows adayını kapat** ile yerel uygulamayı ve varsa yakalamayı durdurun.

PCAP kesitleri CICIDS2017, Canadian Institute for Cybersecurity, University of New Brunswick kaydından hazırlanmıştır. Pakette yalnız seçili IPv4 TCP/UDP başlıkları bulunur. Özgün veri seti için Sharafaldin, Lashkari ve Ghorbani’nin 2018 tarihli *Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization* çalışmasına atıf yapılmalıdır. [CICIDS2017 veri yayını](https://www.unb.ca/cic/datasets/ids-2017.html)
