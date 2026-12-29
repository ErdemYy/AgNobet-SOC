# PAR-007 · Foundation entegrasyon notu

## Git ilişkisi

| Referans | SHA |
|---|---|
| Ortak ata | `f70a691f8bd1d1704761b5dc66ae3113315721b2` |
| Foundation başlangıcı | `3812390aba5477d2a141934734f3ed0956d1367a` |
| Detection araştırması başlangıcı | `5af8396899f480537855628c73bf5452406bc22d` |
| İncelenen foundation | `d8fbb59ec7b323c4ea28b78a4d62f4f857dd58c1` |
| PAR-007 başlangıcı | `9b8f2c8fe58ffafd5c114055b9dfa472a92e8280` |
| PAR-007 kaynak ve testler | `faacf5a7bf5b7b7bcf067c7366aaba7d4e613810` |

`git merge-base 3812390 5af8396` ve `git merge-base d8fbb59 9b8f2c8` aynı ortak atayı verdi. İlk çiftte `git rev-list --left-right --count` 1 ve 3, ikincide 3 ve 5 commit gösterdi. Başlangıçlar birbirinin atası değil. Foundation tarafında sunum belgesi, ardından `840c913` V2-01 ve devir güncellemesi var. Araştırma tarafında üç lisans commit’i, ardından PAR-001–006 var.

Ortak atadan her iki uca `git diff --name-only` kümelerinin kesişimi boş. Foundation’ın 43 dosyalık farkında hedef Python yolları yok. Bu kontrol yalnız kaydedilmiş içerikleri kapsıyor. V2-01B çalışma dizinindeki olası değişiklikler ile gelecekteki API kararları için entegrasyon anında tekrar kontrol et. Merge denenmedi. Araştırma dalının izlediği uzak referans hâlâ `origin/main`. Yayın yapılmadı.

## Ortak karar gerektiren işler

Salt okunur incelenen foundation kaynakları `docs/v2/API_CONTRACTS.md`, `SYSTEM_ARCHITECTURE.md`, `ML_VALIDATION_PLAN.md`, `SECURITY_REQUIREMENTS.md`, `REPOSITORY_AUDIT.md` ve `MASTER_ROADMAP.md`.

1. **Alarm ekranı.** [Durum sözleşmesine](DETECTION_STATE_CONTRACT.md) göre izin, doğrulama, kaynak ve son karar ayrı sunulmalı. Windows `live` → `real_live` yalnız yakalama bağlamı tutarlıysa, `lab_live` → `isolated_lab`, `offline_replay` → aynı kaynak. `lab_simulation` AlertEngine’e alınmıyor. Geçmiş UDP kaydını yeni alanlardan hareketle değiştirme. Sekiz kuralın yetkisini değiştirmek kullanıcı kararı gerektirir.
2. **ML.** Mevcut `/ml/models`, ayrıntı ve `/ml/health` alanlarında `experimental` ve sayım desteği mevcut. İstemcide `apps/web/src/lib/ml.ts` durum kümesini, sayım haritasını ve `parseGate` kullanımını iki profilde test et. Yeni sürümde artefakt, salt veri seti eşikleri, eşlik, araştırma ve operasyonel onay ayrı gösterilebilir. Mevcut çift anlamlı `dataset_gates_passed` alanını tek taraflı yeniden tanımlama. Ana profil ve Windows için aynı test raporunu kullan. Foundation G1–G10 kontrollerini kayıt sisteminin mevcut dört kontrolüne indirgeme.
3. **Defter.** HTTP ayrıntı ve toplu görünüm mevcut biçimde kaldı. `apps/web/src/lib/live-measurement.ts` içinde `falseAlarms` sayısal alanı gereklidir. UI’da “işaretli pencere” ve “olağan olduğu varsayılan trafik” ifadelerini kullan. V3 için sürümlü ayrıntı ve toplama uçlarını birlikte tanımla. Kimlik ve kaynak bağlamıyla bağımsız inceleme kanıtını ilişkilendir. V1/V2’de bulunmayan alarm, birleştirme ve kalite sayaçlarını null bırak. Eski ayrıntı oranı ile yeniden hesaplanan oranı ayırt et.
4. **Kalite.** [Kalite sözleşmesi](CAPTURE_QUALITY_CONTRACT.md) ve foundation §2.3 için oturumun hangi nesnede taşındığını iki profilde kesinleştir. `capacityTelemetry` eksikken önerilen iki zorunlu akış sayacı sağlanamıyor. Nesneyi isteğe bağlı veya alanları nullable yapma kararını ortak al. SSE ve snapshot için örnek zamanı, kaynak, reset ve bayat veri durumlarını aynı ayrıştırıcıda test et. `capture_quality.py` bağımsızdır. Paketleme, sağlayıcı bağlantısı ve `build.py` dosya listesi bu entegrasyonun parçasıdır.
5. **Güvenlik.** Yönetici, CSRF, oturum yetkisi, ağ kimliği, kapsam, süre, maskeleme, denetim ve durdurma mekanizmalarını koru. V2 belgelerindeki özel ağ ifadesi ile Windows kodunun kategori kontrolleri birlikte gözden geçirilmeli. Fiziksel ağ için ayrıca açık kullanıcı onayı gerekir. Yeni sürümde denetimli Windows API ve kimlik doğrulama testleri, ana API veri tabanı testleri, istemci ayrıştırıcıları ve paket testi birlikte çalıştırılmalı.

## Öncelikli sonraki deneyler

| Sınıf | Sınanacak güvenilirlik sorusu |
|---|---|
| Tek kaynak DoS ve dağıtık yük | Tek görünür adres, NAT, meşru ani yoğunluk, karşı yönün eksikliği ve yüksek hacimde sayaç sağlığı. Hedefe göre gölge seriyi ayrı tut. |
| Port taraması | Yetkili envanter, normal servis keşfi, yanıt ve veri taşıyan oturumlar, pencere sınırları. |
| DNS | İsim kırpılması, eksik yanıt, CDN ve şifreli çözümleme. DNS anomalisi tek başına tünel veya DGA hükmü vermez. |
| C2 periyodikliği | Güncelleme ve sağlık kontrolü trafiği, zaman sapması, son bağlantı penceresi. İçerik ve niyet bilinmiyor. |
| Şüpheli aktarım | Yedekleme, bulut eşitleme, yön ve eksik akış. Hacim tek başına sızıntı kanıtı sağlamaz. |

**Gelecekteki sensörler.** ARP için açıkça yetkilendirilmiş aynı yayın alanındaki L2 sensör, VLAN, zamanlı IP–MAC bağları, DHCP kayıtları ve ağ geçidi değişiklik geçmişi gerekir. Yedeklilik ve meşru adres değişiklikleri negatif kontrol olmalı. MITM şüphesinde ağ geçidi, DNS, sertifika değişiklikleri ve doğrulanmış uç nokta telemetrisi birlikte incelenmeli. Şifreli içerik çıkarımı yapılmamalı. Yanal hareket için yetkili doğu-batı görünürlüğü, sensör saat eşlemesi, kimlik doğrulama sonuçları, uç nokta ve varlık rolü gerekir. Yerel IP başlıkları tüm ağı kapsamaz. Bu fazda L2 izni açılmadı.

**Kaynak bütçesi.** İlk tercih izlenen EVE/Zeek örnekleri, mevcut 837 olay, sabit model raporları ve anonim geçmiş defter. Küçük regresyon için tek işçi, mevcut Python ortamı, işlem başına 2 GiB RAM hedefi ve geçici checkout için 1 GiB çalışma alanı planla. Bunlar operasyonel sınır veya ölçülmüş RSS değildir. Yeni veri indirme bütçesi 0 bayt, eğitim ve GPU süresi 0. Yeni veri talebinden önce lisans, kaynak, izin, etiket kapsamı, sıkıştırılmış/açılmış boyut, ara akış tablosu, en yüksek RAM ve silme planını ayrı onaya sun.
