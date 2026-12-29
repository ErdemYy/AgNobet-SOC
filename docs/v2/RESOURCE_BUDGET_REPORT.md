# Kaynak Bütçesi Raporu · DETECT-02A

21 Aralık 2026. Ölçüm salt okunurdur. `robocopy /L` yalnız listeleme kipinde çalıştırıldı; kopya yapılmadı. Hiçbir dosya silinmedi, taşınmadı ya da değiştirilmedi. Değerler MB cinsinden, yuvarlanmıştır.

## 1. Makine

| Kaynak | Değer |
|---|---|
| `C:` kullanılan / boş | 483,6 GB / **27,3 GB** (%95 dolu). DETECT-01B başında 29 GB boştu. |
| RAM | 16 GB toplam, ölçüm anında **4,4 GB** boş |
| Mantıksal işlemci | 16 |

## 2. Kategoriler

| Kategori | Konum | Boyut |
|---|---|---:|
| **Veri setleri** | `%LOCALAPPDATA%\AgNobet\professional-soc-live`, 112 dosya (`.pcap`, `.deflate`, `.bz2`, `.binetflow`, `.csv`) | 9.087 MB |
| — CTU-13 pilot | `ctu13-extended-pilot-20261207` | 5.524 MB |
| — CSE-CIC-IDS2018 ve CTU Paket A/B/C | `abc-botnet-ddos-20261207` | 3.570 MB |
| — CICIDS2017 ve DistriNet | `cicids2017-*` | 1.087 MB |
| **Model artefaktları** | `*.model.txt` ve benzeri, 7 dosya | 2 MB |
| **Eski ürün paketleri** | `Documents\AgNobet-kits` (v1.3–v1.6, INTEG-01/02, LIVE-02, phase4k, …) | 8.725 MB |
| | `professional-soc-live\windows-*` teslim ve aday klasörleri (10 klasör) | yaklaşık 9.100 MB |
| | `%LOCALAPPDATA%\AgNobet\agnobet-winrc-20261204-*` | 1.405 MB |
| **Eski faz ve QA çalışma dizinleri** | `%LOCALAPPDATA%\AgNobet\v1-*` | yaklaşık 8.970 MB |
| | `phase5c-*` | yaklaşık 8.070 MB |
| | `git-recovery-20261127-*` | 2.649 MB |
| | `zeek-wsl`, `professor-demo-*`, `low-memory-lab`, `suricata-*` | yaklaşık 1.680 MB |
| **Geçici test dosyaları** | `%LOCALAPPDATA%\Temp` (pytest, oturum karalama alanları dahil, tamamı) | 2.308 MB |
| **Build çıktıları** | `apps\web\.next`: `AgNobet` 562, `INTEG-01` 91; `dist` 4 | 657 MB |
| **Python önbellek ve ortamları** | `uv` önbelleği 4.854; `.venv` ortamları: `AgNobet` 377, `INTEG-01` 375, `SOC-Codex` 958; `pip` 0 | 6.564 MB |
| **Node önbellek ve bağımlılıkları** | `pnpm` deposu 2.492; `npm-cache` 1.885; `ms-playwright` 1.557; `node_modules`: `AgNobet` 536, `INTEG-01` 534 | 7.004 MB |
| **Git çalışma alanları** | `Documents\AgNobet` 8.976 (`.claude\worktrees` 1.145 ve `.git` 110 dahil); `AgNobet-INTEG-01` 2.423; `AgNobet-SOC-Codex` 1.128 | 12.527 MB |
| **Docker** | `%LOCALAPPDATA%\Docker\wsl` (VHDX, bütün projelerle ortak) | 40.307 MB |

Notlar:
- Çalışma alanı toplamları kendi `node_modules`, `.venv` ve `.next` dizinlerini de içerir. Satırlar toplanmamalıdır.
- `Documents` altındaki diğer projeler (AFET360 ve diğerleri) kullanıcıya aittir. Ölçülmedi ve değerlendirilmedi.

## 3. Yer açma adayları (silme yapılmadı, onay gerekir)

Aşağıdakiler yalnız **aday** olarak listelenmiştir. Her biri için kullanıcı onayı gerekir. Silmeden önce içerik yeniden doğrulanmalıdır.

| Aday | Yaklaşık kazanç | Risk |
|---|---:|---|
| `AgNobet-kits` içindeki eski sürüm paketleri (v1.3, v1.4, v1.5) | 2,4 GB | Eski sürüme dönüş imkânı kaybolur. v1.6.0 ve INTEG/LIVE paketleri korunmalı. |
| `professional-soc-live\windows-delivery-phase2*` ve eski aday klasörleri | 5–7 GB | Geçmiş kabul kanıtına bağlı olabilir. Önce kanıt belgelerinden referans taraması yapılmalı. |
| `%LOCALAPPDATA%\AgNobet\v1-phase4*`, `phase5c-r5…r7` | yaklaşık 16 GB | Faz kanıtı içerebilir. Önce referans taraması gerekir. |
| `uv`, `npm-cache` önbellekleri | 6,7 GB | Düşük. Yeniden indirilebilir, ama ağ ve süre maliyeti var. |
| `Documents\AgNobet\apps\web\.next` | 0,56 GB | Düşük. Yeniden build edilebilir. |

## 4. Laboratuvar bütçesi

### 4.1 Çevrimdışı doğrulama (bu aşama, onay gerektirmez)

| Kaynak | Bütçe | Ölçülen |
|---|---|---|
| CPU | 1 çekirdek | `cic2018_eval` tek çekirdek; `offline_fixtures` saniyeler |
| RAM | ≤ 256 MB | 18–64 MB çalışma kümesi |
| Disk | Ek alan yok. Kayıtlar akış hâlinde okunur, kanıt JSON < 1 MB. | `part_1` (18,3 GB) diske açılmadı |

### 4.2 İzole laboratuvar koşusu (DETECT-02B, onay bekliyor)

Mevcut güvenlik laboratuvarı denetleyicisinin (`deploy/security-lab/controller.py`) kendi ön koşulları:

| Koşul | Eşik | Bugün |
|---|---|---|
| Ana makinede kararlı boş RAM | ≥ 6 GiB | **4,4 GB — karşılanmıyor** |
| Docker ve WSL | ≥ 4 CPU, ≥ 3 GiB bellek, WSL'de ≥ 3 GiB boş | Ölçülmedi. Docker çalıştırılmadı. |
| Disk payı (ana makine ve Docker diski) | ≥ 2 GiB | Ana makine 27,3 GB ✓. Docker diski ölçülmedi. |

Loopback Attack Lab için tahmini kayıt hacmi:

- snaplen 128 B, kayıt başına yaklaşık 144 B.
- Senaryo başına en çok 25 sn, 8.000 pps → yaklaşık 29 MB.
- Sınıf başına ≥ 30 saldırı ve ≥ 30 negatif birim, iki oturum.
- 5 hacim sınıfıyla toplam **≤ 5 GB** (yarı pay dahil).

**Önerilen asgari bütçe:**

- RAM: 6 GiB boş
- disk: 10 GB boş (kayıt, kanıt ve %100 pay)
- CPU: 4 çekirdek
- koşu başına 2 saatlik zaman penceresi

RAM koşulu bugün karşılanmıyor. Laboratuvardan önce açık uygulamaların kapatılması ya da RAM baskısının giderilmesi gerekir.
