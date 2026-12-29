import type { Locale } from "./config";

/**
 * One name for each data source, used by every screen (UI-02B.1). The keys are the API's own values and never change;
 * a technical value is not shown to the user. "Canlı" / "Live" belongs to the physical network only.
 */
export const sourceNames: Record<Locale, { derived: string; lab_simulation: string; live: string; lab_live: string; offline_replay: string }> = {
  tr: { derived: "Türetilmiş veri", lab_simulation: "Simülasyon", live: "Gerçek ağ", lab_live: "Güvenli deneme", offline_replay: "Kayıttan deneme" },
  en: { derived: "Derived data", lab_simulation: "Simulation", live: "Real network", lab_live: "Safe test", offline_replay: "Recorded test" },
};
