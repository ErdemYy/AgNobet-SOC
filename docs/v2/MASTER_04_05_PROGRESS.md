# MASTER-04 + MASTER-05 → RC4 · İlerleme

23 Aralık 2026 · Dal `integration/v2` · Başlangıç `f2760d1da0d3e833f851ce1c5e74d3137754923c` (doğrulandı)

Görev dosyası Git'e eklenmez. Son SHA burada değil, teslim mesajında yazar.

## İzinler (kullanıcının görev mesajı)

| İzin | Verilen | Fiilen yapılan |
|---|---|---|
| DOCKER | EVET | Kendi PostgreSQL'i ve 3 Redis'i, geri yükleme provası; hepsi kaldırıldı |
| IDS_OFFLINE | EVET | Suricata 8.0.8 ve Zeek 9.0.1, dosyadan, ağsız kapsayıcı |
| RESTORE | EVET | Yalnız sentetik veri, boş ve ayrı hedef |
| DATA_LOCAL | EVET | AI-01B'nin 7 geliştirme kaydının var olan çıktıları; ayrılmış üç kayıt açılmadı |
| PUBLIC_DOCS | EVET | Dört veri kümesinin resmî sayfaları okundu; indirme yok |
| RC4_LAB_NORMAL_3 | EVET, en fazla 3 başlatma | **3 / 3** |

Kapsam dışı: fiziksel yakalama, saldırı senaryosu, DETECT-02B koşuları, indirme, model eğitimi, canlı ML, push ve merge. RC3'ün 3 / 3 hakkı bitti ve buraya aktarılmaz.

## Başlangıç denetimi

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, çalışma ağacı | Beklenen; yalnız iki görev dosyası izlenmiyor |
| rc.3 ZIP `cacd03fe…93cf6c` | Eşleşti |
| RC3 görsel kabulü | `RC3_VISUAL_ACCEPTANCE=USER_ACCEPTED` (kullanıcı, 23 Aralık 2026), kabul HEAD'i `f2760d1` |
| Python | `.venv-agnobet`, 3.12.16 |
| Boş RAM ve disk | 3,3 GiB (Docker Desktop açık) ve 25,8 GiB |
| Docker | Önceden var olan: 25 kapsayıcı, 27 imaj, 24 ağ, 54 birim. Çalışan `agnobet-postgres-1` ve `agnobet-redis-1` kullanılmaz |

## Bölümler

| # | Bölüm | Durum |
|---|---|---|
| 03 | B15, dil tutarlılığı | Bitti. Paketin her sayfası iki rol ve iki dilde taranıyor (`states.py codes`); 61 ham koddan 0'a |
| 04 | B16, B9–B13 | Bitti. Tablet yüksekliği TR −%22, EN −%21 |
| 05 | Ruff, test güvencesi | Bitti |
| 06 | 13 sınıf | Bitti: `DETECTION_COVERAGE_MATRIX_RC4.md` |
| 07 | Çevrimdışı doğrulama aracı, veri | Araç hazır; bağımsız veri yok |
| 08 | B14, DETECT-02B hazırlığı | B14 çözülmedi, DETECT-02B hazır değil |
| 09 | Motorlar, geri yükleme | Bitti. Restore pytest engelli kaldı |
| 10 | Tam test | Aday kod `1963c24`; ürün kodu `5519c87`'den beri aynı |
| 11 | RC4 paketi | Üretildi: `RC4/delivery`, SHA-256 `7489fe905da9784848110a7c1c6771e96a1e35ebd82d41217639d0c1227cc3b0`; ekran denetimleri geçti |
| 12 | Normal loopback | Bitti: 2 tamamlandı, 1 arayüzden iptal. **3 / 3** kullanıldı, hak kalmadı |
| 13 | Teslim | Bitti; görsel kabul kullanıcıda |

## Devam edecek kişi için

- Ürün kodu değişirse paket ve etkilenen testler yenilenir; loopback hakkı yeni pakete aktarılmaz.
- Loopback hakkı bitti; yeni koşu yeni izin ister.

## Loopback defteri

Her satır başlatmadan hemen önce yazıldı.

| Sıra | Oturum | Saat |
|---|---|---|
| 1 / 3 | A | 2026-12-23T16:42:08+0300 |
| 2 / 3 | B | 2026-12-23T16:43:46+0300 |
| 3 / 3 | B | 2026-12-23T16:44:29+0300 |
