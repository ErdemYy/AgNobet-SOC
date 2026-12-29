# MASTER-FINAL · 2.0.0-rc.17

29 Aralık 2026. Son düzeltmeler, belgeler ve yayım hazırlığı. Yeni model eğitilmedi, veri seti indirilmedi, trafik kaydı başlatılmadı.

## Ne değişti?

- Yoğun trafik uyarısının açıklaması. Eski metin büyük indirme, hız testi ve görüntülü görüşmeyi olası neden sayıyordu; bunlar yanıt alan trafiktir ve kural onları zaten ayırır. Metin artık kuralın gerçekten baktığı şeyi yazar.
- Kural listesindeki Zeek sürümü 9.0.2 olarak düzeltildi.
- Biçim ve uzun satır temizliği. Sekiz kuralın hesabı, üç model, eşikler, izin tarihi ve saklama süreleri **değişmedi**.
- README İngilizce, ayrıntısı `README.tr.md`. Yeni kapak ve ekran görüntüleri; hepsi kurgulanmış veriyle.

## Denetimler

| Denetim | Sonuç |
| --- | --- |
| Değişiklikle ilgili sunucu testleri | 154 geçti, 4 atlandı |
| İlgili web testleri, tür denetimi | 45 geçti; hata yok |
| Ruff ve mypy | Geçti |
| Gizli bilgi taraması | Bulgu yok |
| Yönetici olarak 22 sayfa, iki dil | Sayfa hatası ve taşma yok |
| Bitmiş rc.17 paketinde iki kaydın üç modelle analizi | Araştırma koduyla aynı sayılar |
| Bütün testler | rc.16'da koşuldu: 1.607 sunucu, 1.344 web, 63/63 tarayıcı. rc.17'de baştan koşulmadı; GitHub denetimleri ayrıca çalışır |

## Kayıtlı tehdit örneği

`Yapay zekâ → Kayıtlı analiz → Hide and Seek karışımı`. Zararlı kayıt 15:00'ten sonra yapay olarak eklenmiştir. 15:00'ten önce hiçbir model eşiği geçmez; sonra Autoencoder 15:10'da, LightGBM 15:20'de, Isolation Forest 15:30'da geçer. Temiz "Normal ofis trafiği 2" kaydında ise Isolation Forest 10, LightGBM 4 ölçümü yanlışlıkla işaretler. Sayılar: [`replay.json`](../evidence/master-final/replay.json).

## Denenmeyenler ve bilinen sınırlar

- Proje sahibi uygulamayı kendi bilgisayarında ve tabletinde kullandığını ve beğendiğini bildirdi (USER_ACCEPTED). Bu bir ölçüm ya da saldırı doğrulaması değildir.
- Kurallar bağımsız etiketli yalnız bir kayıtta sınandı (22 saldırı döneminin 2'sinde zamanında uyarı); genel oran verilmez. B14 gözlemi (TCP 53'e yoğun trafik) çözülmedi.
- Sessiz ağda kural penceresi bir sonraki paketle kapanır.
- Saatler süren çalışma ölçülmedi. Paket imzalı değildir.
