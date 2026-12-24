# RC1 Entegrasyon ve Regresyon Raporu

22 Aralık 2026 · `integration/v2` · Başlangıç HEAD `8a1b068` · Ürün kaynağı `b7b7af7` (sonrasında ürün kodu değişmedi)

**Sonuç: rc.1'in Docker bekleyen testleri koştu; ürün hatası bulunmadı.** Tek engelli test şifreli geri yükleme. Bu sonuç üretim onayı değildir.

[Test matrisi](RC1_FULL_TEST_MATRIX.md) · [Güvenlik](RC1_SECURITY_VALIDATION.md) · [Kalan riskler](RC1_REMAINING_RISKS.md) · [RC2 listesi](RC2_BACKLOG.md) · [LIVE-03 kartı](LIVE_03_ACCEPTANCE_CARD.md)

## Özet

| Paket | Geçen | Diğer |
|---|---:|---|
| Python servisleri (API, veri alma, dedektör, ilişkilendirme, istihbarat, ML, şema) | 962 | 1 engelli, 9 koşulmadı |
| Playwright E2E | 187 | 0 atlanan |
| Windows arka ucu | 894 | 19 atlandı |
| Vitest | 844 | – |
| Araştırma ve sözleşme | 394 | – |
| Betik testleri | 58 | – |

TypeScript, ESLint, kontrast ve web üretim derlemesi de geçti. Hiçbir test veya beklenti değiştirilmedi.

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| RC1 paketi `bd980fc1…1e0755` | ✓ |
| `b7b7af7` ile HEAD arasında ürün kodu farkı | Yok; yalnız bir denetim betiğinde bir satır |
| `final-2` mührü | ✓ Sorun yok |
| Docker 29.9.3 | ✓ Erişilebilir |
| Boş RAM ve disk | 4,7 GiB (Docker açıkken) ve 32 GiB |

## İzole ortam

Dört geçici konteyner ve bir ağ kuruldu; hepsi bu göreve etiketliydi.

- **PostgreSQL 17.12:** beş ayrı test veritabanı, veri bellekte.
- **Üç Redis 8.2:** API, tarayıcı ve veri alma testleri için ayrı hesaplar. Kalıcılık kapalı.
- Portlar yalnız 127.0.0.1'de; kök dosya sistemi salt okunur, Linux yetenekleri kaldırılmış.
- E2E verisi depodaki çevrimdışı örneklerden üretildi. Ağa paket gönderilmedi.

API ve tarayıcı hesapları [INTEG-02 şablonuyla](API_TEST_RECOVERY_REPORT.md) aynı. Veri alma ve dedektör testleri için üçüncü geçici hesap eklendi:

```text
user svc on #<sha256> -@all +ping +select +multi +exec ( +@stream +del +set +eval ~agnobet:test:* ) ( +xlen +xinfo|groups ~agnobet:network-events:v1 ) ( +xlen ~agnobet:network-events:dlq:v1 )
```

Geliştirme Redis'inin yetkileri değişmedi.

### İlk denemede ortam hataları

| Hata | Neden | Sonuç |
|---|---|---|
| 3 ML API testi `auth_unavailable` | ML testleri giriş de yapıyor; `svc` hesabında giriş sayaçları kapalıydı | Giriş yetkisi olan geçici hesapla 37/37 |
| `test_v2_fixture_tools` yüklenemedi | `scripts` klasörü içe aktarma yolunda değildi | Yol verilince betik testleri 58/58 |

İkisi de test kurulumundandı; ürünle ilgisi yok.

## Şifreli geri yükleme: BLOCKED

`test_encrypted_synthetic_database_and_evidence_restore` testin içinden Docker başlatmak istiyor. Depo koruması bunu onay dosyasıyla bile izin vermeyecek biçimde kapatıyor. Koruma değiştirilmedi ve aşılmadı.

**İzin verilen başka yol arandı:**

| Yol | Bulgu |
|---|---|
| `scripts/phase5b_database.py backup` | Kendi test konteynerimizde **çalıştı** |
| `scripts/phase5b_database.py restore` | **Reddedildi** (`owned_postgres_test_container_required`). Komutun zorunlu kıldığı hedef adı, kendi konteyner kuralının izin listesinde yok |
| `scripts/v1_local_rehearsal.py` | Şifreli yedek ve geri yüklemeyi uçtan uca içeriyor; dört sabit imaj yerelde mevcut. Ama gerçek Suricata ve Zeek de çalıştırıyor; bu görevin kapsamı dışında, **koşulmadı** |

| Doğrulandı | Doğrulanmadı |
|---|---|
| Gerçek `pg_dump`: 40 tablo, 1.779 satır; yedek boyunca kaynak değişmedi | `pg_restore` ile geri yükleme |
| Yedek özeti (SHA-256) bildirimiyle aynı | Geri yüklenen tabloların kaynakla eşitliği |
| AES-GCM arşivi: yanlış anahtar, bozulma, kesilme ve yol geçişi reddi (birim testleri) | Gerçek veritabanı yedeğinin şifrelenip geri açılması |
| Eksik veya değişmiş kanıt ve göç uyumsuzluğunun reddi (birim testleri) | Geri yükleme sonrası denetim kaydı ve kanıt eşitliği |

Deneme yedeği sentetik veriydi ve hemen kaldırıldı.

## RC1 regresyonu

| Alan | Sonuç | Kanıt |
|---|---|---|
| Beacon kapasitesi | ✓ | Yalnız beacon kendi tablosunu bildiriyor, sınırı aşmıyor; eksik değer uydurulmuyor |
| Bitiş nedenleri | ✓ | Yedi tür ayrı kalıyor; sunucunun her kodunun iki dilde karşılığı var |
| İlk pencere bekleniyor | ✓ | Kayıt tutma ile geçerli değerlendirme ayrı |
| Cihaz kimliği | ✓ | Vitest ve [gerçek koşu](RC1_ACCEPTANCE_REPORT.md) |
| Normal laboratuvar açıklaması | ✓ | Normal senaryo saldırı olarak sunulmuyor |
| Sürüm | ✓ | Sürüm testleri; çalışan pakette `/health/ready` `2.0.0-rc.1` |
| Tespit kararları | ✓ | Sinyaller ve eski sayaçlar kabul edilmiş iki motorla aynı |
| API sözleşmesi | ✓ | Eski API yanıtı kabul ediliyor, eksik alan doldurulmuyor |
| Eski kayıtlar | ✓ | Aşağıda |
| SSE ve HTTP yedeği | ✓ | Aşağıda |

**Eski kayıtlar:** UI-02B.1, UI-02A ve DETECT-03A kabul profillerinin **kopyaları** gerçek rc.1 paketinde açıldı. Üçünde de son koşu göründü, koşu ve referans dosyaları 4/4 değişmedi, asıl profiller aynı kaldı. Yakalama yapılmadı.

**SSE, çalışan pakette:**

- Oturum başına iki akış açıldı; üçüncü ve dördüncü 429 aldı. Bu sırada HTTP 200 verdi.
- Yer boşalınca akış hemen yeniden açıldı.
- Çıkış yapılınca açık akış 1 saniyede kapandı.
- İki görünümde de akış ve HTTP yanıtlarının üst düzey alanları aynı.

## Kaynaklar ve temizlik

| Ölçüm | Başlangıç | Test sırasında | Bitiş |
|---|---|---|---|
| Boş RAM | 4,7 GiB | En az 3,8 GiB | 6,0 GiB |
| CPU, en yüksek | – | %89 (E2E) | – |
| Boş disk | 32 GiB | En az 31,6 GiB | 32,2 GiB |
| Konteyner / ağ / birim / imaj | 25 / 24 / 54 / 27 | +4 / +1 / +1 / 0 | 25 / 24 / 54 / 27, kimlikler aynı |

Test konteynerleri en çok yaklaşık 0,3 GiB bellek kullandı. Geliştirme konteynerleri yeniden başlatılmadı. PostgreSQL imajının açtığı boş, adsız birim de sahipliği doğrulandıktan sonra kaldırıldı. `prune` kullanılmadı.

Kalan: `apps/web/.next-phase5c-e2c000000001` (80 MB, git dışı test derlemesi).

## Yapılmayanlar

Yakalama, laboratuvar koşusu, saldırı trafiği, model işi, yeni paket, git etiketi ve ürün kodu değişikliği yok. Bu görevde yeni ekran görüntüsü alınmadı.
