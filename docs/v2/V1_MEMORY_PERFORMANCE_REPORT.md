# V1 Bellek ve Performans

Ürün motoru, araştırma çıkarıcısından ayrı ölçüldü. Aynı bilgisayar, aynı girdi, aynı anda tek süreç, her motor için iki tur. [Kanıt](../evidence/detect-03a/cost.json)

**Bunlar çevrimdışı ölçümlerdir; canlı yakalama kapasitesi değildir.**

## Hız

İki turun aralığı; "sn" yalnız motor içinde geçen süreye göredir.

| Girdi | Motor | Paket/sn | p50 / p95 / p99 (µs) | En uzun duraklama |
|---|---|---:|---|---:|
| Muhstik | Eski | 19.553–19.667 | 46–47 / 66–69 / 114–115 | 62–63 ms |
| | Yeni | 17.936–18.689 | 47–48 / 76–87 / 125–128 | 63–66 ms |
| Bağlantı yayılımı | Eski | 18.697–18.932 | 38 / 55–57 / 80–82 | 309–316 ms |
| | Yeni | 18.368–18.632 | 48 / 62–65 / 93–96 | 135–139 ms |
| Sahte kaynaklı UDP | Eski | 25.359–25.613 | 34 / 44–48 / 68–71 | 168–169 ms |
| | Yeni | 21.877–22.136 | 40 / 50–53 / 75–79 | 163–168 ms |
| Baskı, sonra sakinlik | Eski | 16.360–16.476 | 41 / 60–63 / 93–96 | 232–248 ms |
| | Yeni | 16.178–16.235 | 49 / 67–68 / 100–101 | 147–153 ms |

- **Gerileme:** paket başına maliyet Muhstik'te ortalama %7, sahte kaynaklı UDP'de yaklaşık %16 arttı. Neden: dedektör başına hesap ve kaybın sayılması.
- **Kazanç:** bağlantı baskısında en uzun duraklama yaklaşık yarıya indi.
- p50 yayılımda 38'den 48 µs'ye çıktı, ortalama maliyet ise neredeyse aynı.

## Bellek

| Girdi | Ortalama RAM, eski → yeni | Tepe RAM, eski → yeni |
|---|---:|---:|
| Muhstik | 64 → 64 MiB | 81 → 81 MiB |
| Bağlantı yayılımı | 169 → 118 MiB | 192 → 123 MiB |
| Sahte kaynaklı UDP | 125 → 123 MiB | 143 → 139 MiB |
| Baskı, sonra sakinlik | 132 → 115 MiB | 142 → 121 MiB |

CPU süresi duvar süresine eşit: motor tek çekirdek kullanır.

## Tablolar dolduktan sonra

Örneklenen en büyük kayıt sayıları (bağlantı yayılımı):

| Tablo | Eski | Yeni |
|---|---:|---:|
| Port tarama | 283.420 | 60.181 |
| Periyodiklik penceresi | 130.001 | 4.097 |
| UDP/ICMP hedefleri | 212.489 | 242.999 |
| Dağıtık sel | 154.538 | 149.539 |

UDP tablosu biraz büyüdü; toplam ortak bütçe aynı.

## Uzun kayıt

- 112 saatlik Hide and Seek'te bellek 38'den 110 MiB'ye çıkıyor; son yarıda artış 7 MiB. Eski motorda tepe 106 MiB. Büyüme, sınırlı tabloların dolmasıdır (yük belleği, konuşma geçmişi).
- 30 baskı penceresinde tablo boyutunun sabit kaldığı testle denetleniyor.
- Pencereler kapanınca ortak bütçe tam olarak geri veriliyor.
- Bellekte tutulan sinyal listesi, alarm motoruna iletildikten sonra 10.000 ile sınırlı.

Hide and Seek değerleri üç süreç birlikte çalışırken alındı; bu yüzden hız tablosunda yok.
