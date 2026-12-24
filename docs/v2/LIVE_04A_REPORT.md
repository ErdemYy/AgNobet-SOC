# LIVE-04A · Gerçek Ağ Güvenilirliği ve Tespit İncelemesi

23 Aralık 2026 · Başlangıç `278d497`

Görüntüler: kurgulanmış veriyle dört ekran *(görsel yerel arşivde)*, TEST / OFFLINE etiketli.

Beş bulgu kaynak kodda düzeltildi. B14 **UNRESOLVED**. Yeni yakalama, paket veya etiket yok.

## Çözülenler

| # | Sorun | Çözüm |
|---|---|---|
| B9 | Telefonda test sırasında çok uzun sayfa | Test başlayınca Senaryolar kapanır, yeniden açılabilir. 390 piksel genişlikte 6.002 → 4.261 piksel |
| B10 | Durdurma sonrası yanlış "İzleme sürüyor" | Yakalama durumu tazelenene kadar "Durduruluyor" |
| B11 | Uç noktalar cihaz sayılıyor | [Ayrı kavramlar](ENDPOINT_VISIBILITY_REPORT.md), dolu tabloda "256+", toplam "Bilinmiyor" |
| B12 | Kayıp yokken "Boşluk" | Sunucu tamamlanan son saniyeyi bildiriyor (aşağıda) |
| B13 | Sensör okuma hataları | [Yeniden üretildi ve düzeltildi](SENSOR_RELIABILITY_REPORT.md); LIVE-03'teki kaynak kanıtlanmadı |

Ayrıca:

- "Gerçek bir saldırı yoksa alarm üretilmez" kaldırıldı. Yerine: "Alarmlar şüpheli davranışları bildirir. Yanlış pozitifler olabilir ve analist incelemesi gerekebilir." TR ve EN.
- Canlı izleme ekranlarında ham hata kodu görünmez; destek için sayfa özniteliğinde durur.
- Telefonda durdurma notu yalnız alt çubukta, dedektör hatası bir kez yazılır.
- Bölüm sekmeleri okunan bölümü işaretler (ekran okuyucuya da) ve görünür tutar.

## Grafikteki durumlar (B12)

| Durum | Gösterim |
|---|---|
| Oturumdan önce | Taralı alan ve "Oturum başı" |
| Sıfır trafik | 0'a inen çizgi |
| Eksik telemetri | Kopuk çizgi ve kaç saniye olduğu |
| Tamamlanmamış saniye | Çizilmez, eksik sayılmaz |
| Bayat ölçüm | "Veri bayat" |
| Bağlantı kesintisi | Değerler "Bilinmiyor" |

120 saniyelik eksen aynı. Eski sunucuyla açıklanmayan ara saniyeler boşluk kalır.

## Ölçüm incelemesi

**Gelen ve giden trafik: artık hesaplanabilir.** Yakalama süzgeci yalnız bu bilgisayarın adreslerini geçirdiği için her paketin yönü bellidir. Giden, gelen ve iç trafik toplamı oturum toplamına eşittir (testle sabit). Yalnız sayaçtır. LIVE-03 için geriye dönük hesaplanamaz, `null` kalır.

**Çekirdek ve arayüz kaybı: hâlâ `null`.** Kullanılan pcap akışı kayıp sayacı taşımaz. Yakalama aracının kapanışta verebileceği özet de okunmuyor; ürün süreci doğrudan sonlandırıyor. Çözüm yakalama ve kapanış yolunu değiştirir, ayrı karar ister.

## API eklemeleri

Yalnız `runtime-v2` görünümü ve cihaz özeti; eski alanlar aynı, eski sunucu ve arayüzle uyumlu:

`traffic.seriesThrough` · `traffic.direction` · `devices.peerByClass`, `devices.unique`, `devices.capacity` · `qualityDiagnostics`

## Kalan araştırma konuları

1. **B14:** [UNRESOLVED](DNS_ALARM_INVESTIGATION.md). Kural, yanıtlanan kısa bağlantıları yanıtsız SYN'den ayıramıyor. [DETECT-03B önerisi](DETECT_03B_POLICY_PROPOSAL.md) karar bekliyor.
2. **B13:** Gerçek ağda doğrulama, teşhis sayaçlarıyla.
3. Çekirdek ve arayüz paket kaybı.
4. [13 sınıfın](DETECTION_COVERAGE_MATRIX_LIVE_04A.md) hiçbirinde bağımsız doğrulama yok.

## Sonraki tek aşama: paketleme ve yeniden kabul

1. Docker ile E2E ve Python hizmet testleri.
2. Yeni Windows adayı ve bütünlük denetimi. rc.2 paketi olduğu gibi durur.
3. Kısa normal loopback kabulü: B9, B10, B12 ve teşhis sayaçları.
4. İstenirse ayrı onayla ikinci pasif gözlem: B11 ve B13.

## Durumlar

| Durum | Değer |
|---|---|
| Kaynak düzeltmeleri | **Tamam**, çevrimdışı doğrulandı |
| Gerçek ağda doğrulama | **NOT_TESTED** |
| rc.2 görsel kabulü | **Verildi** (kullanıcı) |
| ATTACK_VALIDATION_STATUS | **NOT_TESTED** |
| ML_ACTIVATION_STATUS | **BLOCKED** |
| DETECT-02B | **NOT_READY** |
| PRODUCTION_STATUS | **NOT_APPROVED** |

Testler: [regresyon raporu](LIVE_04A_REGRESSION_REPORT.md).
