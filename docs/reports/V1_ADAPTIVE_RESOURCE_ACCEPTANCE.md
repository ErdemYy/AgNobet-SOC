# AğNöbet v1.0 adaptif kaynak kabulü

## Profiller

**`ADAPTIVE_LOW_MEMORY_QA = VERIFIED`** · Gerçek sentetik PostgreSQL/Redis aşaması.

**`LEGACY_FULL_LAB = NOT FULLY VERIFIED`**.

| Profil | Kabul |
| --- | --- |
| `LEGACY_FULL_LAB` | **NOT FULLY VERIFIED**. İncelenen 4M controller’ında tarihsel 6 GiB başlangıç koşulu korunuyor. |
| `ADAPTIVE_LOW_MEMORY_QA` | **VERIFIED** · Sentetik PostgreSQL 17.6 dump/restore ve Redis 8.4.8 teslimiyle sınırlı gerçek QA. Motor, Golden, tam SOC ve tam 4M/4N için kaynak bütçesi ve eşdeğerlik açık. |

Yeni [adaptif politika](../../deploy/security-lab/adaptive_resource.py) üç taze örnekten ayrı Windows RAM/commit ve WSL RAM/commit bütçeleri çıkarır. Cgroup tavanları toplamı, ölçülen önceki host commit artışı ve taban dalgalanması giriş hesabına girer. WSL tabanı host kullanımı içinde hesaba katılır. Çalışma sırasında her tarafta 2 GiB RAM, 1 GiB commit ve 3 GiB disk rezervi korunur. CPU yükü ve aşama CPU bütçesi, host paging, guest PSI, swap I/O ve OOM sayaçları izlenir. Yeni kimlik denetimi aynı daemon, WSL boot ve varsayılan bridge ile devam etmeyi gerektirir. Motorlar için kendi ölçülmüş aşama verileri gereklidir.

## Gerçek aşama ölçümleri

| Ölçüm | Başlangıç aralığı | Koşu sırasında | Hesaplanan giriş alt sınırı |
| --- | ---: | ---: | ---: |
| Windows kullanılabilir RAM | 5,709–5,726 GiB | 5,378–5,710 GiB | 3,218 GiB |
| Windows commit payı | 7,467–7,490 GiB | 6,791–7,435 GiB | 2,224 GiB |
| WSL MemAvailable | 6,608–6,620 GiB | 6,433–6,598 GiB | 2,855 GiB |
| WSL commit payı | 4,045 GiB | 3,376–4,045 GiB | 1,844 GiB |
| Windows disk boşluğu | 176,083 GiB | 176,081–176,083 GiB | 3,008 GiB |
| Docker disk boşluğu | 917,191 GiB | 917,190–917,191 GiB | 3,012 GiB |

Bu alt sınırlar ölçülen aşamaya ve tabana aittir. Başlangıçta WSL VM çalışma kümesi 1,203–1,213 GiB, özel bellek 1,615–1,626 GiB idi. PostgreSQL, Redis ve taşıyıcı için toplam 864 MiB bellek, 1,50 CPU ve 152 PID tavanı uygulandı. Kaynak ve restore PostgreSQL instance’ları sırayla çalıştı. Container swap sınırı sıfırdı. [Giriş bütçesi](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/admission.json) · [Örnekler](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/samples.json)

22 çalışma örneğinde Windows CPU %5–52 arasında kaldı. WSL bellek PSI tam duraklama ortalaması, swap I/O ve OOM sayacı sıfırdı. Cgroup bellek tepeleri kaynak PostgreSQL’de 80,40 MiB, restore PostgreSQL’de 109,28 MiB, Redis’te 28,82 MiB ve taşıyıcıda 34,40 MiB idi. Sahiplik ve süre sınırlı süreçler doğrulandı. Lease süresini tüketme ve harici süreç kaybı ayrı test edilmedi. Boot/bridge kontrolü son salt okunur admission’da ve hedefli birim testlerinde doğrulandı. [Cgroup tepeleri](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/result.json) · [Runtime kimliği ve giriş](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/final-epoch-admission.json)

PostgreSQL’in veri tmpfs’i 256 MiB ve 8.192 inode, scratch 8 MiB ve 512 inode ile çalıştı. Scratch’te hem bayt hem inode tavanında çekirdek yazmayı reddetti. Redis veri tmpfs’i 96 MiB ve 2.048 inode olarak kernel mount tablosundan doğrulandı. Bu geçici sığ veri düzeni, motorların ext4/XFS proje/dedicated kota şartını karşılamaz. Docker backing mount’ta `noquota` gözlendi. Mevcut paylaşılan diskte değişiklik yapılmadı. Aynı makinede değerlendirilebilecek seçenek ayrı kota uygulayan bir Linux çıktı alanıdır. Mount veya sistem ayarı değişikliği ayrı yetkiye bağlıdır. [Platform gözlemi](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/platform-readonly-final.json)

| Senaryo | Adaptif sonuç | Tam lab eşdeğerliği |
| --- | --- | --- |
| Sentetik 0012 mantıksal backup ve bağımsız restore | PASS | G4’ün izole mantıksal kurtarma alt kabulü. |
| Restore sonrasında gerçek Redis teslimi | PASS | Tek stream’lik aynı/çelişkili teslim. Tarihsel AOF restore kanıtı 4T’de. |
| Ardışık Suricata ve Zeek, Golden, paralel karşılaştırma | BLOCKED | Motor hard kota ve attester kanıtı eksik. |
| Tam SOC, 4M ve 4N | BLOCKED | Motor zinciri, legacy lab kabulleri ve 4N kapsam onayı açık. |

Kaynak bütçesi ve basınç regresyonları [test kaydında](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/adaptive-tests.log).
