# AğNöbet v1.0 — Phase 4M-B kaynak ve izolasyon kanıtı

3 Aralık 2026 · [Ölçüm manifesti](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/protection-and-preflight.json) · [Koşum JSON’u](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/completed-result.json) · [QA yürütücüsü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/completed-pilot.py)

## Ön kontrol ve uygulanan sınırlar

Beş Windows örneği toplam 15,25 GiB fiziksel RAM, **3,63–3,67 GiB** kullanılabilir RAM, %1–24 CPU, yaklaşık **16,95–17,18 GiB** commit ve **21,54 GiB** commit limiti gösterdi. Örneklerde `PagesInputPersec = 0`. QA diski yaklaşık **184,15 GiB** boştu. Docker Desktop/WSL ve mevcut iki canlı container salt okunur envanterle görüldü. Önceden çalışan süreçler kapatılmadı.

| Ölçüt | Pilot kontrolü |
| --- | --- |
| Host başlangıç / çalışma rezervi | Ayrı B pilotu başlangıcında ve her grup öncesi ≥2,5 GiB. İzleyici çalışma sırasında 1,5 GiB altında kendi sürecini sonlandıracak şekilde ayarlandı. Bunlar pilot için planlama eşikleridir. Phase 4M’nin 6 GiB eşiği değiştirilmedi. |
| RAM ve CPU | Windows Job Object, süreç ve job commit sınırı **768 MiB**, aktif süreç sınırı **1**, CPU hard cap **%6,25** (16 mantıksal CPU üzerinde yaklaşık bir mantıksal işlemci). Sınırlar işletim sisteminden geri okundu. |
| Süre ve kanıt | Pilot watchdog **45 sn / 128 MiB** toplam kanıt sınırını 250 ms aralıkla denetledi. Disk kontrolü örneklemelidir. Test girdisi ve kendi çıktı yazımları sınırlıdır. |
| Yazma ve ağ sınırı | Python audit kancası socket bağlantısı, alt süreçler, dotenv açılışı, QA dışı yazma ve reparse oluşturma girişimlerini durdurur. Testler mevcut kaynakları salt okunur kullandı. Env aktarımları ayıklandı, Python `-I -B`, pytest otomatik eklenti ve cache/logging kapalıydı. |
| Kanıt dizini | Benzersiz repo dışı NTFS dizini. Çalışma kökü kullanıcı ve SYSTEM ile sınırlandı. Python’un geçici dizinlerine verdiği varsayılan izinler bitişte sadece bu QA ağacında kullanıcı ve SYSTEM’e daraltıldı. Reparse point kalmadı. |

## Beş grup

| Grup | PASS | Son host boş GiB | Son private MiB | Süreç tepe WS MiB | Grup CPU sn | Grup elapsed sn | Son dosya / bayt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parser | 20 | 3,779 | 64,52 | 79,45 | 0,0625 | 0,172 | 34 / 133.949 |
| Detection | 14 | 3,780 | 64,63 | 79,88 | 0,0781 | 0,078 | 34 / 133.949 |
| Correlation | 9 | 3,780 | 64,63 | 79,88 | 0,0000 | 0,015 | 34 / 133.949 |
| Idempotency | 7 | 3,780 | 64,63 | 79,94 | 0,0313 | 0,032 | 34 / 133.949 |
| Güvenlik regresyonu | 6 | 3,780 | 64,73 | 80,07 | 0,0156 | 0,016 | 35 / 134.202 |

Tamamlanan tek süreçte tepe working set **80,09 MiB**, tepe private commit **64,73 MiB**, toplam CPU **1,25 sn**, harness elapsed **1,656 sn**, pytest özeti **0,45 sn**. Grup tepe WS değerleri o ana kadarki süreç tepesidir. CPU zamanı Windows sayaç çözünürlüğüne bağlıdır. Dosya sayısı ve boyutu mevcut QA ağacını kapsar ve pytest geçici dosya temizliğiyle değişebilir. Sentetik bloklama denemeleri ayrı ölçüldü. Kabul koşumunda **0 ağ bağlantısı girişimi, 0 subprocess, 0 izin dışı dosya işlemi** audit kancasında gözlendi. Kanıt, Python audit olayları ve Job kontrolleriyle sınırlıdır. Sistem genelinde paket kaydı veya kernel ağ izlemesi yapılmadı.

Hazırlık kayıtlarında engellenen `socket.gethostname` yerel makine adı sorgusudur. Pytest logging ve geçici symlink girişimleri de guard tarafından durduruldu. Başarılı koşum için kaynak dışı logging ve kolaylık symlink’i devre dışı bırakıldı. Güvenlik kanıtı başarısız denemeleri ve tamamlanan koşumu ayrı tutar. [Yerel ad tanısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/detail-stop.json) · [Dosya açılış tanısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/file-detail.json) · [Geçici symlink tanısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4mb-a052e1612237432184c6d9845b1da15b/accepted-stop.json)
