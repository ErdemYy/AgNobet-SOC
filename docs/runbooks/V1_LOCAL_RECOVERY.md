# AğNöbet v1.0 — Yerel kurtarma provası

Bu prosedür ayrı Compose projesi, sentetik çevrimdışı PCAP ve yeni restore volume’leri kullanır. Canlı geliştirme bakımı ayrı onay gerektirir. [Kurulum ve araç](V1_LOCAL_INSTALL.md)

## PostgreSQL 0012

1. Kaynak çalışma alanında işlemci ve analist yazılarını durdurun. Prova aracı önce temiz `0012` kurulumuna PCAP, sentetik oturum, vaka, sensör ve model kayıtlarını ekler. Standart bir logical restore ile ayrı bakım kopyası üretir. Alembic downgrade bu kopyayı `0011` eşdeğeri yapar ve yalnız ilgili indeksi kaldırır.
2. `0011` tablo adetlerini ve sıralanmış satır SHA-256 özetlerini alın. `pg_dump --format=custom --no-owner --no-acl` çıktısını bellekte AES-256-GCM ile şifreleyin. Prova anahtarı yalnız süreç belleğindedir. Gerçek bakımda arşiv ve bağımsız erişim kontrollü anahtar kurtarma yolunu bakım başlamadan doğrulayın.
3. Arşivdeki revizyonu ve iç dosya hash’ini doğrulayın. Yeni rollback hedefinde `pg_restore --exit-on-error --single-transaction --no-owner --no-acl` uygulayın ve tablo imzasını kaynakla karşılaştırın.
4. Bakım kopyasında `0012` çalıştırın. Revizyonu, `detection_signals.event_ids` GIN indeksini, doğal sorgu planını ve indeksin koşulu karşılayabildiğini kontrol edin. Yeniden başlatıp tüm tablo imzalarını, FK durumunu ve yetkili API gözlemlerini doğrulayın.
5. Başarısız yükseltmede yazıları kapalı tutun. Doğrulanmış `0011` geri yükleme hedefi kurtarma adayıdır. Gerçek hedefe geçişte bağlantı, roller, bağımlılık başlangıç sırası ve tekrar yazma açılışı ayrı bir operatör kararıdır. Prova eski hedefi bağımsız doğrular.

## Redis R9C AOF ve RDB

1. İşçileri ve uygulama yazılarını durdurun. Grup cursor’ını iki formata da dahil etmek için AOF yeniden yazımının başarılı bitişini doğrulayın ve RDB snapshot alın. Prova bunu izole checkpoint hesabıyla yapar. AOF dizini ile RDB dosyası temiz servis duruşundan sonra alınır ve bellekte şifrelenir. ACL ve sağlık parolası ayrı salt okunur credential volume’ündedir.
2. Bir boş volume’e AOF+RDB kopyasını, diğer boş volume’e yalnız RDB’yi yerleştirin. İkinci hedefte RDB yüklemesini sınamak için AOF devre dışıdır. Bu değişiklik yalnız RDB restore hedefindedir.
3. Her hedeften stream kayıt özeti ve tüketici grubu cursor/lag/pending değerini okuyun. Sağlık hesabının yalnız ping yetkisini, varsayılan erişim reddini ve API rolünün stream yazma reddini doğrulayın.
4. Asıl izole Redis’i yeniden başlatıp stream ile grup durumunu tekrar karşılaştırın. Oturum ve kalıcı deliller için PostgreSQL doğrulaması ayrıca gerekir.

## Plansız Redis kesintisi

1. Üreticileri ve işçileri duraklatın. Kurtarma boyunca mevcut AOF manifestini, base ve incremental dosyaları ve son RDB snapshot’ını birlikte koruyun. Tanılamayı izole bir kopyada yapın.
2. Stream satır sayısını, ID listesini ve payload hash’lerini, her grubun son teslim edilen ID’sini, `entries-read`, lag, pending ID’leri, sahiplerini, teslim sayılarını ve dead-letter sayısını güvenilir checkpoint, üretici kayıtları ve kalıcı PostgreSQL kapsamıyla karşılaştırın. PEL’de yükü eksik ID, eksik veya değişmiş payload, açıklanamayan cursor/PEL farkı ya da PostgreSQL’de karşılığı bulunmayan ACK varsa işçileri kapalı tutun. Son doğrulanmış arşiv veya özgün kaynakla operatör uzlaştırması gerekir. Redis PING ve API readiness, bu bütünlük kararının yerine geçmez.
3. Eksik ID olmadığı doğrulanmış bir cursor gerilemesinde izole kopyada normal işçi teslimini ve idempotent replay’i tamamlayın. Önceki ve sonraki gözlem, tespit, vaka ve audit adetlerini karşılaştırın. İki grup ve dead-letter kuyrukları temizlendiğinde kontrollü yeniden başlatma kararı verin. Cursor’ı son ID’ye atlatmak işlem bekleyen kayıtları atlayabilir.
4. Karşılaştırma ve replay sonuçlarını saklayın. Planlı sonraki duruştan önce AOF rewrite tamamlanmasını ve yeni RDB snapshot’ını doğrulayın.

`appendfsync everysec` altında host kesintisi son yazıları kaybettirebilir. RDB yalnız snapshot anını kapsar. Redis ikisi de etkinse multipart AOF’u seçer. Faz 4B laboratuvarında proses `SIGKILL` sonrası stream korunurken cursor checkpoint’e geriledi. Başarılı replay, yalnız saklanmış kayıtların tekrar işlenebildiğini doğrular. [Redis kalıcılık dokümantasyonu](https://redis.io/docs/latest/management/persistence/)

## Redis 8.4.8 aday doğrulaması

```powershell
uv run --locked python -m scripts.v1_local_acceptance --prepare-images --preflight
uv run --locked python -m scripts.v1_redis_recovery --upgrade-rehearsal --result "C:/QA/agnobet-redis-upgrade.json"
```

İkinci komut yalnız sentetik veri, yeni Compose projeleri, yeni volume’ler ve loopback portlarıyla çalışır. Kaynak 8.2.11 ve aday 8.4.8 imajları önceden hazır olmalıdır. Preflight eski canlı sürüm için `legacy_aof_recovery_review_required` bildirir.

Prova 8.2.11’de alınan RDB snapshot’ını geri dönüş hedefinde, multipart AOF kopyasını 8.4.8 hedefinde açar. İki hedefin ayrı data volume’leri vardır. 8.4.8 üzerinde yeni yazı başladıktan sonra eski snapshot’ta eksik kalan kayıtları üretici kayıtları ve kalıcı PostgreSQL ile uzlaştırın. Herhangi bir payload eksik veya değişmişse otomatik replay’i durdurun. Doğrulanmış eski snapshot ayrı hedefte açılamıyorsa geri dönüş **BLOCKED** durumundadır.

Multipart AOF, RDB tabanı ve artımlı komut kayıtları içerebilir. İki sürümün `RDB_VERSION` değeri 12’dir. Bu numara artımlı AOF komutlarının ve R9C altında replay davranışının sürümler arası uyumluluğunu kanıtlamaz. Geri dönüş için güncelleme öncesi arşivi kullanın. [Redis 8.2.11 RDB tanımı](https://github.com/redis/redis/blob/8.2.11/src/rdb.h) · [Redis 8.4.8 RDB tanımı](https://github.com/redis/redis/blob/8.4.8/src/rdb.h)

Canlı geçiş ayrı kullanıcı onayı ve bakım penceresi gerektirir. Onaydan sonra mevcut güvenli config ve adlandırılmış rollerle ayrı restore volume’ünde önce 8.4.8 adayını doğrulayın. İmajı rapordaki digest ile sabitleyin. Korunan eski data volume’ünü ve değişmez geçiş öncesi yedeğini geri dönüş için saklayın. Eski motorun yeni sürümün yazdığı dosyaları açabildiğini varsaymayın. Arşiv güvenilirliği, AOF yükleme kayıtları, grup/PEL ve PostgreSQL karşılaştırması, health ve rol sınırları geçmeden işçileri açmayın. [Aday ve test sonucu](../reports/V1_PHASE_4C_REPORT.md)

Prova, process duruşuna dayalı sentetik logical backup ve AOF/RDB geri yüklemesidir. Donanım güç kaybı, PITR, off-host saklama, gerçek anahtar escrow ve üretim RTO/RPO kapıları ayrıca açıktır. [Kurtarma mimarisi](../architecture/backup-and-disaster-recovery.md)
