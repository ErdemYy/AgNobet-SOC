# MASTER-06 · İlerleme

23 Aralık 2026 · Dal `integration/v2` · Başlangıç `c89dd6744ebe2ae173b78b9b9a2aaebe87196ea5` (doğrulandı)

Görev dosyası Git'e eklenmez. Son SHA teslim mesajında yazar.

## İzinler (kullanıcının görev mesajı)

| İzin | Verilen | Fiilen yapılan |
|---|---|---|
| PUBLIC_DOCS | EVET | Zenodo, arXiv, Tstat kaynak ağacı, COMIDDS okundu |
| DATA_LOCAL | EVET | AI-02B ve DETECT-03A geliştirme kayıtları; ayrılmış kayıt açılmadı |
| AIT_PILOT_2 | EVET, en çok 55.000.000 bayt | **46.722.704 bayt**, dört dosya, tek deneme |
| TRAIN_LOCAL | EVET | Kök neden için 16 yineleme eğitimi; `m06-flow-1` |
| DOCKER | EVET | İki geçici kapsayıcı, durduruldu |

Kapsam dışı kaldı: fiziksel yakalama, loopback denemesi, DETECT-02B, model etkinleştirme, RC5, push, merge, temizlik.

## Başlangıç denetimi

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, çalışma ağacı | Beklenen; yalnız üç görev TXT'si izlenmiyor |
| rc.4 ZIP | `7489fe90…27cc3b0`, eşleşti |
| Mühür dosyaları | `final-1` `8413e350…`, `final-2` `aa6f6030…` (dosya özeti) |
| Python | `.venv-agnobet`, 3.12.16 |
| Boş disk | 22 GiB |
| Docker | 25 kapsayıcı, 27 imaj, 24 ağ, 54 birim. Çalışan `agnobet-postgres-1` ve `agnobet-redis-1` kullanılmaz |
| AIT verisi | Bu bilgisayarda yok, daha önce indirilmemiş |

## İndirme defteri

| Saat (UTC) | İstek | Sonuç | Dosya baytı |
|---|---|---|---:|
| 14:05 civarı | Üç Zenodo kaydının metadata'sı | 403, "unusual traffic" | 0 |
| sonra | Tek yeniden denetim, curl'ün kendi adıyla | 200 | 0 |
| 14:38–14:42 | README, label_info, russellmitchell, fox | 200, md5 eşleşti | 46.722.704 |

İlk istekler tarayıcı benzeri bir istemci adı taşıyordu. Vekil sunucu, hesap veya başka bir dolaşma yolu kullanılmadı.

## Bölümler

| # | Bölüm | Durum |
|---|---|---|
| 03 | Eski adayların eleme nedeni | Bitti (`5c4419e`) |
| 04 | AIT belgeleri ve pilot | Bitti (`2006aab`) |
| 05 | Özellik eşliği | Bitti: INCOMPATIBLE |
| 06 | Etiket, kalite, ön kayıt | Bitti (`1326f07`, eğitimden önce) |
| 07 | Eğitim | Bitti (`74c3b32`): iki aday REJECTED; bir yön eğitilmedi |
| 08 | AI-02C hazırlığı | Araç bitti (`ea7cced`, `94ecbb1`); durum NOT_READY |
| 09 | B18, B17 | Kaynakta bitti (`62acb8a`, `695414e`) |
| 10 | Son doğrulama ve teslim | Bitti; [rapor](MASTER_06_REPORT.md) |

## Devam noktası

Kod işi kalmadı. Üç kullanıcı kararı bekleniyor ([rapor](MASTER_06_REPORT.md#kullanıcı-kararları)). MASTER-07 başlatılmadı.
