# AğNöbet v1.0 — Hard kota uygulanabilirliği ve kanıt açıkları

3 Aralık 2026 · **`REAL_QUOTA_ACCEPTED = FALSE`**

| Aşama | Sonuç | Kanıt |
| --- | --- | --- |
| Capability observed | UNVERIFIED | Docker Desktop overlayfs ve containerd snapshotter bildiriyor. Kernel build adı biliniyor. Kernel kota yapılandırması, ilgili filesystem feature bitleri ve kernel kota sorgusu yok. Cgroup v2, mount başına disk kotası kanıtı sağlamaz. |
| Mount compatibility observed | UNVERIFIED | Windows tarafında `docker_data.vhdx` ve `ext4.vhdx` görülüyor. VHDX adı, `/var/lib/docker` altındaki backing mount, superblock, filesystem UUID, mount seçenekleri ya da gelecekteki `/output` yolunun gerçek tipini kanıtlamaz. |
| Hard quota configured | UNVERIFIED | Mevcut motor çalışma alanına ait `project`/`dedicated` domain, hard byte/inode sayıları ve mount eşliği kaydı yok. |
| Hard quota enforced | UNVERIFIED | Gerçek kernel yazma reddi ve kaynak serbest bırakma kanıtı yok. Bu fazda byte veya inode dolum testi yapılmadı. |

## Writable mount sözleşmesi

`verify_quota`, aynı scope ve guest namespace içinde Docker inspect ile kernel mount tablosunu eşler. `/input` PCAP ve `/agnobet` sensör bind’ları salt okunur, `/` salt okunur, `/output` tek özel yazılabilir bind olmalıdır. `/output` için ext4/XFS üzerinde ayrık project ya da dedicated kota domain’i, pozitif hard byte ve inode limitleri ve kullanım sayıları gerekir. Sözleşme Windows bind’ından Linux project kota sonucu çıkarmaya izin vermez. Docker host/VM arası bind çevirisi ve guest superblock eşliği bağımsız doğrulanmalıdır. Overlayfs katman davranışı ve root read-only ayrı kontrollerdir. [Kota doğrulayıcısı](../../apps/ingest/src/agnobet_ingest/runtime_quota.py) · [Docker bind mount](https://docs.docker.com/engine/storage/bind-mounts/) · [Linux OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html)

Yazılabilir scratch kümesi `/tmp` ve `/dev/shm` ile Suricata için ek `/var/run/suricata` ve `/var/log/suricata`. Varsayılan scratch bütçesi motor başına toplam **32 MiB**, `/output` **16 MiB**. Doğrulayıcı her yazılabilir mount için **en çok 64 hard inode** ve ayrık domain bekler. A2 adaptörü scratch için boyut yapılandırır. Özellikle `/dev/shm` boyut kanıtı, hard inode limitinin gerçek mount’ta gösterilmesini gerektirir. Linux tmpfs byte ve inode tavanları sunar ve bellek kullanır. Mevcut guest tmpfs seçenekleri ve swap davranışı bu fazda doğrulanamadı. [A2 adaptörü](../../apps/ingest/src/agnobet_ingest/docker_sequential.py) · [Docker tmpfs](https://docs.docker.com/engine/storage/tmpfs/) · [Linux tmpfs](https://kernel.org/doc/html/next/filesystems/tmpfs.html)

## Ayrı onay gerektiren seçenekler

| Seçenek | Maliyet ve güvenlik sınırı |
| --- | --- |
| Önce mevcut uygun ext4/XFS alanında salt okunur capability keşfi | Mevcut özel Linux mount doğrulanabilirse ek VM ve düşük bellek yükü. Guest ile daemon namespace bağı ve mount feature/limit readback gerekir. Paylaşılan Desktop storage’a kota uygulanması izolasyon sınırını büyütür. [Linux ext4 project quota](https://man7.org/linux/man-pages/man5/ext4.5.html) |
| Ayrı izole Linux çıktı filesystem’i | Mevcut paylaşılan store’a dokunmadan sınır ve temizleme denetlenebilir. Ek disk, mount/provizyon yetkisi ve doğrulama yükü getirir. Ayrı VM gerekirse Windows RAM maliyeti artar. |
| tmpfs’i scratch ile sınırlı tutma | Taze mount başına byte/inode kanıtı gerektirir ve düşük RAM bütçesini tüketir. `/output` için mevcut ext4/XFS sözleşmesi ayrıca karşılanmalı. Paternin değiştirilmesi ayrı tasarım ve veri koruma kabulü gerektirir. |

En küçük güvenli adım, önce gerçekten kullanılabilecek izole bir scratch/output yolu için güvenilir salt okunur mount ve capability kanıtı almaktır. Uygun yol bulunursa ayrı onayla sadece o izole alanda, pcap ve motor kullanmadan, ayrı byte ve inode sınır testleri ve temizleme kanıtı tasarlanabilir.

