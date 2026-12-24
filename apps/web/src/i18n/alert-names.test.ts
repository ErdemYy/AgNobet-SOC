import { describe, expect, it } from "vitest";

import { alertName, alertTitle, caseSummary } from "./alert-names";

describe("alert titles", () => {
  it("replaces the engine's type and source wording and keeps the source", () => {
    expect(alertTitle("distributed_dos_candidate (izole sanal laboratuvar alarm)", "tr")).toBe("Dağıtık DoS adayı · İzole laboratuvar");
    expect(alertTitle("TCP port scan (live alert)", "en")).toBe("TCP port scan · Live network");
    expect(alertTitle("dns_anomaly (çevrimdışı replay alarm)", "tr")).toBe("DNS anomalisi · Çevrimdışı kayıt");
  });
  it("leaves every other title and unknown types as the API sent them", () => {
    expect(alertTitle("Olası dikey port taraması", "tr")).toBe("Olası dikey port taraması");
    expect(alertTitle("Scan (unknown alert)", "en")).toBe("Scan (unknown alert)");
    expect(alertName("new_type", "tr")).toBe("Diğer uyarı türü");
    expect(alertName("new_type", "en")).toBe("Other alert type");
    expect(alertName("constructor", "en")).toBe("Other alert type");
  });
  it("names the type and the source in the title of a case", () => {
    expect(alertTitle("Canlı: 10.0.0.5 kaynağından TCP port taraması", "tr")).toBe("Canlı ağ: 10.0.0.5 kaynağından TCP port taraması");
    expect(alertTitle("Live: TCP port scan from 10.0.0.5", "en")).toBe("Live network: TCP port scan from 10.0.0.5");
    expect(alertTitle("Çevrimdışı replay: 10.0.0.5 kaynağından dns_anomaly", "tr")).toBe("Çevrimdışı kayıt: 10.0.0.5 kaynağından DNS anomalisi");
    expect(alertTitle("Isolated virtual lab: distributed_dos_candidate from several visible sources", "en")).toBe("Isolated lab: Distributed DoS candidate from several visible sources");
    expect(alertTitle("İzole sanal laboratuvar: birden çok kaynak kaynağından distributed_dos_candidate", "tr")).toBe("İzole laboratuvar: birden çok kaynak kaynağından Dağıtık DoS adayı");
    expect(alertTitle("Offline replay: new_type from 10.0.0.5", "en")).toBe("Offline recording: Other alert type from 10.0.0.5");
  });
  it("changes only the summary sentence that the server builds from codes", () => {
    expect(caseSummary("Opened by rule live_alert_escalation from a medium live alert (new_detector 2.0).", "en")).toBe("Opened from an alert. Severity: Medium · Source: Live network · Detector: Another detector 2.0");
    expect(caseSummary("Someone wrote live_alert_escalation here.", "en")).toBe("Someone wrote live_alert_escalation here.");
  });
});
