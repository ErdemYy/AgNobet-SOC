# AğNöbet v1.0 — Yerel aday planı

**Hedef 28 Aralık 2026.** Yerel inceleme paketi, çevrimdışı PCAP ve loopback çalışma alanı içindir. Phase 5C BLOCKED. Production NO-GO.

## Aday kimliği ve paket

Uygulama yapılandırmasında mevcut sürüm `0.1.0`. İnceleme arşivinde taban Git commit kimliği, çalışma ağacı katmanı göstergesi, Alembic head `0012`, dört sabit OCI digest’i, kilit dosyaları ve her paket dosyasının SHA-256 değeri bulunur. Adayın benzersiz içerik kimliği manifestteki `payload_sha256` alanıdır. ZIP hash’i doğrulama komutunun çıktısında yer alır. `1.0.0` etiketleme veya dağıtım kararı final kabulünde ayrıca ele alınır.

Dağıtım biçimi Windows için kaynak ZIP ve mevcut PowerShell başlatıcıdır. Kurulumda kilitlerden Python ve Node bağımlılıkları yeniden çözülür. OCI katmanları sabit digest’ten hazırlanır. Onaylı iki deneysel modelin manifesti, metin modeli, kalibrasyon JSON’u ve değerlendirme raporu hash doğrulamasından sonra eklenir. Model eğitim verisi, kullanıcı verisi, gerçek ayarlar, çalışma oturumları, yedekler, QA görüntüleri ve volume içerikleri paket dışında kalır. Uygulamayla sürümlenen Landing görselleri kaynak varlıktır.

`python -m scripts.v1_local_release package <yeni-harici-zip>` ve `python -m scripts.v1_local_release verify <zip>` komutları kullanılabilir. Aynı kaynak baytları, imaj kimlikleri ve paketleyici sürümü iki çalıştırmada aynı sıralamayı, zaman damgalarını ve ZIP içeriğini üretir. İndirilen adayın ZIP hash’ini güvenilir teslim kaydıyla karşılaştırın. Manifest bütünlük kontrolü yapar. [Kurulum](../runbooks/V1_LOCAL_INSTALL.md) · [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

## Checkpoint planı

Önceki 87 yol ve beş mantıksal grup geçerlidir. Sıra Faz 1C performans/UTC/launcher, Faz 2A sensör, Faz 2B araştırma ML, Faz 3A Yörünge ve ortak delil köprüleri, Faz 3B ortak UX, ardından Faz 4A altyapısıdır. Fazlar arası dosyalarda kabul edilmiş ortak içerik birlikte alınır. İlk beş grubun kesin yolları, mesajları ve onay yöntemi önceki listede bulunur. [87 dosyalık izin listesi](V1_RELEASE_READINESS_CHECKLIST.md)

Faz 4A grubu için önerilen mesaj `build(v1): checkpoint local install and recovery rehearsal`. Aşağıdaki yollar, Faz 4A izin listesinin tamamıdır.

```text
docs/reports/V1_PHASE_4A_REPORT.md
docs/reports/V1_RELEASE_CANDIDATE_PLAN.md
docs/runbooks/V1_LOCAL_INSTALL.md
docs/runbooks/V1_LOCAL_RECOVERY.md
scripts/test_v1_local_release.py
scripts/v1_local_rehearsal.py
scripts/v1_local_release.py
```

Onay sonrası index’in başlangıçta boş olduğunu denetleyin. Aday yol listesi, diff, dosya hash’leri ve secret taramasını yeniden inceleyin. Ölçülmüş bütünleşik ağaçtan farklı ara commitler tercih edilirse ara derleme ve ilgili smoke testleri ayrıca çalıştırın. Kullanıcı onayı checkpoint oluşturulmadan önce gerekir.

## Final kapıları

1. Onaylı Git checkpoint ve ayrı gerçek veritabanı bakım kararı.
2. Bağımsız temiz Windows 11 makinesinde veya VM’de imaj hazırlama, R9C kurulum, yeniden açılış ve kullanıcı rehberi provası.
3. Belirli paket hash’i üzerinde tam backend/frontend/E2E regresyonu, fiziksel mobil ve manuel erişilebilirlik.
4. Aynı aday için release manifesti, kaynak ve imaj checksum teslimi, bilinen sınırlar ve yerel kabul kararı.
5. Üretim kanıt ve dağıtım kapıları ayrı değerlendirilir. [Sürüm hazırlık listesi](V1_RELEASE_READINESS_CHECKLIST.md)
