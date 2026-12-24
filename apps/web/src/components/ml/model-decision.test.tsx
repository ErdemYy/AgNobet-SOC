import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CANDIDATES, ModelDecision } from "./model-decision";

const record = (path: string) => JSON.parse(readFileSync(resolve(__dirname, "../../../../../docs/evidence", path), "utf8"));

describe("why no model is live", () => {
  it("shows the numbers of the recorded results", () => {
    const packets = record("master-06/ai-02b-rootcause.json").verdicts, flows = record("master-06/flow-results.json").verdicts;
    const rule = record("master-final/scan-rule-results.json").verdict;
    const shown = Object.fromEntries([...CANDIDATES.packets, ...CANDIDATES.flows].map(c => [c.id, [c.events, c.limit]]));
    expect(shown).toEqual({
      "ai02b-rf": [packets.random_forest.rules["2"].observed, 0], "ai02b-lgbm": [packets.lightgbm.rules["2"].observed, 0],
      "scan-rule": [rule.methods.both.normalEpisodes, 0],
      "flow-logistic": [flows.logistic.benignEpisodes, flows.logistic.startSpreadBenignEpisodes],
      "flow-lgbm": [flows.lightgbm.benignEpisodes, flows.lightgbm.startSpreadBenignEpisodes],
    });
    for (const v of [packets.random_forest, packets.lightgbm, flows.logistic, flows.lightgbm, rule]) expect(v.status).toBe("REJECTED");
    expect(rule.gain.count_only.hide_and_seek).toBeLessThan(0);
    expect(Object.values(flows.lightgbm.gainOverStartSpread)).toEqual([0]);
  });

  it("keeps the two kinds of measurement in separate tables and gives no accuracy", () => {
    render(<ModelDecision locale="tr" />);
    const panel = screen.getByTestId("model-decision"), tables = within(panel).getAllByRole("table");
    expect(tables.map(t => within(t).getAllByRole("rowheader").length)).toEqual([3, 2]);
    expect(panel).toHaveTextContent("Üründe çalışan model yok");
    expect(panel).not.toHaveTextContent("%");
    expect(within(panel).getByRole("link", { name: "Model kayıtlarını aç" })).toHaveAttribute("href", "/model-lab");
  });
});
