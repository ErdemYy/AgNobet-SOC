import { afterEach, describe, expect, it, vi } from "vitest";

import { commandLabels } from "./command-center";
import { profileCommandLabels, profileDictionary, profileLiveLabels } from "./demo-profile";
import { en } from "./dictionaries/en";
import { tr } from "./dictionaries/tr";
import { liveNetworkLabels } from "./live-network";

const dictionaries = { tr, en } as const;
afterEach(() => vi.unstubAllEnvs());

/** The labels a fixture row can reach on the DEMO screens. */
const reachable = (locale: "tr" | "en") => {
  const d = profileDictionary(dictionaries[locale], locale);
  const cc = profileCommandLabels(commandLabels[locale], locale).cc;
  const live = profileLiveLabels(liveNetworkLabels[locale], locale);
  return [d.detections.origin, d.detections.summary.derived, d.detections.originNote.live, d.incidents.origin, d.incidents.summary.derived,
    d.incidents.evidence.classifications, d.intelligence.matches.filters.origins, d.orbital.originLabels, cc.origins, cc.events,
    live.titles.real_live, live.mode.real_live, live.modeNote.real_live, live.sourceLabel.live, live.physical.sources.real_live]
    .flatMap((v) => (typeof v === "string" ? [v] : Object.values(v ?? {})));
};

describe("DEMO profile wording", () => {
  it.each(["tr", "en"] as const)("never calls fixture data real or live (%s)", (locale) => {
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_DATA_PROFILE", "fixture");
    for (const label of reachable(locale)) {
      expect(label).not.toMatch(/Gerçek kayıt|GERÇEK CANLI|Canlı IDS|Canlı uyarı|Yetkili|Real record|REAL LIVE|Live IDS|Live alert|Authori[sz]ed/i);
    }
    expect(profileDictionary(dictionaries[locale], locale).detections.origin.derived).toMatch(/demo/i);
  });

  it.each(["tr", "en"] as const)("changes nothing in any other build (%s)", (locale) => {
    expect(profileDictionary(dictionaries[locale], locale)).toBe(dictionaries[locale]);
    expect(profileCommandLabels(commandLabels[locale], locale)).toBe(commandLabels[locale]);
    expect(profileLiveLabels(liveNetworkLabels[locale], locale)).toBe(liveNetworkLabels[locale]);
  });
});
