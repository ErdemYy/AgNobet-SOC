# Laboratuvar Yakalama Hatası Analizi · 15 Aralık 2026 (P10)

21 Aralık 2026 · DETECT-02A.2

**Sonuç:** Kök neden doğrulandı. Hata sensörde ya da Npcap'te değil. Koşu sırasında aynı yönetici hesabıyla ikinci bir oturum açıldı (`auth.login`). Bu, Attack Lab koşusunun bağlı olduğu oturumu sonlandırdı. Güvenlik koruması (`live_guard`) sonraki her yakalamayı doğru biçimde durdurdu. Güvenlik koruması gevşetilmedi. Attack Lab artık bu durumu tanıyor ve kuyruğu durduruyor.

## 1. Kaynaklar (salt okunur)

- `%LOCALAPPDATA%\AgNobet\ProfessionalLive\audit-log.json`: denetim kaydı, 101 satır.
- `%LOCALAPPDATA%\AgNobet\ProfessionalLive\attack-lab.json`: Attack Lab durum dosyası. SHA `29e059b9…a813b`, kopyası `research/validation/fixtures/attack_lab_2026-12-15_state.json`.
- Kaynak kod: `deploy/professional-live/server.py` (`start_attack_capture`, `live_guard`, giriş işleyicisi) ve `deploy/professional-live/attack_lab.py`.

Hiçbir yakalama başlatılmadı. Kayıtlar değiştirilmedi.

## 2. Zaman çizelgesi (UTC, denetim kaydından)

| Saat | Olay | Ayrıntı |
|---|---|---|
| 11:35:54.693 | `auth.login` (yönetici) | Koşuyu başlatan oturum (A) |
| 11:36:03.335 | `attack_lab.run` | 9 senaryo kuyruğa alındı |
| 11:36:22.418 | `capture.start` | `normal` |
| 11:36:44.978 | `capture.session_end` | `attack_lab_done`, 278 paket. **Başarılı** |
| 11:36:58.661 | `capture.session_end` | `session_ended`, 0 paket (`portscan` yakalaması açılırken) |
| 11:36:58.669 | `auth.login` (aynı yönetici) | Yeni oturum (B). A silindi |
| 11:36:58.678 | `capture.start` | `portscan`, A'nın jetonuyla |
| 11:37:14 → 11:38:46 | 7 × `capture.start` ve hemen ardından `session_end` / `capture.stop` | `ssh_bruteforce`, `dns_tunnel`, `beacon`, `exfil_upload`, `syn_flood`, `udp_flood`, `ddos`. Hepsi `session_ended`, 0 paket |

Attack Lab durum dosyasında aynı 8 senaryo `lab_capture_not_running` hatasıyla kayıtlı. `normal` koşusu geçerli.

## 3. Mekanizma

1. **Giriş işleyicisi** (`server.py`, `/api/v1/auth/login`): aynı kullanıcı adının önceki oturumlarını siler. Ardından `capture.stop("session_ended")` çağırır. Bu, o anda açılmakta olan `portscan` yakalamasını durdurdu.
2. **Attack Lab** kuyruğu A jetonuyla sürdü. `start_attack_capture`, yakalama başladıktan sonra `live_owner = A` yazar.
3. **`live_guard`**, her saniye `live_owner` oturumunun hâlâ var olup olmadığına bakar. A artık yok, bu yüzden her yakalamayı `session_ended` ile durdurdu.
4. **Attack Lab**'ın bekleme döngüsü yakalamayı `stopped` gördü. Senaryo `lab_capture_not_running` ile bitti, kuyruk sonraki senaryoya geçti. Bu 7 kez tekrarlandı.

`session_ended` nedeni kaynakta yalnız üç yerde üretilir: `live_guard`, giriş ve çıkış işleyicileri. 11:36:58'den sonra denetim kaydında başka giriş ya da çıkış yok. Denetim sırasında durdurma kaydı, başlatma kaydından birkaç ms sonra görünüyor. Bunun nedeni, başlatma kaydının hazır olma beklemesinden sonra yazılması.

**Bilinmeyen:** İkinci girişin nedeni. Muhtemel nedenler ikinci sekme, ikinci cihaz ya da sayfa yenilemedeki yeniden giriş. Kayıt istemciyi ayırt etmiyor.

## 4. Değerlendirme

| Konu | Bulgu |
|---|---|
| Süreç yaşam döngüsü | Yakalama süreçleri doğru başladı ve durdu. Askıda kalan süreç yok. |
| Sensör hazır olma | Sorun değil. `normal` 278 paketle bitti. Sonraki yakalamalar hazır olduktan sonra durduruldu. |
| Hata işleme | **Kusur.** Attack Lab, sahibi olmayan bir oturumla kuyruğu sürdürdü. Hatayı "yakalama çalışmıyor" olarak raporladı ama nedeni (`session_ended`) kaybetti. |
| Kontrollü kapanış | Gerileme yok. Durdurma yolları ve onay serbest bırakma doğru çalıştı. |
| Güvenlik kapısı | Doğru davrandı. Oturumu biten yönetici adına yakalama sürmemeli. **Gevşetilmedi.** |

## 5. Düzeltme (DETECT-02A.2)

Değişiklik yalnız `attack_lab.py` içinde ve sunucuda bir okuma fonksiyonunda. Koruma, giriş mantığı ve trafik üreteçleri aynı.

- `AttackLab(owner_alive=...)`: sunucu `attack_owner_alive(token)` verir. Bu fonksiyon oturum tablosunu yalnız okur.
- Her senaryodan önce ve bekleme döngüsünde oturum kontrolü yapılır. Oturum bitmişse senaryo `owner_session_ended` hatasıyla biter ve **kuyruğun geri kalanı çalışmaz**.
- Yakalama çalışmıyorsa durdurma nedeni `captureStopReason` alanına yazılır (ör. `session_ended`).
- **Yeni güvenlik iyileştirmesi:** Üreteç başlamadan hemen önce yakalamanın hâlâ çalıştığı yeniden denetlenir. Yakalama ölmüşse **hiç trafik üretilmez**.
- Arayüzde `owner_session_ended` için Türkçe ve İngilizce hata metni var.

## 6. Doğrulama (yalnız sahte süreçler)

`deploy/professional-live/test_detect02a2_lab_runtime.py`:

- `test_an_ended_owner_session_stops_the_queue_instead_of_failing_each_scenario`: 15 Aralık dizisini yeniden üretir. İlk senaryodan sonra oturum biter. Kuyruk durur, ikinci `start_capture` çağrılmaz, üreteç çalışmaz. Arşivde `normal` `completed` ve `portscan` `failed / owner_session_ended` kaydı oluşur.
- `test_capture_stopped_by_the_guard_is_reported_with_its_reason_and_sends_nothing`: Yakalama koruma tarafından durdurulduğunda `captureStopReason = session_ended` kaydedilir ve üreteç çalışmaz.
- Sunucu testi: aynı hesapla ikinci giriş sonrasında `attack_owner_alive(eski jeton)` `false` döner.

Gerçek yakalama başlatılmadı. Düzeltme gerçek laboratuvarda henüz sınanmadı; bu O1 onaylı bir koşu gerektirir.

## 7. Koşu için öneri

Lab koşusu sırasında aynı yönetici hesabıyla başka sekmede ya da cihazda giriş yapılmamalı. Bu not DETECT-02B kartına eklendi.
