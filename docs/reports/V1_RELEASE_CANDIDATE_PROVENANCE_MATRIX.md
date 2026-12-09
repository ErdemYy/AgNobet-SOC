# RC2, checkpoint ve kaynak overlay’i — Kanıt kökeni

3 Aralık 2026 · RC2 manifesti arşivden salt okunur açıldı. Test sonuçları önceki koşumlardan.

| Kanıt türü | Aday, ortam ve sonuç | Son aday etkisi |
| --- | --- | --- |
| Historical RC2 real/runtime | Yerel Windows, izole Docker/DB/Redis, Edge. Golden `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` · 19.259 paket · 711 Suricata ve 619 Zeek · 1.330 gözlem, 16 tespit, 3 vaka. | Final kaynak ve imaj kimliğiyle yeniden bağlanmalı. |
| Historical RC2 regression | İlk ZIP’ten 753 Python PASS, 3 skip ve 187 Playwright PASS. Son ZIP’ten 568 Vitest ve paket değişikliğine 11 hedefli Python. 4D iki ZIP arasında 949 payload eşliği kaydetti. | İlk/son farkı saklanır. Final adayda hedef regresyon gerekir. |
| Historical Git checkpoint | 4F, 115 yol ve boş index. 4G karşılaştırması mevcut hostta. | Bütünlük için geçerli tarihsel kanıt. |
| Working-tree mock | 4M-A2 185; A3.1 273; A3.2-P 336 içinde taşımalar, politika, bridge, quota ve runtime kapıları. | Gerçek Docker lifecycle, guest ve hard kota ayrı. |
| Working-tree synthetic | 4M-B 56 ve 4M-A 134. Arşiv parser örnekleri/sentetik olaylar, koordinatör ve handoff. | Canlı kalıcılık ve ardışık motor kabulü ayrı. PASS sayıları toplanmaz. |
| Two-process verified | 4M-A3.2-P Windows QA’da iki bağımsız lease worker, rekabet, release ve crash quarantine. | Gerçek daemon lease kanıtı açık. |
| Read-only observed | 4M-A3.2-R Docker Desktop/WSL metadata, CLI kilidi ve tarihsel envanter uzlaştırması. | Attestation, gerçek quota ve bütün eski değişikliklerin nedeni açık. |
| Final candidate untested | C taslak. Onaylanmış son paket, hedef ve test ilişkisi yok. | **NOT RUN**. |

| RC2 manifest bileşeni | Kayıtlı kimlik |
| --- | --- |
| postgres | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` · manifest ID `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| redis | `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` · manifest ID `sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` |
| suricata | `jasonish/suricata@sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` · manifest ID `sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3` |
| zeek | `zeek/zeek@sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` · manifest ID `sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |
| Python `uv.lock` | `64c6343758538bc2e21aa7957ec965ad52408cfef13e63929991780e9a986ce0` |
| Node `pnpm-lock.yaml` | `32e518e06351969868c1ca40c6afe156185befa8b27142ce876b9d7d82157fff` |
| Sekiz model | RC2 payload manifestinde dosya bazlı; mevcut SHA-256 değerleri önceki RC2/4M-A3.2-R eşlik zincirine bağlı. |
| Şema ve Redis | Manifest head `0012`. RC2 izole `0012` ve 8.4.8/R9C. Ayrı canlı son referans `0011` ve 8.4.8/R9C. |

Manifestteki `id` alanı ve repo digest kaydedildi. Son hedefte OCI manifest, config ID ve binary/version eşliği ayrı toplanmalı. [RC2 raporu](V1_PHASE_4D_REPORT.md) · [RC2 matrisi](V1_RC2_TEST_MATRIX.md) · [4M-A3.2-P](V1_PHASE_4MA32P_RUNTIME_PREPARATION.md) · [4M-A3.2-R](V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md) · [Model SHA-256](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4p-master-19d57b37009444fa85ff4ac12ad839a4/before.json)

