# UI-02B.1 Test Raporu

22 Aralık 2026 · Windows 11, yerel makine · Uygulama kodu `bde3fab`

| Kontrol | Sonuç |
|---|---|
| TypeScript, ESLint (sıfır uyarı) | Geçti |
| Vitest | 61 dosya, 835 geçti |
| Standart ve Windows üretim derlemesi | Geçti |
| Playwright E2E, son kod | 187/187 (aşağıda) |
| Ana API pytest (`apps/api`) | 268 geçti, **1 engellendi** (aşağıda) |
| Windows arka ucu | 882 geçti, 19 atlandı |
| Araştırma ve sözleşmeler | 394 geçti |
| Kontrast | 32 renk çifti geçti |
| Yerleşim denetimi | 89 görüntüde taşma ve küçük hedef 0; kesilme 0, ama denetim eksikti ([düzeltme](UI_02B1_RESPONSIVE_REPORT.md)) |
| Mühür `final-2` | `dec47a54…df4a9`, sorun yok |
| `live_ids.py` | `9ff185a6…`, değişmedi |

Arka uç ve araştırma testleri bu görevin ilk paketinden sonra koştu. Sonrasında yalnız arayüz dosyaları değişti.

E2E beş kez tam koştu. Üçüncü koşuda 4 test düştü: İngilizce menü düzeltmesi "Network Monitoring" adını iki satıra bölmüştü. İlk onarım testleri geçti ama görüntüde adın sonu "…" ile kesiliyordu; yerleşim denetimi yan menüye bakmıyordu. Denetim yan menüyü de kapsayacak biçimde genişletildi ve dar masaüstünde kesilen kullanıcı adını da buldu. İkisi düzeltildi; paket, görüntüler ve testler son kodla yenilendi.

## Engellenen ve kapsam dışı testler

- `test_encrypted_synthetic_database_and_evidence_restore` Docker başlatmak istiyor; deponun koruması engelliyor. Koruma aşılmadı. Durum UI-02A ile aynı.
- Yanlışlıkla **bütün servislerin** testleri de bir kez koştu: 957 geçti, 13 başarısız, 20 hata. Biri yukarıdaki test. Kalanların nedeni, izole Redis hesabının yalnız API'ye yetecek kadar yetkili olması ve gerçek motor korumasıdır. Yetki genişletilmedi. Bu servislerde kod değişmedi; bu koşu onlar için **kanıt sayılmaz**.

## Trafik grafiği denemeleri

| Koşul | Sonuç |
|---|---|
| Beş saniyelik oturum | Eksen 120 saniye; öncesi boş |
| Eksik saniyeler | Çizgi kopuyor, not çıkıyor, sıfır eklenmiyor |
| Ağ susunca | Sağ kenar sunucu saatine göre ilerliyor |
| Eski veri | Pencereden çıkan kayıt gösterilmiyor; bayat örnekte grafik boşalıyor |
| 200 saniyelik oturum | Son 120 saniye |
| UTC ve yerel saat | Aynı an 11:03:01 UTC ve 14:03:01 İstanbul |
| Bağlantı kaybı ve oturum sonu | Grafik kalkıyor, son okuma saati veya oturum özeti kalıyor |

API saniyelik boşluğun nedenini ve gelen/giden ayrımını vermiyor; grafik de göstermiyor.

## Windows paketi

| Denetim | Sonuç |
|---|---|
| Manifest: 3.490 dosya, açılmış klasör ve arşiv | Uyuşmazlık 0 |
| Yönetici ve analist girişi, REST, SSE | Geçti; analist yönetim isteklerinde 403 |
| Yetki ayrımı | Test sürücüsü, tarayıcı ve web sunucusu standart yetkide |
| Bildirilen mühür | `final-2`, mühürlü |
| Kurgulanmış alarm zinciri | Geçti |
| Eski alarm dosyasıyla iki kez açma | Kayıtlar korundu |
| Kapanış | 204, çıkış kodu 0 |
| Sekme başına açık SSE | 1 |
| HTTP yedeği | Akış engellenince veri güncel kaldı, bildirim çıktı |
| Eski paketler (53 dosya), UI-02A arşivi ve ProfessionalLive (39 dosya) | Özetler aynı |

Paket denetimi bir kez başlamadı: ürün, birim testleriyle aynı anda çalışırken 60 saniyede açılmadı. Tek başına tekrarında ve sonraki bütün denemelerde açıldı.

## Çalıştırılmayanlar

Gerçek yakalama, laboratuvar koşusu, fiziksel ağ. Bu paketle **normal loopback kabulü yapılmadı**.

İzole servisler (PostgreSQL ve iki Redis) kaldırıldı; geliştirme veritabanlarına dokunulmadı.
