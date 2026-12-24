# Kaynak Denetimi ve Temizlik Planı

22 Aralık 2026 · Salt okunur denetim. Denetim sırasında hiçbir dosya silinmedi. 1. ve 2. adım sonradan onayla uygulandı (RESOURCE-01); `stage-01` hariç tutuldu.

**Sonuç:** A ve B sınıfı birlikte 27,4 GiB kazandırır. Boş alan 16,6 GiB'dan yaklaşık 44 GiB'a çıkar; eski paketlere (C) dokunmak gerekmez.

**182 adayın tamamı:** [cleanup-candidates.csv](../evidence/ui-02b1-r/cleanup-candidates.csv). Tam yol, boyut, tarih, görev, kullanım, belge referansı, yeniden üretilebilirlik, risk ve kazanç orada.

## RESOURCE-01 · Uygulanan temizlik

22 Aralık 2026, kullanıcı onayıyla. Aşağıdaki plan metni silmeden önceki durumu anlatır.

| Grup | Silinen | Boyut |
|---|---:|---:|
| Deneme paketleri | 8 / 8 | 5,6 GiB |
| Tip denetimi önbelleği | 3 / 3 | 0,1 GiB |
| `stage` klasörleri | 37 / 37 | 10,6 GiB |

- Boş alan silme sırasında 16,4 GiB'dan 33,0 GiB'a çıktı (**+16,6 GiB**). Atlanan veya yarım kalan öğe yok.
- Her `stage` klasörü silinmeden hemen önce arşiviyle dosya dosya (boyut ve CRC-32) karşılaştırıldı; arşivlerin tamamı açılarak denetlendi. Bağlantı bulunmadı.
- **Korundu:** arşivi olmayan `stage-01`, 37 teslim ve aday arşivi, listedeki diğer 134 aday, veri setleri, modeller, profiller, kanıtlar, Docker.
- Silinen yollar ve korunan arşiv özetleri: [resource-01-deleted.csv](../evidence/ui-02b1-r/resource-01-deleted.csv).
- Kalan adımlar (3, 4 ve C sınıfı) onaylanmadı.

## Durum

`C:` 476 GiB. Boş alan denetimin başında 12,8 GiB, sonunda 16,6 GiB ölçüldü. Aradaki artışın nedenini bilmiyorum; ben bir şey silmedim. Hesaplar 16,6 GiB'a göredir, başlangıç değerine dönülürse sonuç yaklaşık 40 GiB olur.

## Nasıl ölçüldü

- **Kazanç, görünen boyuttan ayrı.** Başka yerde sabit bağlantısı (hard link) olan dosya silinince yer açılmaz; kazanca yazılmadı. Örneğin `v1-phase4e` 2.090 MiB görünür, 422 MiB kazandırır.
- **Çift sayım yok.** Hiçbir aday başka bir adayın içinde değil; bu otomatik denetlendi.
- **Kullanım.** Hiçbir aday, o anda çalışan süreçlerin yolunda veya komutunda geçmiyor. Açık dosya tutamaçları ayrıca denetlenmedi.
- **Tarih.** Klasörün bu diskte oluşma tarihi.

## Sınıflar

| Sınıf | İçerik | Aday | Kazanç |
|---|---|---:|---:|
| **A** Düşük riskli geçici | Deneme paketlerim (8), tip denetimi önbelleği (3) | 11 | **5,8 GiB** |
| **B** Yeniden oluşturulabilir | Aşağıda | 120 | **21,6 GiB** |
| **C** Eski paket ve tarihsel çıktı | Aşağıda | 51 | 17,2 GiB |
| **D** Korunacak | Aşağıda | — | 0 |

### A · Geçici

`%LOCALAPPDATA%\Temp\claude\s\221855430163\scratchpad\` altında `kit-first` … `kit-fifth`, `trial`, `trial1`, `trial2`. UI-02A ve UI-02B.1 sırasında ürettiğim ara paketler. Son paket `AgNobet-kits\UI-02B1` altında ayrı duruyor; bunlar kanıt değil.

### B · Yeniden oluşturulabilir

| Grup | Aday | Kazanç | Nasıl geri gelir |
|---|---:|---:|---|
| `AgNobet-kits\*\stage` | 20 | 6,0 GiB | Yanındaki teslim arşivinden |
| `professional-soc-live` içindeki `stage` klasörleri | 18 | 4,8 GiB | Teslim veya aday arşivinden |
| `apps\web\.next*` (üç çalışma dizini) | 80 | 7,4 GiB | İlgili commit'ten yeniden derlenir |
| `phase5c-r5`, `phase5c-r6` içindeki `trivy-cache` | 2 | 3,4 GiB | Tarama aracı yeniden indirir; internet ister |

- **`stage` klasörleri doğrulandı:** 37 klasörün her dosyası arşivdekiyle içerik özeti (CRC-32) düzeyinde aynı. Tek istisna `stage-01`: yarım kalmış bir deneme, arşivi yok (66 MiB).
- **`.next` klasörleri:** UI-02B.1 paketine en yakın son iki derleme aday listesine alınmadı. Bazı eski derleme numaraları raporlarda geçiyor; raporlar okunur kalır ama o derleme elde olmaz. `AgNobet\apps\web\.next` silinirse ana çalışma dizini ilk kullanımda yeniden derlenmeli.

### C · Eski paketler ve tarihsel çıktılar

| Grup | Aday | Kazanç | Kaybedilecek |
|---|---:|---:|---|
| `AgNobet-kits\*\extracted` (son üç paket hariç) | 17 | 5,1 GiB | Arşivden geri gelir; `v1.4.0` ve `v1.5.0` içinde arşivde olmayan Python önbelleği var |
| `windows-*` açılmış kopyaları | 15 | 4,2 GiB | Kabul denemelerinin yan dosyaları |
| 5 Aralık kurulum ve aday klasörleri | 10 | 1,9 GiB | O günkü aday arşivleri; bir kısmının başka kopyası yok |
| V1 faz ve QA klasörleri | 9 | 6,0 GiB | Ham çıktılar. Raporlar kalır, dayanağı kalmaz |

Hedef için gerekmiyor. Silinecekse önce dış diske yedek öneririm. Bütün teslim arşivleri (`delivery\*.zip`) bu listenin dışındadır.

### D · Kesinlikle korunacak

| Ne | Neden |
|---|---|
| `ctu13-extended-pilot-…` (5,4 GiB), `abc-botnet-ddos-…` (3,5 GiB), `cicids2017-*` verileri, `ai-research` | Ham veri ve modeller |
| `windows-claude-full-soc-20261208\extracted` ve `\replay-inputs`, `windows-full-soc-20261207\replay-inputs` | Bugünkü testler ve araştırma kodu okuyor. Silinirse testler sessizce atlanır |
| `AgNobet-kits\DETECT-03A\extracted`, `UI-02A`, `UI-02B1` | Paket derlemesi ilkini kullanıyor; diğerleri güncel adaylar |
| Bütün `delivery` arşivleri, kabul profilleri, ekran görüntüleri | Kanıt |
| `git-recovery-20261127-…` (2,6 GiB), `.git`, git çalışma ağaçları | Depo ve kurtarma kopyası |
| `ProfessionalLive`, `maintenance-keys`, `android-signing`, `zeek-wsl`, `data`, `.venv`, `node_modules` | Etkin profil, anahtar ve ortam |
| `python-3.12.10-embed-amd64.zip` | Paket derlemesi bunu istiyor |

### Başka projelerle ortak, önerilmiyor

Docker (39 GiB), `uv` (2,8 GiB, şu an kullanımda), npm (1,6 GiB), pnpm, Puppeteer ve Playwright tarayıcıları, diğer Claude oturumlarının geçici klasörleri (yaklaşık 2,3 GiB). Bunları yalnız AğNöbet kullanmıyor; Docker'a zaten dokunulmayacak.

## Önerilen sıra

| Adım | Ne silinir | Kazanç | Boş alan |
|---|---|---:|---:|
| 1 | A sınıfı | 5,8 GiB | ~22 GiB |
| 2 | B: `stage` klasörleri | 10,8 GiB | ~33 GiB |
| 3 | B: `.next*` derlemeleri | 7,4 GiB | ~41 GiB |
| 4 | B: `trivy-cache` | 3,4 GiB | ~44 GiB |

1. ve 2. adım 30 GiB hedefine yeter.

Her adımda: yalnız CSV'deki yollar; silmeden hemen önce kullanım ve arşiv özeti denetimi; her klasörden sonra boş alan kaydı; sonunda korunan paket ve profillerin özet karşılaştırması. Bağlantı (junction) izlenmez. Beklenmeyen dosya çıkarsa durulur. Silme geri alınamaz.
