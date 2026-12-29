import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { json, renderWithSession, stubFetch } from "@/test-utils";
import { ReplayPanel } from "./replay-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/model-lab" }));

describe("Offline replay catalogue availability", () => {
  it.each([["tr", /çevrimdışı kayıt kataloğu yok/], ["en", /no offline recording catalogue/]] as const)(
    "disables replay and says why when the installation has no catalogue (%s)", async (locale, text) => {
      const post = vi.fn(() => json(200, {}));
      const fetch = stubFetch({
        "GET /api/v1/windows/replay": () => json(404, { error: "showcase_unavailable" }),
        "POST /api/v1/windows/replay": post,
      });
      renderWithSession(<ReplayPanel locale={locale} />, "admin", fetch);
      expect(await screen.findByText(text)).toBeVisible();
      for (const button of screen.getAllByRole("button")) expect(button).toBeDisabled();
      // A missing catalogue is not reported as a generic load failure.
      expect(screen.queryByText(/could not be loaded|yüklenemedi/)).toBeNull();
      expect(post).not.toHaveBeenCalled();
    });

  it("keeps the generic warning for a real load failure", async () => {
    const fetch = stubFetch({ "GET /api/v1/windows/replay": () => json(503, { error: "local_evidence_unavailable" }) });
    renderWithSession(<ReplayPanel locale="en" />, "admin", fetch);
    expect(await screen.findByText("Previous recorded test evidence could not be loaded.")).toBeVisible();
    expect(screen.queryByText(/no offline recording catalogue/)).toBeNull();
  });
});

describe("Offline replay without distributed excerpts (Phase 4J-R)", () => {
  const evaluation = { confusion_matrix: [[1, 0], [0, 1]], macro_f1: 1, false_positive_rate: 0, classes: { attack: { f1: 1, support: 1 } } };
  it.each([["tr", /dağıtıma dahil değil/], ["en", /not distributed/]] as const)(
    "keeps the catalogue but disables the CIC cases (%s)", async (locale, text) => {
      const post = vi.fn(() => json(200, {}));
      const cases = { portscan: { sha256: "6".repeat(64), available: false }, dos: { sha256: "8".repeat(64), available: false },
        ddos: { sha256: "c".repeat(64), available: false },
        ddos_friday_extended: { sha256: "d".repeat(64), available: true, name_tr: "DDoS genişletilmiş pencere", name_en: "DDoS extended windows" } };
      const fetch = stubFetch({
        "GET /api/v1/windows/replay": () => json(200, { source: "research", cases, evaluation, notDistributed: ["ddos", "dos", "portscan"] }),
        "POST /api/v1/windows/replay": post,
      });
      renderWithSession(<ReplayPanel locale={locale} />, "admin", fetch);
      expect(await screen.findByTestId("replay-not-distributed")).toHaveTextContent(text);
      for (const c of ["portscan", "dos", "ddos"]) expect(screen.getByTestId(`replay-${c}`)).toBeDisabled();
      await vi.waitFor(() => expect(screen.getByTestId("replay-ddos_friday_extended")).toBeEnabled());
      expect(post).not.toHaveBeenCalled();
    });
});

describe("Offline replay resource gate", () => {
  it("explains a memory admission refusal instead of a generic failure", async () => {
    const fetch = stubFetch({
      "GET /api/v1/windows/replay": () => json(200, { source: "research", cases: {}, evaluation: {
        confusion_matrix: [[1, 0], [0, 1]], macro_f1: 1, false_positive_rate: 0, classes: { attack: { f1: 1, support: 1 } } } }),
      "POST /api/v1/windows/replay": () => json(503, { error: "model_resource_pressure", stage: "admission" }),
    });
    renderWithSession(<ReplayPanel locale="tr" />, "admin", fetch);
    const button = screen.getByRole("button", { name: "PortScan" });
    await vi.waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByText(/bellek rezervi yetersiz/)).toBeVisible();
    expect(screen.queryByText("Kayıt çalıştırılamadı.")).toBeNull();
  });
});
