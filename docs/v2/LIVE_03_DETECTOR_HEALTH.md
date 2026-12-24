# LIVE-03 · Dedektör sağlığı

293,7. saniyedeki son çalışan okuma. Sayaçlar ne kadar veri işlendiğini gösterir, **tespit doğruluğunu ölçmez**.

| Dedektör | Durum | Pencere | Güvenilir | Tutulan kayıt | Kapasite kaybı | Çekimser | Sinyal | Alarm | Son geçerli ölçüm |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Port tarama | Çalışıyor | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 11:24:40 |
| Kimlik doğrulama kötüye kullanımı | İlgili trafik bekleniyor | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| Beacon / C2 | Çalışıyor | 4 | 4 | 450 / 4.096 (%11) | 0 | 0 | 0 | 0 | 11:24:00 |
| DNS anomalisi | Çalışıyor | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 11:24:00 |
| Dışa veri yükleme | Çalışıyor | 4 | 4 | 130 | 0 | 0 | 0 | 0 | 11:24:00 |
| Tek kaynak flood (DoS) | Çalışıyor | 29 | 29 | 53 | 0 | 0 | 4 | 1 | 11:24:50 |
| UDP/ICMP flood | Çalışıyor | 29 | 25 | 28 | 0 | 0 | 0 | 0 | 11:24:50 |
| Dağıtık flood (DDoS) | Çalışıyor | 29 | 29 | 28 | 0 | 0 | 0 | 0 | 11:24:50 |

Ortak havuz en çok 1.807 / 120.000 kayıt tuttu (%1,5).

## UDP/ICMP ısınması

30 saniyelik ısınma **gerçek ağda ilk kez uçtan uca görüldü**.

| An | Durum |
|---|---|
| 0–30 sn | Isınıyor; geçmiş toplanıyor |
| 30–40 sn | Geçmiş tamam, ilk tam pencere bekleniyor |
| 11:20:50 | İlk güvenilir pencere |
| Oturum sonu | 29 pencerenin 25'i güvenilir; düşük kaliteli 4 pencerenin tek nedeni ısınma |

Görüntü *(görsel yerel arşivde)* ısınmanın bitip ilk tam pencerenin beklendiği andır. Çalışır durum dedektör tablosunda *(görsel yerel arşivde)*.

## Beacon tablosu

Doluluk 0'dan 450'ye çıktı; sınır 4.096. Yeni site açıldıkça büyüdü, kayıp olmadı. Sinyal üretmedi.

## Çalışmayan

Kimlik doğrulama dedektörü ilgili trafik görmedi. Çalıştığı **doğrulanmadı**.

Alarmın gerekçesi [ana raporda](LIVE_03_REPORT.md).
