# Kritik düzeltmeler ve test kanıtı

4 Aralık 2026 TRT · Kaynak tabanı `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` · Yerel düzeltme [streams.py](../../apps/ingest/src/agnobet_ingest/streams.py) · QA `a8e9f5e5bc4940b5bd71f1a36a4c405d`. Dosya özetleri ve ham test çıktıları QA dizininde.

## Persister DLQ ve ACK

Önceki akış PostgreSQL hata kaydını commit ettikten sonra Redis'e işlem dışı pipeline ile XADD ve XACK gönderiyordu. Sunucu XADD'i reddettiğinde sıradaki XACK yine uygulanabiliyordu. XADD sonrası kopma veya kayıp ACK yanıtıyla gelen eski teslim ayrı bir XADD oluşturabiliyordu. Dört hedefli mock test mevcut kodda FAIL verdi. Kanıt `dlq-before.txt`.

Düzeltmede PostgreSQL hata kaydı önce commit ediliyor. Redis 7+ Lua komutu aynı kaynak stream, consumer group ve mesaj ID'sinin PEL durumunu okuyor. XACK yetkisi yazı öncesinde kontrol ediliyor. DLQ XADD başarılı olunca aynı sunucu komutunda XACK uygulanıyor. PEL girişi kalmamış eski teslim yeni DLQ üretmiyor. DLQ içeriğine kaynak stream ve grup ekleniyor. XRANGE ve XCLAIM arasındaki atomik kontrol, trim edilmiş girdinin PEL izini hata kaydı ve DLQ yazımı başarıyla tamamlanana kadar koruyor. Yanlış stream yanıtı ve uyuşmayan envelope run ID'si reddediliyor.

Redis Lua çalışması başka komutlarla iç içe geçmez. Yazılmış komutların Lua hata durumunda otomatik rollback'i yoktur. Grup ve ACK izni bu nedenle ilk yazıdan önce doğrulanır. PostgreSQL ve Redis arasında ortak transaction yoktur. Redis AOF, güç kaybı, geçmiş DLQ girdilerinin uzlaştırılması ve iki tüketici grubuyla gerçek recovery ayrı kabul gerektirir. PostgreSQL hata tekilleştirmesi hâlâ `(stream_message_id, stage)` anahtarını kullanıyor. Redis stream/grup kimliği bu DB kısıtına eklenmedi. Detector kendi checkpoint/DLQ yolunu kullanıyor. [Redis Lua API](https://redis.io/docs/latest/develop/interact/programmability/lua-api/) · [Redis XCLAIM](https://redis.io/docs/latest/commands/xclaim/)

## 4Q hata matrisi

| ID | Bu koşuda kanıtlanan kapsam | Kalan kabul |
| --- | --- | --- |
| F01 | Mock transaction açılış hatasında PEL korunuyor. PASS. | İki servisli kesinti. |
| F02 | Mock insert hatasında ACK yok. PASS. | Gerçek batch mid-insert ve karışık kayıt. |
| F03 | PostgreSQL transaction rollback testi PASS. | Redis PEL ile aynı fault koşusu. |
| F04 | Geçerli event için commit sonrası XACK ayrı adım. Kod incelemesi. | Gerçek PG commit ve Redis ACK yanıt kaybı. |
| F05 | Mock belirsiz commit sonucu ACK üretmiyor. PASS. | Gerçek commit/rollback dalları ve izleyen teslim. |
| F06 | Aynı observation için gerçek PostgreSQL idempotent insert PASS. | Stream ve worker yeniden teslimi. |
| F07 | Hedef belirtmeyen `ON CONFLICT DO NOTHING` farklı içerikli aynı ID için sessiz başarı riski taşıyor. UNVERIFIED. | Karşılaştırmalı payload ve kaynak çatışma kabulü. |
| F08 | Kalıcı DLQ komutu ulaşmadan kesilen worker'ın yeniden denemesi mock PASS. | Gerçek restart, normal event ve teslim bütçesi. |
| F09 | Trim edilmiş girdiyi koruyan yol eklendi. | Gerçek Redis yanlış tip ve yeniden reclaim testi eklendi, NOT RUN. |
| F10 | Mock tekrar ve kaynak PEL tabanlı aktarım PASS. | Gerçek PG, Redis ve doğru ACL ile karışık batch. |
| F11 | Dört özgün fault mock testi düzeltme sonrası PASS. | Redis üzerinde ACK yanıtı kaybı testi eklendi, NOT RUN. |
| F12 | Başarı sırası kodda ve DB transaction testlerinde incelendi. | Ayrı worker prosesi ile gerçek ACK sonrası crash. |
| F13 | Yanlış stream ve run mismatch mock PASS. | Gerçek iki stream/grup ve DB anahtar çakışması, test edilen ACL profili. |
| F14 | Correlator tekrar teslim, evidence üyeliği, scope ve commit öncesi hata gerçek DB ile PASS. | İki Redis grubu ve SOC zinciri. |

101 hedefli Python sonucu arasında ilk 9 DLQ testi yer alır. Son değişikliğe karşı 9 DLQ testi ayrıca PASS. PostgreSQL tarafında 10 kalıcılık ve 4 correlator testi ayrı PASS. Redis entegrasyonu BLOCKED. Host örneklerinde test penceresi en az 7.810 MiB kullanılabilir RAM, en fazla %23 CPU ve yaklaşık 177,9 GiB C: boşluğu gösterdi. PostgreSQL örneklenen tepe toplam working set yaklaşık 155 MiB. Docker kaynak sayısı sıfır. QA PostgreSQL 17.12 durduruldu ve korunmuş veriler doğrulandı. 11 P0, 5 P1, 3 P2 açık. İlgili kapılar G4 BLOCKED, G5 UNVERIFIED. [Kabul kararı](V1_FINAL_RELEASE_GO_NO_GO.md)
