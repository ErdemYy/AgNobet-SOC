# Final yerel sürüm kapıları G1–G8

3 Aralık 2026 · Ana durum C taslağına aittir. Tarihsel kabul aşağıdaki alt hücrelerde korunur.

| Kapı | Durum | Geçerli alt kanıt | Eksik ve kapanış |
| --- | --- | --- | --- |
| G1 · Kimlik ve bütünlük | **UNVERIFIED** | **PASS** · A ZIP/B checkpoint; C overlay hash tabanı. | Aday ID ve izinli overlay, lock/image/model/fixture ve secret sınırı onayı. |
| G2 · Kaynak / izole runtime | **BLOCKED** | **FAIL** · 4M-R tarihsel 6 GiB admission. **PASS** · 4M-A3.2-R yerel daemon. | 4/3 GiB pilot ve 6 GiB lab ayrı. VM/attester, hard quota, gerçek cgroup ve gerçek lease **UNVERIFIED**. |
| G3 · Gerçek motor / offline ingest | **BLOCKED** | **PASS** · RC2 tarihsel paralel Golden. | C gerçek hedef digest, paralel yeniden kabul ve ardışık lifecycle **NOT RUN**. |
| G4 · Persistence / recovery | **BLOCKED** | **PASS** · 4I yerel Redis boş taban, RC2 izole replay, 4K-T izole PG. | Canlı 0012 ve taze restore **NOT RUN**. Aday DLQ/ACK fault ve dolu queue **UNVERIFIED**. |
| G5 · Güvenlik / SOC | **NOT RUN** | **PASS** · Eski RC2 ve 4M-B kanıtlarının kendi kapsamı. | Final adayda güvenlik, RBAC, SOC exact ID ve ilgili izole lab/4N. |
| G6 · Bağımsız Windows | **BLOCKED** | **PASS** · 4G mevcut hostta A paket eşliği. | İkinci Windows 11 ve hedef yetkisi, temiz ilk/ikinci açılış. |
| G7 · Erişilebilirlik / dayanıklılık | **UNVERIFIED** | **PASS** · A tarayıcı emülasyonu, statik fallback ve kontrollü restart. | Fiziksel mobil, manuel AT ve gerçek güç kaybı **NOT RUN**. |
| G8 · Sürüm / rollback kararı | **BLOCKED** | **PASS** · A yerel inceleme, B checkpoint kapsamı. | Yeni final RC, aday rollback/recovery, bütün yerel P0’lar ve yazılı GO. |

[İlk kanıt matrisi](V1_RELEASE_GATE_EVIDENCE_MATRIX.md) · [Önceki kritik yol](V1_RELEASE_CRITICAL_PATH.md) · [Birleşik karar](V1_PHASE_4P4_CONSOLIDATED_CLOSURE_REVIEW.md)

