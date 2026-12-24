import type { Locale } from "./config";

/**
 * One name for each data source, used by every screen (UI-02B.1). The keys are the API's own values and never change;
 * a technical value is not shown to the user. "Canlı" / "Live" belongs to the physical network only.
 */
export const sourceNames: Record<Locale, { derived: string; lab_simulation: string; live: string; lab_live: string; offline_replay: string }> = {
  tr: { derived: "Türetilmiş veri", lab_simulation: "Simülasyon", live: "Canlı ağ", lab_live: "İzole laboratuvar", offline_replay: "Çevrimdışı kayıt" },
  en: { derived: "Derived data", lab_simulation: "Simulation", live: "Live network", lab_live: "Isolated lab", offline_replay: "Offline recording" },
};
