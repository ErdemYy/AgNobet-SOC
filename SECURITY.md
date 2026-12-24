# Güvenlik · Security

## Desteklenen sürüm · Supported version

| Sürüm · Version | Durum · State |
|---|---|
| 2.0.0-rc.5 | Sürüm adayı; düzeltmeler buraya yapılır · Release candidate; fixes go here |
| 1.6.0 ve öncesi · and earlier | Korunur, güncellenmez · Kept, not updated |

## Açık bildirme

1. Ayrıntıyı herkese açık bir "issue" içine **yazma**. Yalnız "güvenlik bildirimi yapmak istiyorum" diyen kısa bir [issue](https://github.com/ErdemYy/AgNobet-SOC/issues) aç; ayrıntı için özel bir yol kararlaştırılır.
2. Parola, erişim belirteci, ham trafik kaydı, gerçek IP veya MAC adresi gönderme.
3. Etkilenen sürümü, adımları ve beklenen davranışı yaz.

Bu bir eğitim projesidir; yanıt süresi sözü verilmez. Yalnız kendi sisteminde veya izin aldığın sistemde dene.

## Reporting a vulnerability

1. Do **not** put details in a public issue. Open a short [issue](https://github.com/ErdemYy/AgNobet-SOC/issues) that only says you want to make a security report; a private channel is agreed there.
2. Do not send passwords, tokens, raw traffic captures or real IP or MAC addresses.
3. State the affected version, the steps and the expected behaviour.

This is an education project and promises no response time. Test only on your own system or with permission.

## Bilinen açık maddeler · Known open items

- Windows paketi imzasızdır; indirdiğin dosyanın SHA-256 özetini karşılaştır. · The Windows package is unsigned; compare the SHA-256 digest of your download.
- Kısayol uygulamayı yönetici olarak açar, çünkü Npcap yalnız yöneticiye açıktır. Paketi başka kullanıcıların yazamadığı bir klasöre çıkar. Web süreci yönetici haklarını bırakır. · The shortcut starts the application as administrator because Npcap is limited to administrators. Extract the package to a folder other users cannot write to. The web process gives up administrator rights.
- LightGBM 4.7.0 ve öncesi: CVE-2026-92786 (hazırlanmış model dosyası). Yalnız Docker ana sistemini etkiler; model dosyası, LightGBM okumadan önce yapı denetiminden geçer. · LightGBM up to 4.7.0: CVE-2026-92786 (crafted model file). It affects only the Docker main system; the structure of a model file is checked before LightGBM reads it.
