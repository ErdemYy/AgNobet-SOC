import { describe, expect, it } from "vitest";
import { parseMeasurement, parseResearch } from "./runtime";

describe("read-only projections", () => {
  it("never reconstructs exposure or a confirmed false alarm rate", () => {
    const v = {schema:"agnobet-measurement-preview-v3", detector:"dns_anomaly", label:"assumed_benign",
      independentReview:"unavailable", confirmedFalseAlerts:null, confirmedFalseAlertsPerHour:null,
      rawCandidates:2, flaggedWindows:1, unassessedWindows:0, candidateEpisodes:null, alertsCreated:1,
      mergedSignals:1, observedSeconds:null, evaluableWindowSeconds:60, qualityExcludedWindowSeconds:0,
      coverageUncertain:true};
    expect(parseMeasurement(v,v.detector)?.observedSeconds).toBeNull();
    expect(parseMeasurement({...v,observedSeconds:60},v.detector)).toBeNull();
    expect(parseMeasurement({...v,confirmedFalseAlertsPerHour:0},v.detector)).toBeNull();
    expect(parseMeasurement(v,"other")).toBeNull();
  });
  it("requires independent research, integrity, evaluation and activation fields", () => {
    const m = {schema:"agnobet-research-model-preview-v1", id:"model", researchStatus:"unavailable",
      featureParity:null, datasetGatesPassed:null, artifactVerified:null, testPrAuc:null, operationalActivation:"blocked"};
    const v = {schema:"agnobet-research-v1", llmAnalyst:"unavailable", models:[m]};
    expect(parseResearch(v)).toEqual([m]);
    expect(parseResearch({...v,models:[{...m,operationalActivation:"enabled"}]})).toBeNull();
    expect(parseResearch({...v,models:[{...m,testPrAuc:0}]})).toBeNull();
  });
});
