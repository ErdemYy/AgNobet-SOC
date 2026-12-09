# Phase 4P-1 — Sürüm adayı kimlik denetimi

**WITH EVIDENCE GAPS** · 3 Aralık 2026, TRT. RC2 teslimi, kabul edilen yerel checkpoint ve güncel kaynak overlay’i ayrı kimlikler olarak doğrulandı. Son sürüm adayının hangi dosyaları içerdiğine ilişkin kullanıcı kararı açık.

| Kimlik | Doğrudan gözlem ve kanıt sınırı |
| --- | --- |
| A · Tarihsel RC2 | `Agnobet-1.0.0-rc.2-rc-review.zip` · `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` eşleşti. ZIP kataloğunda 952 giriş, `V1_LOCAL_MANIFEST.json` içinde 951 payload. Kaynak `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7` ve RC2 overlay’i. Payload özeti `bc9bfd25e1eec96d6bf26e6ffcac93d2d829ebd5b321b2e83b89835041f6fbb4`. |
| B · Yerel checkpoint | `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` / ağaç `c527fd02aa4521a83efb6c4852005600a00b8d1f` ve boş index. 946 izlenen yol. 4F, 115 yolluk checkpoint’i kabul etti. 4G’nin RC2 eşliğinde 776 ham byte ve 167 satır sonu eşleşmesi, sekiz Git dışı model yer alıyor. |
| C · Bugünkü kaynak taslağı | B tabanı ile bir değişmiş izlenen CLI ve 91 izlenmeyen dosya. 8 ürün, 5 test, 12 lab ve 67 dokümantasyon. Yeni üretim modülleri, testler, lab ve raporların dosya başına aday önerisi SHA-256 envanterinde. |

Windows tek örneği `2026-12-03T19:12:34.7255396+03:00`, 2.929.606.656 B kullanılabilir RAM (2,73 GiB), 23.480.242.176/27.410.665.472 B commit, CPU %24, C: boş 190.607.265.792 B. Önceki 2,09 GiB örneğinden yüksek olsa da 4 GiB/6 GiB kapılarını ve kararlı bakım örneklemesini karşılamıyor. Canlı Docker/WSL ve servis ölçümü yapılmadı. Başlangıçta RC2, Golden, sekiz model ve iki yedek referansla eşleşti.

A’nın geçmiş GO’su yerel kaynak incelemesi ve sentetik demo kapsamındadır. B’nin GO’su kabul edilmiş yerel checkpoint’e aittir. C’nin gerçek runtime, son paket ve bağımsız hedef kabulü açık. Kritik kaynak uyuşmazlığı saptanmadığından 4P-2’ye yalnız statik denetim için geçildi.

[92 yolun SHA-256 envanteri](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4p-master-19d57b37009444fa85ff4ac12ad839a4/overlay-inventory.json) · [Başlangıç snapshot](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4p-master-19d57b37009444fa85ff4ac12ad839a4/before.json) · [4P denetimi](V1_PHASE_4P_RELEASE_COMPLETION_AUDIT.md) · [Kalan işler](V1_REMAINING_WORK_REGISTER.md) · [Kaynak planı](V1_RESOURCE_AWARE_EXECUTION_PLAN.md) · [Kritik yol](V1_RELEASE_CRITICAL_PATH.md) · [4F](V1_PHASE_4F_CHECKPOINT_REPORT.md) · [4G](V1_PHASE_4G_REPORT.md)

