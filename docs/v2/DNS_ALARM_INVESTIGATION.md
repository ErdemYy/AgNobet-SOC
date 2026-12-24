# TCP 53 Alarmının İncelenmesi (B14)

23 Aralık 2026 · LIVE-04A

**Sınıflandırma: UNRESOLVED.** Saldırı da yanlış alarm da kanıtlanmadı. Bağımsız etiket yok.

## Elde ne var

| Gözlem | Değer |
|---|---|
| Alarm | Tek kaynaklı DoS adayı, orta önem, güven 0,4; 11:20:50–11:21:40 |
| Son pencere | 10 saniyede bu bilgisayardan tek bir bağlantı-yerel uca 3.940 paket |
| ACK'siz SYN | 657 |
| Kural eşikleri | 2.000 paket ve 100 SYN |
| Örnek paketler | TCP 53; ACK ve FIN bayrakları görülüyor |

## Neyi destekliyor, neyi desteklemiyor

| Soru | Yanıt |
|---|---|
| Yoğun trafik var mıydı? | **Evet**, kural doğru saydı |
| Yönü? | Sayılan paketler bu bilgisayardan dışarı |
| Bağlantılar kuruldu mu? | **En azından bazıları.** Örneklerdeki ACK ve FIN bunu gösterir |
| 657 ayrı bağlantı mı? | **Bilinmiyor.** Yeniden gönderilen SYN'ler de sayılır |
| 3.940 istek mi? | **Hayır.** Paket istek değildir. SYN başına 6 paket düşüyor; kısa ve tamamlanmış bağlantılarla uyumlu, kanıtı değil |
| DNS sorgusu mu? | **Bilinmiyor.** Port 53 tek başına kanıt değildir, içerik okunmaz |
| Hedef yanıt verdi mi? | Kural bakmıyor; oran kaydedilmedi |
| Hangi program? | **Bilinmiyor.** Ürün toplamaz |

En olası meşru açıklama, bilgisayarda tanımlı bağlantı-yerel DNS sunucusuna çok sayıda kısa TCP bağlantısıdır. Bu bir varsayımdır.

## Çevrimdışı deney

Bellekte kurulan paketlerle mevcut kural (`test_live04a.py`):

| Girdi | Port | Alarm |
|---|---|---|
| 700 yanıtlanan, düzgün kapanan kısa bağlantı | 53 | Evet, orta |
| 700 yanıtlanan, düzgün kapanan kısa bağlantı | 443 | Evet, orta |
| Hiç yanıtlanmayan, tekrarlanan SYN | 53 ve 443 | Evet, orta |
| 90 kısa bağlantı | 53 | Hayır |

**Kural başarılı kısa bağlantılarla yanıtsız SYN yığılmasını ayıramıyor.** Tek yöne bakar ve yanıtları kullanmaz. Port kuralı etkilemiyor; bu yüzden 53'ü beyaz listeye almak asıl sorunu çözmez, kör nokta açar.

## Yapılmayan

Eşik, kural, alarm politikası ve port listesi değişmedi. `live_ids.py` bayt bayt aynı. Öneri: [DETECT-03B](DETECT_03B_POLICY_PROPOSAL.md).

## Çözmek için gereken

Aynı oturumda yönü ve yanıtları sayan bir ölçüm ile bağımsız bir kaynak: DNS istemcisinin kendi günlüğü veya trafiği üreten programın bilinmesi.
