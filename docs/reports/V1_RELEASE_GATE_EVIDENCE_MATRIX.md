# Sürüm kapıları — Adaya aktarılabilir kanıt

3 Aralık 2026 · A = RC2, B = checkpoint, C = son aday kaynak taslağı. G1–G8 burada kimlik izi için, son karar 4P-4’te.

| Kapı | Kanıt sahibi | C’ye aktarım ve açık veri |
| --- | --- | --- |
| G1 · Kimlik | A ZIP ve B checkpoint PASS; C SHA envanteri | B tabanı ve korunan varlık hash’leri kullanılabilir. Final allowlist ve aday ID açık. |
| G2 · Kaynak | 4M-R ve 4M-A3.2-R snapshot | Ölçüm zaman/host kapsamı sabit. Yeni admission, guest attestation ve quota açık. |
| G3 · Motor | A gerçek paralel; C overlay mock/sentetik | A Golden beklentileri taşınabilir. C digest, gerçek motor ve lifecycle açık. |
| G4 · Kalıcılık | A izole, 4I canlı Redis boş akış, 4K-T izole PG | Beklenen replay ve restore taşınabilir. C dolu kuyruk, canlı 0012 ve hedef restore açık. |
| G5 · SOC/güvenlik | A browser/izole E2E, çalışma ağacı statik ve sentetik | Ret ve üyelik beklentileri taşınabilir. C’nin tam SOC/rol ve runtime kabulü açık. |
| G6 · Windows | 4G A ZIP ve B checkpoint doğrulaması | Yeniden kullanılabilir kurulum formu var. A veya C için bağımsız hedef sonucu yok. |
| G7 · Erişilebilirlik | A browser/context loss ve kontrollü restart | Fiziksel cihaz, gerçek AT, gerçek güç kaybı ve final profili açık. |
| G8 · Yayın | A dar inceleme GO, B checkpoint kabulü | C için NO-GO; paket ve rollback/yayın onayı yok. |

[RC2 açık kapıları](V1_RC2_OPEN_ISSUES.md) · [Hazırlık listesi](V1_RELEASE_READINESS_CHECKLIST.md) · [Düşük RAM pilot kararı](V1_PHASE_4MA32_REAL_PILOT_DECISION.md)

