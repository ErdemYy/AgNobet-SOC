# Katkı · Contributing

*English below.*

## Türkçe

1. Kendi dalını aç; `main` dalına doğrudan commit yok.
2. Her commit tek bir mantıklı iş olsun. Testleri değişiklikle birlikte ekle.
3. Göndermeden önce koş: `pnpm typecheck`, `pnpm lint`, `pnpm test`, `uv run python scripts/ruff_ratchet.py`, `uv run mypy` ve değiştirdiğin bölümün pytest'leri.
4. Arayüz metni iki dilde olur: `apps/web/src/i18n`. Dokunma hedefi en az 44 piksel; renk tek başına anlam taşımaz.

Değişmeyen kurallar:

- Uydurma istatistik, saldırı, test sonucu veya başarı oranı yok. Örnek veri **DEMO** veya **TEST** etiketi taşır.
- Canlı ağ, laboratuvar, kayıt ve araştırma verisi tek sayaçta birleşmez.
- Atlanan ve koşulamayan testler geçti sayılmaz.
- Eşik değişikliği, sonuç görülmeden yazılmış bir plan ve kanıt ister.
- Ham trafik kaydı, gerçek adres, parola veya model dosyası gönderme.
- Yeni bağımlılık için lisans, güvenlik ve boyut gerekçesi yaz.
- Güvenlik denetimleri gerekçesiz kaldırılmaz. Otomatik ağ engelleme eklenmez.

## English

1. Work on your own branch; nothing is committed directly to `main`.
2. Keep each commit to one logical change and add its tests with it.
3. Before you send it, run `pnpm typecheck`, `pnpm lint`, `pnpm test`, `uv run python scripts/ruff_ratchet.py`, `uv run mypy` and the pytest files of the part you changed.
4. Interface text exists in both languages: `apps/web/src/i18n`. Touch targets are at least 44 pixels; colour never carries meaning alone.

Rules that do not change:

- No invented statistics, attacks, test results or success rates. Sample data carries a **DEMO** or **TEST** label.
- Live, laboratory, recorded and research data are never added into one counter.
- A skipped or blocked test is not a passed test.
- Changing a threshold needs a plan written before the result is seen, and evidence.
- Do not send raw captures, real addresses, passwords or model files.
- Explain the licence, security and size of a new dependency.
- Security checks are not removed without a reason. Automatic blocking is not added.
