# Faz 1 Kaynak Raporu · Normal Trafik

22 Aralık 2026 · `lab_live` · [Ana rapor](LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md) · [Kanıt](LAB_PHASE1_EVIDENCE.json)

## Ön kontrol

| Koşul | Ölçüm | Gerek | Sonuç |
|---|---|---|---|
| Boş RAM (5 sn arayla 6 örnek) | 7,19–7,21 GiB (toplam 15,25 GiB) | ≥ 6 GiB | ✓ |
| Boş commit | 14,24–14,28 GiB | Uygulamanın kendi kapısı | ✓ |
| Boş disk `C:` | 22,9 GiB | ≥ 10 GiB | ✓ |

## Koşu sırasında

Örnekleme aralığı yaklaşık 0,5 sn (en büyük boşluk 0,73 sn). "Uygulama", başlatıcı ve bütün alt süreçleridir (sunucu, Node, dumpcap, kısa PowerShell denetimleri). Test tarayıcısı ve örnekleyici bu toplama girmez, ama sistem değerlerine girer.

| Ölçüm | Oturum A | Oturum B |
|---|---|---|
| Örnek / süre | 232 / 118,9 sn | 127 / 64,5 sn |
| En düşük boş RAM | 6,66 GiB | 6,80 GiB |
| Uygulama belleği, medyan / en çok | 158,9 / 299,9 MiB | 158,8 / 301,2 MiB |
| Uygulama CPU, medyan / en çok (%100 = bir çekirdek) | %6,0 / %210,8 | %6,0 / %209,7 |
| Sistem CPU, medyan / en çok | %5,5 / %38,4 | %3,6 / %36,6 |
| `C:` boş alan azalması (bütün sistem) | 2,05 MiB | 0,39 MiB |

- Kapı sınırı 2 GiB + 96 MiB. En düşük boş RAM bunun çok üstünde kaldı; kaynak kapısı koşuyu durdurmadı.
- Bellek toplamı süreçlerin çalışma kümelerinin toplamıdır; paylaşılan sayfalar birden çok kez sayılabilir.
- CPU tepeleri kısa sürelidir. Hangi alt süreçten geldikleri ayrıca ölçülmedi.
- Faz 1 profilinin tamamı 22,4 KB (13 dosya). Bunun 9,3 KB'ı referans günlüğü ve beş koşu kaydı. Ham paket dosyası yok.

## Kapanıştan sonra

Boş RAM 7,15 GiB, boş disk 22,92 GiB. 47631 ve 47632 portları ile lab adreslerinde dinleyici kalmadı. Uygulama, dumpcap ya da tshark süreci kalmadı.

## DETECT-02B için sınırlar

Bu ölçümler yalnız `normal` trafiğe aittir (koşu başına 274–280 paket). Flood senaryolarının CPU ve bellek yükü ölçülmedi; buradan tahmin edilmemeli. Faz 2 öncesinde boş RAM yeniden ölçülmeli.
