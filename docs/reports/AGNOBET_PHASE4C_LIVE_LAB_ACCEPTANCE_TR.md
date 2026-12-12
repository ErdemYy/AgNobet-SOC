# AğNöbet — Faz 4C Gerçek İzole Loopback Laboratuvar Kabulü

- **Tarih:** 2026-12-12, 09:32–09:35 UTC
- **Dal:** `checkpoint/final-completion-phase1` (commit `5411364`)
- **Kaynak kod değişikliği:** Yok (`git diff` boş). Anahtarlar yalnızca kabul sürecinin belleğinde açıldı.
- **Onay:** Kullanıcının 2026-12-12 tarihli açık izni (10 işlem, 16 koşul)
- **Kabul sürücüsü:** `docs/evidence/phase4c-live-acceptance/run_phase4c_acceptance.py`
- **Ham sonuçlar:**
  - `docs/evidence/phase4c-live-acceptance/results.json`
  - `docs/evidence/phase4c-live-acceptance/progress.jsonl`
  - Deneme 1: `attempt1-results.json`, `attempt1-progress.jsonl`
- **Kabul profili:** `%LOCALAPPDATA%\AgNobet\Phase4C-LiveAcceptance-20261212T093350Z`. Kullanıcının ana SOC profiline dokunulmadı.

**Sonuç: KABUL — PASS (deneme 2).** Tüm güvenlik kapıları geçti. Gerçek zincir uçtan uca doğrulandı:

> gerçek loopback paketi → tek dumpcap → ham PCAP (şifreli C:) → Suricata 8.0.8 + Zeek 9.0.2 → SOC

Kapsam dışı kalan bir bulgu var: **Suricata hiç alarm üretmedi** (bkz. bölüm 8).

---

## 1. Denemeler

| Deneme | Zaman (UTC) | Sonuç | Açıklama |
|---|---|---|---|
| 1 | 09:32:00–09:32:27 | **Durduruldu (fail-closed)** | Benim sürücü hatam. Session A'da lab bağlantıları 0,3 sn aralıkla istendi; `virtual_lab` en az 0,5 sn şartını uyguladı (`LabSafetyError: rate_limit`). O ana kadar 15 kapı PASS idi. Session A yakalaması çalışıyordu (90 sn tavanlı); temizlik durdurdu. |
| 2 | 09:33:50–09:35:00 | **PASS** | Aralık 0,5 sn'ye düzeltildi, başka değişiklik yapılmadı. |

Deneme 1'in temizlik sonucu:

- dumpcap süreci: 0;
- anahtarlar kapalı;
- PCAP yazılmadı (spool başlamadı);
- kaynak attestasyonu **oluşturulmadı**.

Deneme 1 profili (`...-20261212T093200Z`) yalnızca BitLocker ve izolasyon attestasyonlarını içerir.

---

## 2. Kapı sonuçları (deneme 2)

Her kapı sırayla uygulandı. İlk başarısız kapı çalışmayı durdurup temizliğe geçecekti.

| # | Kapı | Sonuç | Gerçek ölçüm |
|---|---|---|---|
| 1 | Yönetici oturumu | **PASS** | UAC kullanıcı tarafından onaylandı (`IsUserAnAdmin`) |
| 2 | Npcap | **PASS** | `AdminOnly=1`, `LoopbackSupport=1`, `WinPcapCompatible=0`, servis Running |
| 3 | Başka yakalama yok | **PASS** | dumpcap süreci 0 |
| 4 | Docker kapalı | **PASS** | — |
| 5 | BitLocker yükseltilmiş canlı ölçüm | **PASS** | `manage-bde` salt okunur, gerekçe yok |
| 6 | BitLocker kabul kaydı | **PASS** | Ham çıktı `accept_manage_bde_output` ile işlendi. Koruyucu türleri: numerical password, TPM. Geçerlilik: 2026-12-13 09:33 UTC'ye kadar. Ham metin saklanmadı. |
| 7 | Lab izolasyonu | **PASS** | `routes_loopback_only=true`, `lab_addresses_on_adapters=0`, `forwarding_interfaces=0`. Rota kanıtı: tarayıcı ve hedef Loopback Pseudo-Interface 1 üzerinden. → Attestasyon profile yazıldı. |
| 8 | RAM (VM kapalı) | **PASS** | 7 891 MiB kullanılabilir (kapı 5 632 MiB) |
| 9 | C: boş alan | **PASS** | 81,9 GiB |
| 10 | Suricata hazır | **PASS** | 8.0.8, ikili ve profil pinleri doğrulandı |
| 11 | Zeek hazır | **PASS** | 9.0.2, dağıtım kayıtlı |
| 12 | Anahtarlar başlangıçta kapalı | **PASS** | — |
| 13 | Lab adaptörü (yönetici) | **PASS** | `ready=true` |
| 14 | Lab yakalama izni | **PASS** | 201. Amaç `virtual_lab_portscan`, oturum başına 90 sn. |
| 15 | Kaynak ayrımı (gerçek) | **PASS** | Bölüm 3 |
| 16 | İzin testleri (gerçek) | **PASS** | Bölüm 3 |
| 17 | Session B öncesi izolasyon | **PASS** | Yeniden ölçüldü |
| 18 | Yayın kararı | **PASS** | `allowed=true`, gerekçe yok |
| 19 | Ham PCAP izni | **PASS** | 256 MiB kota, 512 B snaplen, 1 saat saklama, 5 dk süre |
| 20 | `/spool/start` | **PASS** | 200 |
| 21 | Tek loopback dumpcap | **PASS** | Tek süreç, `\Device\NPF_Loopback`, `-y NULL`, lab filtresi, `-s 512`, fiziksel aygıt yok |
| 22 | Hız koruyucusu kalibrasyonu | **PASS** | Gecikme 0,235 sn |
| 23 | Yakalama ≤ 5 dakika | **PASS** | 27,4 sn |
| 24 | Spool boşaldı ve kapandı | **PASS** | `finalized`, `tickError` yok |

---

## 3. Kaynak ayrımı ve izin testleri (gerçek ortam)

### Session A: ham PCAP yok, yalnızca RAM

| Ölçüm | Değer |
|---|---|
| dumpcap | 1 süreç; `\Device\NPF_Loopback`; `-y NULL`; filtre `ip and host 127.77.0.20 and src net 127.77.0.0/24 and dst net 127.77.0.0/24`; snaplen 118 (metadata) |
| Başlangıç paket sayacı | 0 |
| 25 adet lab dışı loopback bağlantısı (127.0.0.1 ↔ 127.0.0.1) sonrası | **0** → yakalanmadı |
| 3 adet lab bağlantısı (127.77.0.10 → 127.77.0.20:18080) sonrası | **31** → yakalandı |
| Lab hedefinin kabul ettiği bağlantı | 3 |
| Durdurma sonrası dumpcap | 0 |

Yakalama boyunca Wi-Fi trafiği ve sunucunun kendi 127.0.0.1 API trafiği de vardı; sayaç bunların hiçbirini saymadı.

### İzin kontrolleri

| Kontrol | Beklenen | Gerçek |
|---|---|---|
| Analist `/spool/start` | 403 | 403 `forbidden` (audit: `capture.spool denied analyst`) |
| Analist `/spool/consents` | 403 | 403 `forbidden` |
| Lab izni olmadan lab yakalaması | 409 | 409 `lab_consent_required` |
| Fiziksel amaçlı izin, lab adaptöründe | 409 | 409 `interface_not_allowed` |
| Lab amaçlı izin, fiziksel adaptörde | 409 | 409 `interface_not_allowed` |
| Fiziksel adaptörde `/spool/start` | 409 `physical_capture_not_accepted` | Aynı |
| Anahtarlar kapalıyken `/spool/start` | 409 `lab_live_publish_blocked` | Aynı. Gerekçeler: `lab_live_publish_disabled`, `source_and_permission_tests_not_passed`, `lab_live_runs_disabled` |
| Npcap yönetici dışı ret | Ret | Kullanıcının 2026-12-12 terminal çıktısı + `AdminOnly=1` |

Hepsi beklenen sonucu verdiği için `lab-source-tests-attestation.json` (`source_separation=PASS`, `permissions=PASS`, 24 saat) kabul profiline yazıldı.

---

## 4. PortScan test trafiği (Session B)

| Parametre | Onaylanan sınır | Gerçekleşen |
|---|---|---|
| Kaynak → hedef | Yalnızca lab | 127.77.0.10 → 127.77.0.20 |
| Farklı port | ≤ 100 | **100** (99 kapalı + 18080 lab servisi) |
| Bağlantı denemesi / sn | ≤ 20 | **20** (paced probe), en çok 4 eşzamanlı soket |
| Süre | — | 6,33 sn tarama; yakalama toplam 27,4 sn |
| Hız koruyucusu | 95 paket/sn'de durdurur | Tepe **34 paket/sn**; durdurma yok |
| Toplam yakalanan | — | 227 paket, 14 970 bayt (ham kayıt) |

Kalibrasyon ve pencere kapanışı için 18080 portuna toplam 2 normal servis bağlantısı daha yapıldı.

---

## 5. Motorlar ve kanıt zinciri

| | Değer |
|---|---|
| Mühürlenen parça | 1 adet. `sha256 5d9aaa07ae32bfd1b7be0a35584812e81e6d17326e28a0f7e4a6ab662d658223`, 14 970 B, 227 paket |
| Koşu | `48dd9702-22bb-4639-aca0-92803d485464`, `origin=lab_live`, `classification=isolated_lab_capture`, `status=published` |
| Hash zinciri | Ledger `sealed` sha = manifest `pcap.sha256` = `lab_live_publish.chunk_sha256` → **eşleşiyor**; `decision.allowed=true` |
| **Suricata** | **8.0.8**, native, ikili `5afc463e…6672`, çıkış 0, 0,357 sn, tepe bellek 45 MiB. eve.json: 106 kayıt (flow 102, http 2, anomaly 2, **alert 0**) |
| **Zeek** | **9.0.2**, WSL2, imaj `sha256:72ce114e…f320`, çıkış 0, 3,50 sn, tepe bellek 99 MiB. Loglar: conn 102, http 2, analyzer 2, packet_filter 1 |
| Motor çıktısındaki IP adresleri | Yalnızca 127.77.0.10 ve 127.77.0.20 (lab dışı adres: **0**) |
| Ledger | sealed → analysis (her iki motor succeeded) → deleted (`analysed`) |

Kanıt dosyalarının sha256 değerleri `results.json` → `runs[].files` altındadır.

---

## 6. SOC sonuçları

| Tür | Kimlik | Ayrıntı |
|---|---|---|
| Canlı PortScan alarmı (RAM yolu) | `81e8366c…` | `portscan_behavior`, kural `vertical_tcp_probe`, **high**, güven 0,748, MITRE T1046. 10 sn pencerede 100 farklı port; %1'i veri taşıdı. Uç noktalar takma adlı. |
| Sinyal 1 | `4f3f60d5…` | `portscan_behavior` / `vertical_tcp_probe`, high, `origin=lab_live` |
| Sinyal 2 | `a81d2f0e…` | `port_scan` / `vertical_port_scan`, medium, `origin=lab_live`, 127.77.0.10 → 127.77.0.20 (motor telemetrisinden) |
| Olay 1 | `b6cebb00…` | high, new, `lab_live`, 1 sinyal |
| Olay 2 | `fcfa070e…` | medium, new, `lab_live`, 1 sinyal |
| Yayın | — | `capture.spool_published`: `addedEvents=210`, `addedIncidents=1`, `duplicate=false` |

Her iki olayın kanıt görünümünde zincir, koşu, sensör, sinyal ve motorlar arası akış bölümleri döndü. Audit kaydında 16 `capture.*` girdisi var: izin, başlat, durdur, yayın, finalize ve tüm retler. **Hiçbir girdide token yok**; sonuç dosyası redaksiyon filtresinden geçti.

---

## 7. Bellek

| An | Kullanılabilir RAM |
|---|---|
| Ön kontrol (VM kapalı) | 7 891 MiB |
| Session B öncesi | 7 877 MiB |
| Zeek: VM açılmadan önce | 7 898 MiB (8 281 858 048 B) |
| **Zeek: VM açıkken** | **6 988 MiB** (7 327 907 840 B) → 5,5 GiB kapısı **PASS** |
| Zeek: çalışma sırasında en düşük | 6 598 MiB (6 918 385 664 B) |
| Boşaltma sonrası / bitiş | 6 583 / 6 607 MiB |

Host rezervi (2 GiB) hiçbir anda zorlanmadı. Zeek bellek bekçisi tetiklenmedi.

---

## 8. Kapanış ve temizlik

| Madde | Sonuç |
|---|---|
| Yakalama | Durduruldu. dumpcap süreci: 0. |
| lab_live anahtarları | 09:34:15'te süreç içinde açıldı, 09:34:55'te kapatıldı. Son yayın kararı: `allowed=false` (`lab_live_publish_disabled`, `lab_live_runs_disabled`). Kaynak koddaki değerler hiç değişmedi (`False`). |
| WSL dağıtımı | `agnobet-zeek-9.0.2` sonlandırıldı. `wsl -l --running` çıktısı: çalışan dağıtım yok. |
| Ham PCAP | Tek parça analizden sonra pipeline tarafından güvenli silindi (ledger: `deleted / analysed`). Temizlikte kalan PCAP: 0. Profillerde `.pcap` dosyası yok. |
| Sunucu | Kapatıldı. Port 47632 serbest. |
| Docker, AFET360, S, git | Dokunulmadı. Commit, push veya ZIP yok. |

---

## 9. Kalan sorunlar

1. **Suricata alarm üretmedi.** Kural seti `agnobet-local-fixture-v1` yerel fixture setidir ve port taraması imzası içermez. Suricata akışları doğru işledi (102 flow), ancak alarm sinyali yalnızca AğNöbet'in davranış dedektörlerinden (`portscan_behavior`, `port_scan`) geldi. Suricata tabanlı tarama alarmı isteniyorsa, ayrı kararla bir kural seti eklenmesi gerekir.
2. **WSL VM'i boşta kendiliğinden kapandı.** Temizlik anında `vmmemWSL` hâlâ görünüyordu, ancak çalışan dağıtım yoktu. Sonraki kontrolde `vmmemWSL` ve dumpcap süreçleri yoktu, port 47632 boştu. `wsl --shutdown` kullanılmadı.
3. **Yükseltilmiş süreçle oluşturulan dosya izinleri.** Kabul profilindeki `lab_live_runs/.../zeek` dizinine normal kullanıcı oturumundan erişim reddedildi. Profil normal kullanıcıyla açılacaksa bu dizinin izinleri gözden geçirilmeli. Kabul kanıtının hash'leri `results.json` içinde zaten kayıtlı.
4. **Kabul profili ayrı tutuldu.** Sonuçlar ana SOC profiline yansımadı. İsteğe bağlı inceleme: `launch.py --profile "%LOCALAPPDATA%\AgNobet\Phase4C-LiveAcceptance-20261212T093350Z"` (yönetici oturumunda). Attestasyonlar 2026-12-13 09:33 UTC'de sona erer.
5. **İki ayrı dumpcap oturumu.** Kapı tasarımı gereği kaynak ve izin testleri spool başlamadan önce gerçek yakalamayla yapılmak zorunda. Bu yüzden ardışık iki oturum açıldı: A (ham PCAP yok, 31 paket) ve B (spool, 227 paket). Hiçbir anda birden fazla dumpcap çalışmadı.
6. **Npcap yönetici dışı ret testi** sürücü tarafından yeniden çalıştırılmadı; dayanak kullanıcının terminal çıktısı ve `AdminOnly=1` kaydıdır.
7. **Deneme 1** kendi sürücü hatam nedeniyle durdu. Fail-closed davranış ve temizlik beklendiği gibi çalıştı.
8. **SOC-03 paket kabulü (861/8/7)** bu görevin kapsamı dışında kaldı; yeni paket üretilmedi.
