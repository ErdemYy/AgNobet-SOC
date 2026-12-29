import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { commandLabels } from "@/i18n/command-center";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { DataSourceBadge, SensorStatus, useDataSource } from "./topbar-tools";

const L = commandLabels.tr.source;
const Badge = () => <DataSourceBadge source={useDataSource(true)} labels={L} />;

describe("data source badge", () => {
  it("does not report a failure before the first answer, and does after a failed one", async () => {
    let answer: (r: Response) => void = () => {};
    const f = stubFetch({ "GET /api/v1/live/snapshot": () => new Promise<Response>((r) => { answer = r; }) });
    renderWithSession(<Badge />, "admin", f as unknown as typeof fetch);
    const badge = screen.getByTestId("data-source-badge");
    expect(badge).toHaveAttribute("data-source", "checking");
    expect(badge).not.toHaveTextContent(L.unknown);
    await waitFor(() => expect(f).toHaveBeenCalled());
    answer(json(503, { error: "local_evidence_unavailable" }));
    await waitFor(() => expect(badge).toHaveAttribute("data-source", "unknown"));
  });
});

describe("sidebar sensor status", () => {
  const F = commandLabels.tr.sensorFoot;
  const sensors = stubFetch({ "GET /api/v1/sensors": () => json(200, { items: [], active_window_minutes: 15 }) }) as unknown as typeof fetch;

  it("names the Windows capture apart from the registered sensors", async () => {
    renderWithSession(<SensorStatus labels={F} capture="real_live" />, "admin", sensors);
    expect(screen.getByTestId("sidebar-capture-status")).toHaveTextContent(F.capture.real_live);
    await waitFor(() => expect(screen.getByTestId("sidebar-sensor-status")).toHaveTextContent(F.none));
  });

  it("does not keep an old sensor count when the server cannot be read", async () => {
    renderWithSession(<SensorStatus labels={F} capture="unknown" />, "admin", sensors);
    await waitFor(() => expect(sensors).toHaveBeenCalled());
    expect(screen.getByTestId("sidebar-sensor-status")).toHaveTextContent(F.unknown);
  });

  it("shows no capture line outside the Windows build", () => {
    renderWithSession(<SensorStatus labels={F} />, "admin", sensors);
    expect(screen.queryByTestId("sidebar-capture-status")).toBeNull();
  });
});
