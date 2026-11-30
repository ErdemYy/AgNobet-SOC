# AğNöbet v1.0 — Windows yerel kurulum ve prova

İnceleme adayının ürün kimliği `1.0.0-rc.2`, Python API paket kimliği `1.0.0rc2` ve arşiv kapsamı `rc-review`. Hazırlık ve prova komutlarını doğrulanan arşivden çalıştırın.

## Hazırlık

Windows 11 ve Docker Desktop Linux amd64 hedeflenir. Proje Python 3.12+, uv 0.12+, Node 24+ ve pnpm 12.6.0 ister. Docker Desktop yerel bağlamını seçin. Çevrimdışı uygulama trafiği için API, web ve bağımlılıklar loopback’e bağlanır. İlk bağımlılık çözümü, sabit imaj hazırlığı ve Next yazı tipi derlemesi ağ erişimi gerektirebilir.

Paketin SHA-256 değerini teslim kaydından karşılaştırın. ZIP’i ayrı bir dizinde açıp kaynak kökünde iç manifesti ve dosya hash’lerini doğrulayın.

```powershell
Get-FileHash C:/QA/Agnobet-1.0.0-rc.2-rc-review.zip -Algorithm SHA256
python -m scripts.v1_local_release verify C:/QA/Agnobet-1.0.0-rc.2-rc-review.zip
```

```powershell
python -m scripts.v1_local_release preflight
uv sync --locked --all-packages
pnpm install --frozen-lockfile
uv run --locked python -m scripts.v1_local_acceptance --prepare-images --preflight
```

Preflight yerel Docker bağlamı, araç sürümleri, sabit imajlar, güvenli ayar dosyaları, model hash’leri, yerel şema ve 3000/8000 durumunu JSON olarak raporlar. Temiz profilde henüz canlı servis bulunmadığından portlar boş ve yerel runtime eksik görünebilir. İnceleme için yukarıdaki son komut eksik sabit imajları hazırlar.

## Aynı Windows hostunda izole kurulum provası

Özel bir dizinde daha önce kullanılmamış bir sonuç yolu seçin. `--browser` Windows’ta Microsoft Edge ve kilitli Playwright paketini kullanır.

```powershell
uv run --locked python -m scripts.v1_local_rehearsal --prepare-images --browser --result "C:/QA/agnobet-fresh.json"
```

Komut benzersiz Compose adı, ayrı volume’ler, dinamik loopback portları ve sentetik hesaplar kullanır. Temiz şemayı kurar, kaynak ağaçtan üretim web derlemesi alır, sabit PCAP kabulünü, API/BFF readiness’i, yeniden başlatmayı, üç ayrı restore hedefini ve kaynak temizliğini çalıştırır. Sonuçta sayaçlar ve hash’ler kalır. Test ortamı komut sonunda kapanır. Tek başına motor ve PCAP kabulü için `uv run --locked python -m scripts.v1_local_acceptance --prepare-images` kullanılabilir.

Kabul PCAP’ı çevrimdışı ve sentetiktir. Gösterge ve kanıt sayfalarındaki köken etiketlerini koruyun. ML modelleri deneysel araştırma kapsamındadır.

İzole mTLS deneyi için yeni laboratuvar CA ve uç sertifikaları oluşturun. Eski sentetik sertifikalar gerekli X.509 anahtar kimliği uzantılarını içermiyorsa OpenSSL katı doğrulaması bağlantıyı reddeder.

## Kalıcı yerel çalışma alanı

Mevcut R9C profili olan makinede masaüstü başlatıcı, incelenmiş özel runtime.env ile PostgreSQL ve R9C Redis durumunu kontrol eder. `scripts/desktop-launcher/Launch-AgNobet.ps1 -ServicesOnly` tarayıcı açmadan servisleri başlatır. İkinci çalıştırmada mevcut doğrulanmış servisleri kullanır. Tarayıcı sekmesini kapatmak servisleri durdurmaz. [Başlatıcı yolları](../../scripts/desktop-launcher/README.md) · [R9C profili](../reports/PHASE_5C_R9C_REPORT.md)

Kalıcı boş kurulum, birbirinden ayrı çalışma alanı secret’ları ve R9C credential/data volume’leri ister. PostgreSQL’i sürümlü Compose dosyasından yalnız `postgres` servisi olarak kurun. Yetkili yeni R9C profilinde veri ve credential volume’leri oluşturulduktan sonra Redis-only Compose dosyasından başlatın. Güvenli Redis şablonu, ACL dosyası, ayrı API/worker kullanıcıları ve sağlık hesabı için R9C sözleşmesini kullanın. Uygulama başlangıcından önce `.env.example` alanlarını private runtime dosyasına doldurun. Boş **yeni** PostgreSQL’de `uv run --locked alembic -c apps/api/alembic.ini upgrade head` ve etkileşimli `uv run --locked agnobet-admin bootstrap --username <yerel-ad>` çalıştırın. Var olan `0011` veritabanı için ayrı bakım kararı gerekir. [R9C Compose ile başlangıç](../../docker-compose.redis-secure.yml) · [Kurtarma](V1_LOCAL_RECOVERY.md)

Yeni ve izole RC2 Redis profili için `AGNOBET_REDIS_SECURE_IMAGE` değeri `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`. Var olan veri volume’ünün sürüm geçişi ayrı bakım onayı gerektirir.

## Tanılama

| Durum | İşlem |
| --- | --- |
| Araç eksik / sürüm uyuşmuyor | JSON’daki araç ve proje minimumunu karşılaştırın. pnpm sürümü `package.json` ile eşleşmeli. |
| Docker hazır değil | Docker Desktop ve Linux konteyner modunu kontrol edin. Yerel bağlamı kullanın. |
| Port dolu | 3000/8000’de dinleyicinin hangi uygulamaya ait olduğunu doğrulayın. |
| İmaj eksik / digest uyuşmaz | Sabit imaj preflight’ını çalıştırın ve envanteri karşılaştırın. |
| PostgreSQL / Redis hazır değil | `/health/ready` DB ve Redis durumlarını ayırır. R9C config ve sağlık hesabı kurulumu için başlatıcı tanılamasını kullanın. |
| Şema bekliyor | `0011` → `0012` için izole prova ve ayrı gerçek bakım onayı. |
| Model artefaktı eksik / bozuk | Onaylı model dosyalarının hash’ini manifestle karşılaştırın. Doğrulama geçene kadar araştırma kaydı yüklenmemeli. |
| Uygulama hazır | API `http://127.0.0.1:8000/health/ready`, BFF `http://127.0.0.1:3000/health/ready`. |
