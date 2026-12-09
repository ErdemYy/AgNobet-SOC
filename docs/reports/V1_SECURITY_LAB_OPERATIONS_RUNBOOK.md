# AğNöbet v1.0 — İzole laboratuvar işletim kılavuzu

**1 Aralık 2026** · Başlatma kapısı **BLOCKED**. Son koşumdan [kabul matrisi](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md) ve [ölçüm kaydı](../../deploy/security-lab/acceptance-20261201.json) alınabilir.

## Önkoşullar ve preflight

Windows üzerinde repo kökünden çalıştırın. `desktop-linux` bağlamı ve yerel Docker Desktop Linux named pipe’ı, beklenen Git HEAD, izole `agnobet-security-lab` kaynakları, sabitlenmiş yerel imajlar ve 4L kaynak rezervi sağlanır. Docker veya Compose ortam ayarlarıyla başka projeyi seçmeyin. Controller `.env` yerine `compose.env` kullanır. Hiçbir lab bileşeni host portu yayımlamaz. [Compose](../../deploy/security-lab/compose.yml) · [Controller](../../deploy/security-lab/controller.py)

```powershell
python -B deploy/security-lab/controller.py validate-config
python -B deploy/security-lab/test_policy.py
python -B deploy/security-lab/controller.py preflight
```

`LAB_START_ALLOWED = FALSE` veya sıfır dışı çıkışta durun. 6 GiB boş host RAM’in üç örnekte sağlanması, host CPU yükünün örneklerde en çok %75 olması, en az dört mantıksal CPU, Docker/WSL için en az 3 GiB ve en az 2 GiB host/Docker disk payı kontrol edilir. Mevcut servisleri kapatmadan başka kaynak penceresi beklenir. İmaj eksikse ayrı hazırlık ve digest incelemesi gerekir. Preflight otomatik pull, Docker Desktop/WSL limit değişikliği, port açma veya canlı proje işlemi yapmaz.

## Aşamalı başlatma ve çalışma zamanı kontrolü

Aşağıdaki adımlar kapasite kapısı açıldığında kullanılmak üzere hazırlanmıştır. Başlatma mevcut ürün veritabanı, modeller, API/UI, DNS, capture veya motor analizi çalıştırmaz. `postgres` → bir defa `migrate` → `redis` → `target` → pasif `client` sırası uygulanır. Dört çalışan container tepe sınırıdır. `migrate`, lab schema `0012` işlemini yapar. Aşama aralarında kapasite, izinli container/volume/ağ üyeliği, imaj/command, güvenlik ve kaynak limitleri denetlenir. Son sağlık isteği yalnız lab hedefinin `/health` yoluna gider.

```powershell
python -B deploy/security-lab/controller.py start
python -B deploy/security-lab/controller.py status
python -B deploy/security-lab/controller.py verify-isolation
python -B deploy/security-lab/controller.py verify-data-separation
python -B deploy/security-lab/controller.py verify-resource-limits
```

`status` yokluğu, `verify-*` komutları runtime kanıtı yokken engeli raporlar. İzolasyon kontrolü host portu, dış ağ üyeliği ve IPv4 varsayılan rotanın bulunmamasını Docker metadata ve container route tablosundan doğrular. İnternet/kampüs hedeflerine probe yapılmaz. Veri ayrımında lab runtime’ın PostgreSQL kimliği/revizyonu ile Redis `NOAUTH`, sağlık `PONG` ve yetkisiz `GET` reddi denetlenir. Loglara credential veya URL alınmaz. [Controller](../../deploy/security-lab/controller.py)

## Duruş, geri dönüş ve saklama

```powershell
python -B deploy/security-lab/controller.py stop
python -B deploy/security-lab/controller.py status
```

`stop`, proje ve sahiplik etiketlerini ve izinli servis adlarını doğrulayıp yalnız çalışan lab ID’lerini durdurur. Volume, ağ, bağımsız secret dosyaları ve kanıt saklanır. Aşamadaki hata kontrollü duruşu tetikler. Sahiplik belirsizse araç durur ve operatör Docker metadata’sını salt okunur incelemelidir. Bir defalık migration başarısızsa lab volume’ünü koruyun, kısmi durum kanıtını inceleyin ve ancak doğrulanmış dönüş planıyla yeni bir koşum açın. Yeni parolalarla eski volume’ü yeniden başlatmayın. Yıkıcı temizlik ayrı onay ve gerçek sahiplik kontrolü gerektirir.

Genel `docker system prune`, `docker volume prune`, `docker network prune`, canlı `agnobet` için `down`, volume silme, canlı migration, Redis ayarı değiştirme, public bind, canlı veri kopyası, trafik senaryosu veya gerçek arayüz dinleme Phase 4M kapsamı dışındadır. Offline analiz varsa motorların yalnız yerel imaj ve ağsız mevcut ürün çalıştırıcısı ile ayrı onaylı koşum gerektirdiği kaydedilir. [Uygulama raporu](V1_PHASE_4M_SECURITY_LAB_IMPLEMENTATION.md)
