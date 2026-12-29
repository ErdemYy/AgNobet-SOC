# Faz 1 Kısa Yeniden Test Planı · Yalnız Normal Trafik

22 Aralık 2026 · **T1–T3 onaylandı ve uygulandı: PASS** ([rapor](LAB_PHASE1_RETEST_REPORT.md)). Önceki Faz 1 izinleri bu test için geçerli değil.

**Amaç:** [PHASE1-FIX](LAB_PHASE1_FIX_REPORT.md) düzeltmelerini gerçek loopback yakalamasıyla doğrulamak: açık kalan ölçüt 1.4, durdurma ve arayüz metni. Tespit başarısı ölçülmez.

## Kapsam

- `Agnobet-PHASE1-FIX-Windows.zip` (`04ecaad4…`), yeni profil `AgNobet-kits\PHASE1-FIX\retest-profile`.
- Yalnız `normal`; yalnız `127.77.0.0/24` ve Npcap loopback.
- En çok 3 koşu, yaklaşık 3 dakika.
- Saldırı senaryosu, fiziksel yakalama, Docker, model ve ayar değişikliği yok.

## Ön koşullar

Paket özeti doğru, boş RAM ≥ 6 GiB, boş disk ≥ 10 GiB, yalıtım geçerli, fiziksel yakalama kapalı, başka giriş yok. Yalnız ürün yönetici yetkisiyle çalışmalı; test sürücüsü ve tarayıcı normal yetkiyle.

## Adımlar

1. **Oturum A:** `["normal"]`. Tamamlanır, uygulama kapatılır.
2. **Oturum B:** uygulama yeniden başlatılır, `["normal", "normal", "normal"]`.
3. B'nin ikinci koşusunda, trafik başladıktan yaklaşık 6 sn sonra arayüzden **Durdur**. Üçüncü koşu başlamamalı.
4. Kayıtlar taslak 4 özetiyle çevrimdışı okunur. Zincir başları kanıt dosyasına yazılır.

## Geçme ölçütleri (hepsi)

| # | Ölçüt |
|---|---|
| R1 | Kayıtlar: 2 `completed`, 1 `cancelled`. Başlamayan koşunun kaydı yok. İki zincir geçerli. |
| R2 | Her referans ve arşiv kaydında özet `35ed8e48…`, kimlik `…/draft-4`, `sealed = false` |
| R3 | `adapt_archive(..., preregistration=<taslak 4>)`: 2 kabul, 1 ret (`run_cancelled`), 2 süreç oturumu, `NOT_EVALUABLE`. Ön kayıt gerekçeli ret yok. |
| R4 | İptal edilen koşuda `startedAfterStop` boş, `fileTransfer` hiçbir listede yok, `uploadBytes` yok ve `sinkBytes = 0` |
| R5 | Tamamlanan koşularda 20 web isteği, 10 DNS sorgusu, 200.000 bayt |
| R6 | Arayüzde "Normal test trafiği oluşturuluyor" görünür |
| R7 | Yalnız `NPF_Loopback` yakalaması, temiz kapanış, ProfessionalLive ve önceki kayıtlar değişmemiş |
| R8 | Boş RAM ≥ 2 GiB + 96 MiB, disk tüketimi < 10 MiB, saat farkı ≤ 50 ms |

Beklenmeyen alarm bulgu olarak raporlanır; eşik değişmez. Yalıtım, bütçe, ön kayıt ya da kayıt hatasında koşu durur ve hiçbir şey silinmez.

## İstenen izinler

- [x] **T1.** PHASE1-FIX adayıyla en çok 3 `normal` koşusu ve bunların Npcap loopback yakalaması.
- [x] **T2.** Yeni `retest-profile` klasörüne kayıt yazılması.
- [x] **T3.** Test boyunca aynı hesapla başka giriş yapılmaması; gerekirse RAM'i kullanıcının açması.

Bu izinler mührü (O3-M), saldırı senaryolarını ve Faz 2'yi kapsamaz.
