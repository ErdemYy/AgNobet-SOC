# Bağımsız Veri Seti Araştırması

22 Aralık 2026. **Hiçbir veri indirilmedi.** Yalnız resmi sayfalar ve arama sonuçları okundu.

**Sonuç:** Tek bir set bütün ihtiyacı karşılamıyor. Önerilen sıra: DDoS için **CICDDoS2019**, zararlı yazılım ve komuta trafiği için **IoT-23**, kurumsal ağda normal trafik için **AIT-LDS v2**. Üçü de geliştirmede hiç kullanılmadı. Her birinin indirilmesi ayrı onay ister.

> **AI-01B:** Bu araştırmadan sonra IoT-23'ten 7 senaryo indirildi ve denendi. [AI_01B_DATASET_AUDIT.md](AI_01B_DATASET_AUDIT.md)

## Karşılaştırma

"37 özellik" sütunu, sette iki yönlü paket kaydı (pcap) bulunup bulunmadığına bakar. **Gerçek uyum ancak dosya okununca kanıtlanır.**

| Veri | Resmi adres | Lisans | Boyut | Paket kaydı | Etiket | 37 özellik | Bağımsızlık |
|---|---|---|---|---|---|---|---|
| CICDDoS2019 | [UNB](https://www.unb.ca/cic/datasets/ddos-2019.html) | Atıfla kullanım ve yeniden dağıtım serbest | 24,4 GB, sıkıştırılmış ([COMIDDS](https://fkie-cad.github.io/COMIDDS/content/datasets/cic_ddos/)) | Var, güne göre | Dakika takvimi, iki gün | Beklenen | Farklı ağ, aynı yayıncı |
| IoT-23 | [Stratosphere](https://www.stratosphereips.org/datasets-iot23) | CC BY 2.0 (sayfa üst verisi) | 21 GB; pcap'siz 8,8 GB | Var, 23 senaryo | Akış düzeyinde; atama tablosu yayımlı | Beklenen | Farklı ağ ve yayıncı; IoT cihazları |
| AIT-LDS v2 | [Zenodo](https://zenodo.org/records/5789064) | CC BY-NC-SA 4.0 (**ticari kullanım yok**) | v2.1 kaydı 137,1 GB; v2.0 doğrulanmadı | Var, 8 ayrı test ortamı | Günlük satırı düzeyinde saldırı adımları | Beklenen; ağ etiketi eşlemesi gerekir | Farklı ağ ve yayıncı |
| TII-SSRC-23 | [Kaggle](https://www.kaggle.com/datasets/daniaherzalla/tii-ssrc-23) | CC BY-SA 4.0 (Kaggle) | 27,5 GB | Var | Trafik türüne göre dosya | Beklenen | Farklı; kontrollü üretim |
| CICIDS2017 | [UNB](https://www.unb.ca/cic/datasets/ids-2017.html) | Araştırmacılara açık, atıf istenir | Gün başına 7,8–13 GB | Var | Dakika takvimi ve saldırgan adresi | Beklenen | **Zayıf:** kesitleri bu projede kullanıldı |
| CTU-13 | [Stratosphere](https://www.stratosphereips.org/datasets-ctu13) | CC BY 2.0 | 1,9 GB | Tam kayıt yalnız botnet trafiği; diğerleri kesik | Akış düzeyinde, elle | Kısmi (66 bayt ölçüldü) | **Zayıf:** bu projede kullanıldı |
| Gotham 2025 | [Makale](https://arxiv.org/pdf/2502.03134) | Doğrulanmadı | Kaynaklar çelişiyor (23,8 GB / 3,4 TB) | Var | Yürütme günlüğünden | Beklenen | Farklı; IoT benzetimi |
| MAWILab | [Fukuda Lab](http://www.fukuda-lab.org/mawilab/) | Doğrulanmadı | Doğrulanmadı | Omurga trafiği | Dedektörlerin birleşiminden | Zayıf: cihaz görünümü yok | Etiket bağımsız değil; Aralık 2024'ten beri güncellenmiyor |
| UGR'16 | [Makale](https://www.researchgate.net/publication/320917770_UGR'16_Un_nuevo_conjunto_de_datos_para_la_evaluacion_de_IDS_de_red) | Kaynaklar çelişiyor (NC) | – | **Yok**, yalnız NetFlow | Akış | **Uyumsuz** | – |
| UNSW-NB15 | [UNSW](https://research.unsw.edu.au/projects/unsw-nb15-dataset) | Doğrulanamadı: UNSW hizmeti 4 Ocak 2027'ye dek kapalı | – | Yerelde yalnız CSV | Akış | Yerel kopya uyumsuz | Kullanıldı |

## Etiket güvenilirliği

Metrik kapısı **bağımsız etiket** ister. Takvim yetmez.

- **CICDDoS2019:** Yayımlanan bilgi dakika takvimidir. Yansıtmalı saldırılarda kaynak adres saldırganı göstermez. Kapıyı kendiliğinden geçmez; saldırgan tarafı kaydı aranmalıdır.
- **IoT-23:** Etiketler Zeek akışlarına bağlıdır. Zeek akışları pencere birimine çevrilmelidir. Komuta trafiği ayrıca işaretlidir.
- **AIT-LDS v2:** Saldırı adımları kayıtlıdır. Bağımsız etikete en yakın aday budur, ama disk ihtiyacı en büyüktür.
- CSE-CIC-IDS2018 için etiketleme ve saldırı yürütme hataları bildirilmiştir ([derleme](https://arxiv.org/pdf/2502.06688)). Kendi ölçümümüz de takvim ile saldırgan trafiğinin ayrıştığını gösteriyor ([sızıntı raporu](AI_01A_DATA_LEAKAGE_REPORT.md)).

## Disk planı

Boş alan yaklaşık 25 GiB. Eğitim araçları 20 GiB altında çalışmayı reddeder.

- Hiçbir aday bütün olarak bu makineye **sığmaz**.
- CICDDoS2019 ve IoT-23 için yalnız seçilmiş dosyalar indirilmelidir. IoT-23 senaryoları tek tek sunuluyor.
- AIT-LDS v2 için harici disk gerekir.
- Okuma akış hâlinde yapılır, arşiv açılmaz.

## Önerilen adımlar (hepsi onay ister)

1. IoT-23'ten 2–3 zararlı ve üç normal senaryonun dosya boyutlarını listelemek, sonra seçilenleri indirmek.
2. CICDDoS2019'un tek gününden sınırlı bir bölüm.
3. Seçilen dosyaları **açmadan önce** ölçütleri ve dosya özetlerini kayda geçirmek; bu veri bir kez, sonda kullanılır.

## Doğrulanamayanlar

- Zenodo programlı erişimi reddetti; AIT ve Gotham için boyut ve lisans arama sonucundan alındı.
- HIKARI-2021 sayfasına ulaşılamadı; değerlendirilmedi.
- Lisans notları hukuki görüş değildir.
