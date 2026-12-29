# DETECT-03B · Politika Önerisi

23 Aralık 2026 · **Yalnız öneri. Uygulanmadı, karar kullanıcının.**

## Sorun

`single_source_flood` yanıt alan yoğun kısa bağlantılar ile yanıtsız SYN yığılmasını [ayıramıyor](DNS_ALARM_INVESTIGATION.md).

## Öneri

Alarm kuralı aynı kalsın. Yanına, karara girmeyen anonim **bağlam** eklensin:

| Ölçüm | Neyi ayırır |
|---|---|
| Farklı kaynak portuyla başlayan SYN sayısı | Yeni bağlantı ile tekrar gönderimi |
| Yanıtlanan SYN oranı (SYN-ACK / SYN) | Çalışan hizmet ile yanıtsız yük |
| Düzgün kapanan bağlantı oranı (iki yönde FIN) | Tamamlanan iş ile yarım kalan |
| Hedeften kaynağa paket oranı | Tek yönlü yük |
| Yön: bilgisayardan dışarı / içeri | Kendi yazılımı ile dışarıdan gelen |

Ters yön görünmüyorsa oranlar `null` kalır ve kural bugünkü gibi davranır.

## Aşamalar

1. **Gölge.** Ölçümler hesaplanır, alarmın yanında gösterilir. Alarm sayısı değişmez; karar eşliği testle korunur.
2. **Veri.** Etiketli normal ve saldırı kayıtlarında dağılımlar incelenir. Ayar için kullanılan kayıt doğrulamada kullanılmaz.
3. **Karar.** Yeterli bağımsız veri olursa ayrı bir politika sürümü: örneğin yanıtlanan ve kapanan bağlantılar yoğunsa alarm yerine düşük önemli "yoğun meşru görünümlü trafik" gözlemi.

## Reddedilen yollar

- **Port 53'ü beyaz listeye almak:** DNS üzerinden yapılan yükü gizler, 443'te aynı sorun kalır.
- **Eşiği yükseltmek:** Tek etiketsiz oturuma göre ayar olur.
- **Yanıt oranını doğrudan alarm koşulu yapmak:** Hizmeti ayakta kalan gerçek yükü kaçırabilir. Önce veri gerekir.

## Riskler

- Yeni sayaçlar bellek ister; mevcut ortak bütçeye ve kayıp sayaçlarına bağlanmalı.
- Kural değişikliği `final-2` ile mühürlenen değerlendirmeyi etkileyebilir. 3. aşamadan önce ayrı inceleme gerekir.

## İstenen karar

Yalnız 1. aşama (gölge ölçüm) onaylansın mı?
