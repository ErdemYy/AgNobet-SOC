# PAR-008 Windows paket doğrulaması

**Sonuç** — Windows'ta Python arka uç arşivi geçti. Tam ürün ZIP'i ve hedef bilgisayarda kurulum doğrulanmadı.

## Aynı envanter, ayrı çıktı

`deploy/professional-live/build.py` içindeki `stage_runtime(app)` hem normal `stage` hem test tarafından kullanılır. `RUNTIME_MODULES` artık `capture_quality.py` ve `runtime_contracts.py` dahil 39 modül içerir. `deploy/professor-demo/windows_budget.py` ile toplam 40 Python dosyası taşınır. Windows'ta büyük/küçük harf farkıyla çakışan adlar reddedilir. Kaynaklar ve hedefler kopyalama öncesinde kontrol edilir. Eksik dosya, sembolik kaynak bağlantısı ve mevcut hedef reddedilir. Yeni dosya yalnız `xb` ile açılır. Girdi/çıktı hatasından sonra yarım kalan geçici dizin yeniden kullanılmamalıdır.

## Tekrarlama

Depo kökünde, kilitli Python ortamıyla çalıştırın.

```powershell
.venv/Scripts/python -m pytest -q -rs research/detection/tests/test_par008.py -k "package or packaging"
```

1. `test_package_from_empty_directory` pytest geçici alanında boş `stage/app` oluşturur. Gerçek `build.archive` ile paket politikasını çalıştırır, arşiv oluşturur ve ayrı dizine açar.
2. Manifest anahtarları beklenen 40 dosyayla birebir eşleşir. Her SHA-256 değeri sahnelenen dosyadan tekrar hesaplanır. Arşivde PCAP bulunmaz.
3. Açılan `app` dizininde aynı Windows Python yorumlayıcısı `-I -S -B` ile başlatılır. Her modülün gerçek yükleme yolu açılan dosyayla karşılaştırılır. Kaynak deposundan, PYTHONPATH veya site paketlerinden eksik bağımlılık tamamlama yoktur. `Capture().quality_snapshot()` boşta döner.
4. İkinci yazma reddedilir. `test_packaging_fails_before_partial_copy` eksik modülle boş dizine hiçbir dosya yazılmadığını doğrular.

## Sınırlar

Bu kontrol içe aktarma ve paket bütünlüğünü sınar. İsteğe bağlı çalışma yollarında sonradan yüklenen tüm dış bileşenleri, gömülü Python'u, Node çalıştırıcısını, kısayolu, sürücüyü veya fiziksel yakalamayı çalıştırmaz. Bu checkout'ta `apps/web/.next/standalone` ve `data/ml/models` tam paket girdileri yoktu. Frontend derlenmedi. Geçici test ZIP'i dağıtım ürünü olarak tutulmadı. Önceki paketler korunuyor.

Tam paket kabulü için Foundation'ın onaylı standalone çıktısı, lisanslar, sabitlenmiş çalışma ortamları, izinli örnekler ve doğrulanmış model dosyalarıyla ayrı boş çıktı alanında normal paket denetimi tekrarlanmalı. Temiz hedefte açılış, oturum, durdurma ve çıkış ayrıca kontrol edilmeli. Fiziksel ağ için ayrı izin gerekir.
