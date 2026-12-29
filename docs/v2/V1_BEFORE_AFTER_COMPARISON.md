# V1 Motoru: Önce ve Sonra

Eski motor `ab8a4ce` Git'ten okundu. İki motora aynı kayıtlar verildi, sinyaller aynı alarm motorundan paket zamanıyla geçirildi. [Kanıt](../evidence/detect-03a/comparison.json)

Bağımsız etiket yok: sayılar motorun davranışını gösterir, doğruluğunu değil.

## Yerel kayıtlar

| Kayıt | Paket | Sinyal | Alarm | Birleşen | Çekimser | Kapasite olayı |
|---|---:|---:|---:|---:|---:|---:|
| Hide and Seek | 1.686.291 | 286 → 286 | 0 → 44 | 0 → 242 | 286 → 0 | 193.430 → 294 |
| Muhstik | 496.959 | 1.435 → 1.435 | 32 → 93 | 562 → 1.342 | 841 → 0 | 60.094 → 0 |
| Hakai | 23.623 | 256 | 2 | 254 | 0 | 0 |
| Torii | 50.156 | 0 | 0 | 0 | 0 | 0 |
| Mirai | 233.865 | 27 | 18 | 9 | 0 | 0 |
| Philips Hue | 21.664 | 3 | 2 | 1 | 0 | 0 |
| Amazon Echo | 398.312 | 0 | 0 | 0 | 0 | 0 |

- **Kapasite baskısı olmayan beş kayıtta** sinyaller, kararlar, pencereler ve sıra birebir aynı.
- Kurgulanmış 23 laboratuvar ve negatif kontrol girdisinde de aynı (10 sinyal, kapasite kaybı yok).
- Hiçbir kayıtta sinyal eklenmedi ya da kaybolmadı; yalnız sinyalin alarma dönüşmesi değişti.
- Bütün çekimserliklerin tek nedeni eski motorda `capacity_exceeded` idi. Kota nedeniyle durdurulan sinyal yok.

## Alarm değişiminin kaynağı

| Kayıt | Dedektör | Alarm | Neden |
|---|---|---:|---|
| Hide and Seek | Giriş denemesi | 0 → 15 | Başka dedektörün kaybı artık etkilemiyor |
| Hide and Seek | Periyodiklik | 0 → 29 | Silinen kayıtlar 2 saatten uzun süredir boştaydı |
| Muhstik | Giriş denemesi | 12 → 86 | Başka dedektörün kaybı; 86 ayrı hedef |
| Muhstik | Port tarama | 1 → 3 | Başka dedektörün kaybı |
| Muhstik | Periyodiklik | 19 → 4 | Aradaki sinyaller artık geçerli; alarmlar kesintisiz birleşiyor |

## Değerlendirilemeyen pencereler

| Dedektör | Hide and Seek | Muhstik |
|---|---:|---:|
| Port tarama | 39.568 → 0 / 40.286 | 6.057 → 0 / 12.826 |
| Giriş denemesi | 6.595 → 0 / 6.715 | 1.021 → 0 / 1.110 |
| Periyodiklik | 6.595 → 48 / 6.715 | 1.011 → 0 / 2.140 |
| UDP/ICMP seli | 39.572 → 4 / 40.286 | 6.044 → 4 / 12.829 |

UDP'de kalan 4 pencere, başlangıçtaki 30 saniyelik beklemedir.

## Bellekte üretilen baskı girdileri

| Girdi | Eski | Yeni |
|---|---|---|
| Çok hızlı bağlantı yayılımı (3 pencere) | 3 çekimser | 3 çekimser: tarama dedektörünün kendi bütçesi doluyor |
| Sahte kaynaklı UDP | 4 çekimser | Dağıtık sel 4 alarm; UDP kuralı kendi tablosu dolduğu için 4 adayı durdurdu |
| Baskı, sonra sakinlik (40 pencere) | 40 çekimser | Baskıda 6 çekimser, sonra 1 alarm ve 33 birleşme |

Birinci satır açık bir sınırdır: bütçeyi tek başına dolduran tarama hâlâ alarm üretmez.
