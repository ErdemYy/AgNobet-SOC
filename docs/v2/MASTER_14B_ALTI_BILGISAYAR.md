# MASTER-14B · Altı bilgisayar koşulu ve işletim sistemi etkisi

> **27 Aralık akşamı:** Altı bilgisayardan ikisi ölçüldü; kalan dördü (47,6 GB) indirilmedi, ortak karar verilmedi. Sonuç: [nihai rapor](MASTER-14_FINAL_REPORT.md).

27 Aralık 2026. Üçüncü gün kaydı sürerken yazıldı. **Hiçbir dosya indirilmedi, hiçbir model ölçülmedi.** Sayılar yayıncının sayfasından veya MASTER-13'ün kayıtlı sonuçlarından gelir.

[Y] kaynakta yazıyor · [H] bizim hesabımız · [D] bizim değerlendirmemiz, doğrulanmadı

## Sonuç

- CTU-SME-11'den altı bilgisayar K1 koşulunun **yazılı halini** karşılayabilir: dört Windows 7, bir Ubuntu, bir Mac. K1 işletim sistemi şartı koymaz; MASTER-13'teki on bir bilgisayar da karışıktı.
- **Karşılaması kesin değil.** Altısının da yeterli etiketli süresi olmalı ve yedek yok. Dördünde bu riskli (aşağıda).
- Altısı da tutsa bu, **tek ağda, tek haftada, tek yayıncıda** alınmış bir sonuçtur. Kod en iyi durumda `PASSED_ON_ONE_NETWORK` der, "kabul edildi" demez.
- **Ek dosyaları şimdi indirmeyi önermiyorum.** Onaylı iki dosya altılı kararı tek başına olumsuza çevirebilir; o durumda 47,6 GB'a gerek kalmaz.

## 1. Bilgisayarlar uygun mu?

Hepsi aynı laboratuvar ağında, 20–26 Şubat 2023'te kaydedildi [Y].

| Bilgisayar | Arşiv (GB) | Yer, açılmış hâliyle [H] | Normal / zararlı / bilinmeyen akış [Y] | Asıl risk [D] |
|---|---|---|---|---|
| Windows7AD-1 **(onaylı)** | 1,58 | 4,9 GB | 173.108 / 2.038 / 9.394 | Zararlı akış az; 5 saldırı dönemi çıkmayabilir |
| Windows7full-1 **(onaylı)** | 5,33 | 16,7 GB | 67.950 / 180.545 / 3.813 | Belirgin risk görünmüyor |
| Windows7full-2 | 7,82 | 24,4 GB | 70.750 / 9.704 / 1.224 | Belirgin risk görünmüyor; ekler içinde en uygunu |
| Windows7full-3 | 5,91 | 18,5 GB | 60.794 / 34.236 / 46.042 | Akışların üçte biri bilinmeyen; temiz süre azalır |
| Ubuntu2204-1 | 10,21 | 31,9 GB | 37.104 / 97.791.657 / 1.331 | Neredeyse tamamı zararlı; 10 temiz yarım saat ve 1.000 temiz dilim çıkmayabilir |
| MacBook Air | 23,66 | 73,9 GB | 835.046 / 1.408 / 328 | Zararlı akış çok az; 5 saldırı dönemi çıkmayabilir |

- Bir bilgisayarın K1'e sayılması için en az 30 zararlı ve 30 temiz dilim, 5 saldırı dönemi ve 10 temiz yarım saat gerekir (N1). Akış sayısı süreyi göstermez; kesin cevap ancak veri açılınca çıkar.
- **Disk:** Altısı birlikte yaklaşık 170 GB ister, C: üzerinde 122 GB boş [H]. Hepsi aynı anda sığmaz; başka disk veya işlenen dosyaların silinmesi gerekir. Silme sizin izninize bağlıdır.
- Hangi bilgisayarda hangi saldırının olduğu, kayıt noktası ve paket kesme sınırı okunabilen sayfalarda yazmıyor.

## 2. İşletim sistemi sonucu etkiler mi?

### Elimizdeki sayılar

MASTER-13'ün on bir bilgisayarı, Isolation Forest, ilk tohum. Yeni ölçüm yapılmadı, kayıtlı sonuç gruplandı [H]. Sistem adları [veri kümesinin sayfasındandır](https://www.unb.ca/cic/datasets/ids-2017.html).

| Grup | Bilgisayar | Temiz sürede işaretli pay (medyan / en kötü) | Kendi modeli başka bilgisayarı ayırt ediyor mu? (AUC) |
|---|---|---|---|
| Windows | 5 | %0,3 / %3,3 | 0,48–0,54: **ayırt etmiyor** |
| Linux | 4 | %1,5 / %2,1 | 0,61–0,70 |
| Mac | 1 | %0,3 | 0,80 |
| Sunucu | 1 | %0 | 0,97 |

- Yanlış işaret payında açık bir işletim sistemi örüntüsü yok. Örnek küçük ve sistem ile kullanım amacı iç içe; neden-sonuç çıkarılamaz.
- Farklı sistemler birbirinden kolay ayrılıyor, Windows bilgisayarları birbirine benziyor. Mac ve Linux eklemek K4'teki "başka bilgisayarı tanıma" ölçüsünü yükseltebilir. Yöntemin aynı ölçüdeki basit karşılaştırmayı geçmesi şartı bu yüzden önemlidir ve değişmedi.

### 22 girdi

Hepsi IP ve TCP/UDP başlıklarından hesaplanır; **her sistemde hesaplanabilir, ama düzeyleri kayabilir.**

| Girdi | Neden kayabilir? |
|---|---|
| Yinelenen SYN payı, cevapsız deneme payı | Cevapsız bağlantı farklı sayıda yinelenir: Linux'ta varsayılan [6](https://www.kernel.org/doc/html/latest/networking/ip-sysctl.html), Windows 2000 belgesinde [2](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-2000-server/cc938209(v=technet.10)). Windows 7 için resmî sayfa bulamadım |
| Reddedilen deneme payı, RST payı | Bir kullanıcı gözlemi, Windows'un ret aldıktan sonra da yeniden denediğini, Linux'un denemediğini [yazıyor](https://seclists.org/fulldisclosure/2005/Mar/928) (2005, resmî değil) |
| Uzak adres sayısı, tek yönlü eş payı, UDP payı | Ağ içi ad arama ve duyuru yöntemleri sistemden sisteme değişir [D] |
| Paket boyu, akış sayısı | Güncelleme, eşitleme ve tarayıcı davranışı [D] |

Sistem tanıma çalışmalarının kullandığı TTL, TCP pencere boyu ve MSS bizim girdilerimizde **yok**. Bu iyi: model sistemi doğrudan bu alanlardan öğrenemez.

### Modellere etkisi

- **Isolation Forest ve autoencoder** her bilgisayarda o bilgisayarın kendi temiz süresiyle eğitilir. Sabit bir sistem farkı "olağan"ın içinde kalır.
- **LightGBM** dondurulmuştur ve yeni sisteme uyum sağlamaz. Zararlı örnekleri IoT-23'ün Linux tabanlı cihaz yazılımlarından, normal örnekleri iki Windows sürümü, Ubuntu ve sunucudan geldi. Eğitiminde Mac yoktu. En büyük kayma riski bu modeldedir [D].
- Ağ değişince başarının düştüğü yakın bir alanda ölçülmüş: aynı araştırma grubunun sistem tanıma modelleri başka veri kümesinde F1 %64–88'den %34–74'e inmiş, daha büyük ve düzgün etiketli veriyle %82–91'de kalmış ([IFIP Networking 2025](https://networking.ifip.org/2025/images/Net25_papers/1571127729.pdf)) [Y]. İşletim sisteminin anormallik yanlış alarmına etkisini doğrudan ölçen bir çalışma bulamadım.

## 3. Bağımsız mı?

| Soru | Cevap |
|---|---|
| Eğitimde veya eşikte kullanıldı mı? | Hayır |
| Yayıncı bizim için yeni mi? | Hayır. CTU-13 ve IoT-23 de Stratosphere'in |
| Altı bilgisayar birbirinden bağımsız mı? | **Kısmen.** Aynı ağ, aynı hafta; ağ içi bir saldırı iki bilgisayarın kaydında birden görünebilir |
| Dört Windows makinesi farklı mı? | Sanal makineler ve hepsi Windows 7; aynı kalıptan kurulup kurulmadıkları yazmıyor |
| Sizin Windows 11 bilgisayarınızı temsil eder mi? | Hayır |

## 4. Veri gelmeden sabitlenen karar

`research/ai/independent_set.py` ve `docs/evidence/master-14/independent-set-template.json`. K1–K7, A1 ve A2 sınırları aynen MASTER-13'ten gelir. Ekler kararı yalnız zorlaştırır:

- **W1 (yeni):** K2 ve K5 yalnız Windows bilgisayarlarında da tutmalı. Sessiz bir Mac, gürültülü bir Windows'u gizleyemez.
- Altı bilgisayarın adı şimdiden yazıldı. Uygun çıkmayan sayılmaz ve **yerine başkası konmaz**.
- K1'e sayılmayan bilgisayar da temiz süresi varsa yük ölçümüne girer.
- Geçse bile eksik yazılanlar: başka bir yayıncı, Windows 10/11, altı Windows bilgisayarı ve sizin kararınız.

## 5. Önerilen sıra

1. Onaylı iki dosya: her birine bir kez bakılır.
2. İkisinden birinde işaretli pay **%5'i aşarsa** altılı karar o model için zaten olumsuzdur (K2, en kötü bilgisayar). Ek indirme o modele yaramaz.
3. En az bir model ayakta kalırsa ek dosyalar için ayrı onayınızı isterim: toplam 47,6 GB indirme.
4. Windows için asıl eksik olan, başka bir yayıncının Windows 10 kayıtlarıdır. En yakın aday Unraveled'dır; lisansı önce yazarlara sorulmalı ([inceleme](MASTER_14B_DATASET_REVIEW.md)).
