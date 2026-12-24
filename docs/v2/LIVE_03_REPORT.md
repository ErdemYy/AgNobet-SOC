# LIVE-03 · Gerçek ağda pasif gözlem

23 Aralık 2026 · rc.2, kod `447666f` · **Tek oturum tamamlandı: 295,4 saniye, 207.898 paket, 1 orta önemde alarm.** Bu sonuç saldırı tespit başarısı veya üretim onayı değildir.

Kapsam: kullanıcının bilgisayarı, kendi telefonunun erişim noktası, yalnız bu bilgisayarın trafiği. Fiziksel izlemeyi kullanıcı başlattı.

## Durumlar

| Durum | Sonuç |
|---|---|
| PHYSICAL_CAPTURE_STATUS | **PASS**: başladı, arayüzden durduruldu, süreç kalmadı |
| REAL_NETWORK_STATUS | **PASS**: tek ağ, tek oturum |
| TELEMETRY_STATUS | **PASS_WITH_LIMITS**: 296 saniyenin hepsinde veri var; yön ve benzersiz uç toplamı ölçülemedi |
| SENSOR_STATUS | **PARTIAL**: dört okuma hatası; çekirdek ve arayüz paket kaybı ölçülmüyor |
| DETECTOR_RUNTIME_STATUS | **PASS_WITH_LIMITS**: yedi dedektör çalıştı, biri ilgili trafik görmedi |
| FRONTEND_LIVE_STATUS | **PASS_WITH_FINDINGS**: B11 ve B12 |
| PERFORMANCE_STATUS | **PASS** |
| PRIVACY_STATUS | **PASS** |
| ATTACK_VALIDATION_STATUS | **NOT_TESTED** |
| ML_ACTIVATION_STATUS | **BLOCKED** |
| PRODUCTION_STATUS | **NOT_APPROVED** |

## Trafik

| Ölçüm | Değer |
|---|---|
| Süre | 295,4 sn (sınır 299 sn) |
| Paket / hacim | 207.898 / 161,7 MB |
| Paket/sn, ortalama / tepe saniye | 704 / 5.458 |
| Mb/sn, ortalama / tepe saniye | 4,38 / 49,39 |
| TCP / UDP (293,7. saniyedeki son okuma) | 136.934 / 70.585 |
| ICMP + ICMPv6 (aynı okuma) | 130 |
| Gelen / giden | **Ölçülemedi (null)** |
| Maskeli uç nokta | Tabloda en çok 256; tablo sınırı da 256. Benzersiz toplam ölçülemedi |
| Etkin bağlantı | En çok 256 (sınır), son okumada 140 |
| Eksik saniye | 0 |
| Ayrıştırma hatası / dedektör kapasite kaybı | 0 / 0 |
| Çekirdek ve arayüz paket kaybı | **Ölçülemedi (null)** |

- Uç noktalar internet adresleridir, **fiziksel cihaz sayısı değildir**.
- Yön toplamı yayımlanmadı: akış örneklerinin toplamı oturum toplamını aştı, yani güvenilir değil.

## Alarm

**Tek kaynaklı DoS adayı**, orta önem, güven 0,4. Dört sinyal tek alarmda birleşti (11:20:50–11:21:40).

- **Gerekçe:** Son pencerede bu bilgisayardan tek bir uca 10 saniyede 3.940 paket ve ACK'siz 657 SYN. Eşikler 2.000 ve 100.
- **Trafik:** Örnek paketlerin hepsi TCP 53 (DNS) ve hedef bağlantı-yerel bir uç. Bilgisayarda bağlantı-yerel DNS sunucusu tanımlı; bu yüzden yoğun DNS sorgusu olası bir açıklama.
- **Doğrulanmayan:** Hedefin o DNS sunucusu olduğu ve sorguları hangi programın yaptığı. Ürün program adı veya sorgu içeriği toplamaz.

Alarm saldırı veya yanlış alarm olarak **sınıflandırılmadı**. Eşikler değiştirilmedi.

## Sensör okuma hataları

30,8, 101, 103 ve 169. saniyelerde kalite okuması başarısız oldu; durum 2–4 saniyede "Kısmi"ye döndü. Ürün kapsama kesinliğini oturum sonuna kadar "belirsiz" bıraktı. Paket serisinde boşluk yok.

Olası neden: Son paketin zaman damgası ölçüm anından milisaniyeler ileride kalınca okuma reddediliyor (`capture_quality.py`). Okumaların bir kısmında fark 15 ms'nin altındaydı. Hata metni saklanmadığı için **doğrulanmadı** (B13).

## Kapanış

- Durdur'dan en geç 152 ms sonra sunucu durmuştu; sonraki okumalarda paket sayısı değişmedi.
- Yakalama süreci ve ham paket dosyası yok. Tek kullanımlık izin tükendi, etkin yetki 0, fiziksel izleme ayarı kapalı.
- Uygulama düzgün kapandı. `live03-profile` silindi; diğer profil ve paketlerin özetleri aynı.

## Sınırlar

- Tek ağ, tek oturum, normal kullanım. Diğer ağlar ve uzun süre denenmedi.
- Gözlemi 295. saniyede ölçüm aracı Durdur düğmesiyle bitirdi; ürünün kendi 5 dakika sınırı sınanmadı.
- İlk açılışta ölçüm aracı bağdaştırıcı listesini yenilemediği için başlamadan kapandı. O deneme hiç paket yakalamadı; oluşturduğu boş profil silindi.

## Belgeler

[Dedektörler](LIVE_03_DETECTOR_HEALTH.md) · [Performans](LIVE_03_PERFORMANCE.md) · [Gizlilik](LIVE_03_PRIVACY_REPORT.md) · [Arayüz](LIVE_03_UI_VALIDATION.md) · [Ölçümler](LIVE_03_METRICS.json) · Toplu görsel *(görsel yerel arşivde)*
