# AğNöbet v1.0 — A3.2-P güvenlik incelemesi

3 Aralık 2026 · Kod, sentetik kanıt ve özel Windows QA dizinindeki prosesler arası lease kabulünü kapsar. **RUNTIME_PILOT_ALLOWED = FALSE**. [Kabul matrisi](V1_RUNTIME_BRIDGE_QUOTA_LEASE_ACCEPTANCE.md)

## Docker Desktop ve WSL bağı

`RuntimeBridge` çalışma ortamını keşfetmez. Komisyonlama, Windows host ve boot ID, daemon/context/yerel endpoint, WSL instance/boot ID, guest memory ve cgroup namespace, mount ve filesystem namespace pin’lerini sağlar. Guest ölçümü, her seferinde yeni yerel challenge nonce’una ve bu kimliklere bağlanır. HMAC aynı payload’ı doğrular ve nonce doğrulama denemesinde tüketilir. Bilinmeyen attester, kayıp ölçüm, yanlış daemon veya context, değişen WSL boot ID ve eksik controller kapıyı kapatır.

Windows ve guest monotonik saatleri kendi epoch’larında kalır. Guest challenge alma → sample → cevap süresi guest içinde hesaplanır ve host round trip’ini aşamaz. Host örneği aynı challenge penceresinde alınmalıdır. Round trip en çok **2 sn**, kabul TTL’i challenge açılışından en çok **5 sn**. Guest RAM, KiB’den bayta çevrilir. Host fiziksel RAM ve Linux guest kullanılabilir RAM değerleri birlikte fakat iki ayrı kaynak olarak değerlendirilir.

Bu fazdaki bridge attester ve anahtar test amaçlıdır. Gerçek Docker Desktop/WSL namespace’ini kanıtlayan collector ve güvenli anahtar provizyonu açık. Docker Desktop’ın farklı backend’lerinde salt okunur Docker metadata’sı bu bağı tek başına sağlamaz. [Köprü kodu](../../apps/ingest/src/agnobet_ingest/runtime_bridge.py) · [Docker Desktop WSL backend](https://docs.docker.com/desktop/features/wsl/) · [Docker VMM seçenekleri](https://docs.docker.com/desktop/features/vmm/)

## Hard byte ve inode kotası

| Alan | Doğrulama |
| --- | --- |
| Girdi ve konfigürasyon | Private run kökü, UUID dizini, tek hardlink’li `input/capture.pcap`, ayrı sensör dizini. Yerel path denetimi üst dizinlerdeki symlink/reparse point ve traversal’ı reddeder. Inspect ve kernel mount tablosunda `/input` ile `/agnobet` salt okunur olmalı. |
| Output | Tek run/engine output dizini, daemon source ve mount ID eşliği, ayrı filesystem kimliği. Linux ext4/XFS için hard enforcement gözlemi, ayrı quota domain, pozitif byte/inode tavanı ve kalan kullanım payı. |
| Scratch | Zeek için `/tmp` ve `/dev/shm`. Suricata için ek iki motor dizini. Her tmpfs için bağımsız byte ve inode üst sınırı. Scratch toplamı varsayılan **32 MiB**. Output toplamı **16 MiB** ve her yazılabilir mount için en fazla **64 inode**. |
| Root ve diğer alan | Tam mount envanteri ve root mount’unun salt okunur olması gerekir. Ek yazılabilir mount veya overlay alanı, mount ID çakışması ve ortak quota domain reddedilir. |
| Release | Aynı bridge/namespace/run/engine/container kapsamı. Container ve cgroup yokluğu, tüm yazılabilir mount ID’lerinin kaybolması ve saklanacak kanıtın korunduğu gözlemi. |

Disk projesi kotası ve ayrı hard-limitli Linux filesystem iki adaydır. Windows bind veya 9p kaynağı, filesystem adı ya da Python byte sayacıyla kabul edilmez. Tmpfs için kernel byte ve inode tavanı fixture’da temsil edildi. Tmpfs tüketimi A2’nin cgroup bütçesiyle birlikte değerlendirilmeli. Gerçek projeye kota tanımlanmadı ve gerçek kernel limit ihlali ölçülmedi. Bu fazın **REAL_QUOTA_ACCEPTED** değeri **FALSE**. [Kota doğrulayıcısı](../../apps/ingest/src/agnobet_ingest/runtime_quota.py) · [Linux tmpfs limitleri](https://www.kernel.org/doc/html/next/filesystems/tmpfs.html) · [Linux hard quota ve project quota](https://www.kernel.org/pub/linux/docs/man-pages/book/man-pages-6.16.pdf#page=727)

## Lease, crash ve iki proses

Özel canonical base, daemon ID’nin SHA-256 özetiyle tek slot seçer. WSL boot değişimi ikinci slot yaratmaz. Önceden sağlanmış lock inode’u ve dizin kimliği sabittir. Windows `msvcrt.locking(LK_NBLCK)` ve Linux `flock(LOCK_EX|LOCK_NB)` ile tek sahip alınır. Durum değişikliği aynı klasörde exclusive geçici dosyaya, fsync ve replace ile yazılır. Linux dizin girişi ayrıca fsync edilir. Journal HMAC’i, PID, süreç başlangıç kimliği, nonce, daemon/namespace ve kayıtlı engine durumuyla denetlenir. Aynı lock altında geçici journal yazan aktif başka sahibi, ikinci proses **busy** olarak görür.

Crash sonrasında kernel lock açılırsa da etkin journal otomatik olarak temizlenmez. Yeni proses kalıcı durumu okuyup karantinaya alır. Acil temizlik yetkisi eklenmedi. `mark_launch` ile tam ID’nin bağlanması arasındaki belirsiz durumda release reddedilir. Suricata → Zeek geçişi aynı lock ve nonce altında tam container ID, kaynak serbestliği ve Suricata çıktı SHA kabulü ister. Windows atomic visibility testi, güç kesintisi ve storage rollback dayanıklılığına kanıt vermez. Anahtar ve dosya pin’leri kullanıcı tarafından yazılabilen journal alanından ayrı güvenilir provizyonda kalmalıdır. [Lease primitive](../../apps/ingest/src/agnobet_ingest/runtime_lease.py) · [Windows locking API](https://docs.python.org/3/library/msvcrt.html#msvcrt.locking) · [İki proses kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/two-process-result.json)

## Açık riskler

- **P0** Gerçek guest attester ve kernel/namespace kaynağı komisyonlanmadı. WSL restart veya daemon yeniden bağlanma akışı için gerçek kimlik ölçümü bekliyor.
- **P0** Hard kota enforcement, gözlenen writable mount seti ve release özel pilot ortamında kanıtlanmalı. Gerçek container yaratma izni bu fazın kapsamından ayrı.
- **P0** Gerçek taşıma ve CLI bağlantısı kapalıdır. Onay, pin’ler, resource eşikleri, image ve container policy kanıtları pilot açılmadan birlikte doğrulanmalı.
- **P1** Lease güvenilen ortak köke ve ayrı anahtar saklamasına dayanır. Aynı yetkili yönetici tarafından kök, anahtar ve önceki imzalı dosya birlikte geri yüklenirse bu yerel journal tek başına anti-rollback kanıtı vermez.
- **P1** Windows iki proses testinin Linux, Docker Desktop VM, gerçek container orphan ya da fiziksel güç kaybı üzerinde sonucu bulunmuyor.
- **P2** Geçiş, stdout/stderr ve kaynak ölçümünün uzun pilot süresindeki maliyeti bekliyor.
