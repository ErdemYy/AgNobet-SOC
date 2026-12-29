# V1 Tespit Güvenilirliği İncelemesi

22 Aralık 2026. Yalnız inceleme: ürün kodu, eşikler ve alarm politikası değişmedi. Kurallar kayıtlar üzerinde çevrimdışı çalıştırıldı. Kanıt: `docs/evidence/ai-02a/v1-review.json`.

## A. Yatay taramada durum sınırı

**Sınıra ulaşan bileşen:** Periyodik bağlantı kuralının (`Beacon`) 4.096 kayıtlık tablosu. Ortak 120.000 kayıtlık bütçe hiç dolmadı.

**Kaybolan gözlemler:** Her yeni hedef tabloya giriyor ve en eskisini dışarı atıyor.

| | Hide and Seek | Muhstik |
|---|---|---|
| Tablodan atılan kayıt | 193.430 | 60.094 |
| Bunlardan yalnız bir kez görülen | 193.339 | 59.972 |
| Atıldıktan sonra yeniden görülen | 1 | 3 |

Yani periyodiklik bilgisinin kendisi neredeyse hiç kaybolmuyor.

**Asıl sorun yan etkisi.** Atılan her kayıt ortak bir sayacı artırıyor. Kalite denetimi bu sayaca bakıp **bütün dedektörlerin** penceresini "bozuk" sayıyor. Bozuk penceredeki sinyal alarm olmuyor, "çekimser" olarak saklanıyor (`live_alerts.py`).

| Alarma dönüşmeyecek sinyal | Hide and Seek | Muhstik |
|---|---|---|
| Port tarama | sinyal yok | 34'ün 32'si |
| Parola deneme | 75'in 75'i | 326'nın 293'ü |
| Periyodik bağlantı | 211'in 211'i | 1.075'in 516'sı |

Tek neden her seferinde bu kapasite bayrağıydı. **Geniş bir tarama, aynı anda süren başka saldırıların alarmını da susturabilir.** Sayılar kayıt tekrarından geliyor; gerçek canlı yakalamada ölçülmedi.

**Kullanıcı görüyor mu?** Kısmen. Kapasite olayı sayacı ve bozuk sağlık durumu arayüzde var. "Şu kadar sinyal alarma dönüşmedi" bilgisi açık bir uyarı olarak yok.

**Kaçırma gibi görünebilir mi?** Evet. Ölçüm defteri pencereyi eksik gözlem olarak işaretliyor, ama yalnız alarm listesine bakan biri "alarm yok" görür.

**İkinci bulgu:** Tarama kuralının sözlükleri, bütçe dolduktan sonra da büyüyor. Bellekte üretilen 200.000 başlıkla yapılan denemede bütçe 120.000'de kaldı, sözlükler 400.002 kayda ulaştı. Çok yoğun taramada bellek sınırı beklendiği gibi çalışmaz.

**Üçüncü bulgu:** Tarama kuralı, 10 saniyede *tek* bağlantı noktasında 20 hedef arıyor. Hide and Seek hedeflerini birçok noktaya yaydığı için hiç tarama sinyali üretmedi.

### Öneriler (uygulanmadı)

| Öneri | Etki | Bedel |
|---|---|---|
| Kapasite kaybını yalnız ilgili dedektöre yaz | Ölçülen bütün susturmaları kaldırır | Küçük kod değişikliği |
| Bir kez görülen hedefleri ayrı, basit bir tabloda tut | Atma olaylarının %99,9'unu zararsız yapar | Yaklaşık 15 MiB bellek (araştırma kodunda, iki yeni tablo ve dakikalık geçmiş birlikte) |
| Sözlük kaydını bütçe ayrıldıktan sonra oluştur | Bellek sınırı gerçekten çalışır | Küçük kod değişikliği |
| Alarma dönüşmeyen sinyal sayısını göster | Eksik ölçüm görünür olur | Arayüz metni |
| Çok noktalı yavaş yayılım kuralı | Kaçan tarama türünü kapsar | Yeni kural; kabul ölçümü gerekir |

İlk üçü eşik değiştirmez, ama alarm davranışını değiştirir. Bu yüzden kullanıcı onayı, yeni testler ve yeni paket ister. `final-2` ölçümü LATENCY-RC1 paketine bağlıysa sıra önceden kararlaştırılmalı.

## B. Hue üzerinde periyodik sinyaller

| Sinyal | Bağlantı sayısı | Aralık | Değişkenlik |
|---|---|---|---|
| Hedef 1 | 8 | 3.599,99 sn | 0,0 |
| Hedef 2 | 13 | 3.600,00 sn | 0,0 |
| Hedef 1, sonra | 16 | 3.599,99 sn | 0,0 |

- Hedef noktası 80. Cihaz iki sunucuya tam saatte bir bağlanıyor. Saatlik güncelleme veya durum bildirimi gibi **meşru bir davranışla uyumlu**; içeriğe bakılmadı, kesin nedeni bilinmiyor.
- Kural doğru çalıştı: davranış gerçekten periyodik. Kuralın metni de bunun tek başına botnet göstermediğini söylüyor.
- **Yanlış alarm riski yüksek:** Düzenli bağlanan her IoT cihazı bu sinyali üretebilir. Hue'nun 3.777 normal penceresinin 2.586'sı üç uzun sinyalin altında kalıyor.
- Aralığın düzenliliği ayırt etmiyor: Hue'nun ortanca değişkenliği 0,01, Torii'nin 0,06. Normal cihaz zararlıdan daha düzenli.
- Hue kaydının paketleri doğrulandı ([veri raporu](AI_02A_DATA_INTEGRITY_REPORT.md)); bulgu bozuk dosyadan kaynaklanmıyor.

**Öneri:** Ağda bilinen düzenli hedefler için kullanıcı onaylı bir liste ve hedefin yeniliği gibi ek bir koşul araştırılabilir. Eşik değişikliği önerilmiyor.
