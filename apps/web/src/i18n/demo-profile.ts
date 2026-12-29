/**
 * Wording of the DEMO (fixture) build. Fixture rows keep the contract's real origin codes (`derived`, `live`), whose
 * normal names claim a real recording or a physical capture. In this build every such name says "demo" instead.
 * Other builds get the dictionaries unchanged.
 */
import { isDemoProfile } from "@/lib/data-profile";

import type { CommandLabels } from "./command-center";
import type { Locale } from "./config";
import type { Dictionary } from "./dictionaries/tr";
import type { LiveNetworkLabels } from "./live-network";

const words = {
  tr: {
    fromRecords: "Demo kaydı", record: "Demo kaydı", live: "Demo oynatımı (canlı değil)", lab: "Demo deneme kaydı", replay: "Demo tekrar",
    capture: "Demo verisi (izleme değil)", session: "Demo oturumu", started: "Demo oturumu başladı", stopped: "Demo oturumu durdu", alert: "Demo uyarı",
    mode: "DEMO OYNATIMI", note: "İzole test fixture'ı oynatılıyor. Fiziksel ağ gözlemi değildir; hiçbir paket yakalanmıyor.",
    source: "Demo fixture (fiziksel izleme değil)", sourceLabel: "Demo · fiziksel değil",
    liveNote: "İzole test fixture'ından üretildi. Fiziksel ağ izlemesi değildir.",
    titles: { overview: "Demo trafik özeti", pps: "Demo paket/s", bps: "Demo bayt/s", connections: "Demo bağlantılar", protocols: "Demo protokol dağılımı",
      devices: "Demo adresler", pairs: "Demo kaynak → hedef bağlantıları", events: "Demo güvenlik olayları", timeline: "Demo olay zaman çizelgesi" },
  },
  en: {
    fromRecords: "Demo records", record: "Demo record", live: "Demo playback (not live)", lab: "Demo test record", replay: "Demo recorded test",
    capture: "Demo data (not a capture)", session: "Demo session", started: "Demo session started", stopped: "Demo session stopped", alert: "Demo alert",
    mode: "DEMO PLAYBACK", note: "An isolated test fixture is playing. This is not an observation of a physical network; no packet is captured.",
    source: "Demo fixture (not physical monitoring)", sourceLabel: "Demo · not physical",
    liveNote: "Produced from an isolated test fixture. Not a physical network capture.",
    titles: { overview: "Demo traffic overview", pps: "Demo packets/s", bps: "Demo bytes/s", connections: "Demo connections", protocols: "Demo protocol distribution",
      devices: "Demo addresses", pairs: "Demo source → destination connections", events: "Demo security events", timeline: "Demo incident timeline" },
  },
} as const;

const origins = (w: (typeof words)[Locale]) =>
  ({ derived: w.record, lab_simulation: w.lab, live: w.live, lab_live: w.lab, offline_replay: w.replay });

export function profileDictionary(d: Dictionary, locale: Locale): Dictionary {
  if (!isDemoProfile()) return d;
  const w = words[locale];
  const origin = origins(w);
  return {
    ...d,
    detections: { ...d.detections, origin, summary: { ...d.detections.summary, derived: w.fromRecords },
      originNote: { ...d.detections.originNote, live: w.liveNote } },
    incidents: { ...d.incidents, origin, summary: { ...d.incidents.summary, derived: w.fromRecords },
      evidence: { ...d.incidents.evidence, classifications: { lab_fixture: w.record, authorized_capture: w.capture } } },
    intelligence: { ...d.intelligence, matches: { ...d.intelligence.matches,
      filters: { ...d.intelligence.matches.filters, origins: origin } } },
    orbital: { ...d.orbital, originLabels: origin },
  };
}

export function profileCommandLabels(l: CommandLabels, locale: Locale): CommandLabels {
  if (!isDemoProfile()) return l;
  const w = words[locale];
  return { ...l, cc: { ...l.cc, origins: origins(w),
    events: { ...l.cc.events, sessionStarted: w.started, sessionStopped: w.stopped, alert: w.alert, liveSession: w.session } } };
}

export function profileLiveLabels(l: LiveNetworkLabels, locale: Locale): LiveNetworkLabels {
  if (!isDemoProfile()) return l;
  const w = words[locale];
  return { ...l, titles: { ...l.titles, real_live: w.titles }, mode: { ...l.mode, real_live: w.mode }, modeNote: { ...l.modeNote, real_live: w.note },
    sourceLabel: { ...l.sourceLabel, live: w.sourceLabel }, physical: { ...l.physical, sources: { ...l.physical.sources, real_live: w.source } } };
}
