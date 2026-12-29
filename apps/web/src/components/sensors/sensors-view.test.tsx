import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { parseSensor, SOURCE_STATES } from "@/lib/sensors";
import { headerOf, json, renderWithSession, stubFetch } from "@/test-utils";

import { SensorForm } from "./sensor-form";
import { SensorsView } from "./sensors-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/sensors" }));

const S = tr.sensors;

const base = {
  engine_version: null,
  config_version: null,
  description: null,
  hostname: null,
  network_scope: null,
  registered_at: "2026-11-14T10:00:00Z",
  updated_at: "2026-11-14T10:00:00Z",
  last_activity_at: null,
  last_traffic_at: null,
  observation_count: 0,
  enabled: true,
  analyst_visible: true,
};

const remote = { ...base, id: "s-remote", name: "e2e-remote", kind: "zeek", mode: "remote", status: "registered", status_reason: "no_ingestion_path" };
const offline = {
  ...base,
  id: "s-off",
  name: "Local Suricata offline",
  kind: "suricata",
  mode: "offline_pcap",
  status: "inactive",
  status_reason: "no_recent_data",
  observation_count: 1200,
  last_activity_at: "2026-11-13T08:00:00Z",
  last_traffic_at: "2020-01-01T00:00:00Z",
};

const list = (items: unknown[]) => ({ items, active_window_minutes: 15 });

function ui(role: "admin" | "analyst", routes: Parameters<typeof stubFetch>[0]) {
  const f = stubFetch(routes);
  renderWithSession(<SensorsView labels={S} locale="tr" />, role, f as unknown as typeof fetch);
  return f;
}

describe("SensorsView", () => {
  it("analysts see the list but no admin controls (register form, toggles) anywhere", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([offline, remote])) });
    expect(await screen.findAllByTestId("sensor-row")).toHaveLength(2);
    expect(screen.queryByTestId("sensor-register")).toBeNull();
    expect(screen.queryByTestId("sensor-register-form")).toBeNull();
    expect(screen.queryByTestId("sensor-toggle-enabled")).toBeNull();
    expect(screen.queryByTestId("sensor-toggle-visible")).toBeNull();
    expect(screen.queryByText(S.form.registerTitle)).toBeNull();
  });

  it("admins get the register form and per-row controls", async () => {
    ui("admin", { "GET /api/v1/sensors": () => json(200, list([offline, remote])) });
    expect(await screen.findAllByTestId("sensor-row")).toHaveLength(2);
    expect(screen.getByTestId("sensor-register")).toBeInTheDocument();
    expect(screen.getAllByTestId("sensor-toggle-enabled")).toHaveLength(2);
    expect(screen.getAllByTestId("sensor-toggle-visible")).toHaveLength(2);
  });

  it("never shows a registered sensor as connected: status + reason come from the evidence", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([remote])) });
    const row = await screen.findByTestId("sensor-row");
    expect(within(row).getByTestId("sensor-status")).toHaveAttribute("data-value", "registered");
    expect(within(row).getByTestId("sensor-status")).toHaveTextContent(S.statuses.registered);
    expect(within(row).getByTestId("sensor-reason")).toHaveTextContent(S.reasons.no_ingestion_path);
    expect(row).not.toHaveTextContent(S.statuses.active);
  });

  it("explains an inactive sensor with the configured window", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([offline])) });
    const row = await screen.findByTestId("sensor-row");
    expect(within(row).getByTestId("sensor-reason")).toHaveTextContent("son 15 dakikada yeni veri yok");
  });

  it("shows the analyst-specific empty state", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([])) });
    expect(await screen.findByTestId("sensors-empty")).toHaveTextContent(S.states.emptyAnalyst);
  });

  it("combines search with the backend heartbeat state", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([
      offline, { ...remote, connection_state: "stale", last_authenticated_heartbeat_at: "2026-11-14T10:00:00Z" },
    ])) });
    await screen.findAllByTestId("sensor-row");
    fireEvent.change(screen.getByLabelText(S.panel.heartbeat), { target: { value: "stale" } });
    expect(screen.getByTestId("sensor-row-heartbeat")).toHaveTextContent(S.operations.connectionStates.stale);
    fireEvent.change(screen.getByTestId("sensor-search"), { target: { value: "Suricata" } });
    expect(screen.getByText(S.panel.noMatch)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: S.panel.clear }));
    expect(screen.getAllByTestId("sensor-row")).toHaveLength(2);
  });

  it("bounds the rendered inventory and resets paging after search", async () => {
    const rows = Array.from({ length: 242 }, (_, index) => ({
      ...remote, id: `sensor-${index}`, name: `Lab sensor ${index}`,
    }));
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list(rows)) });
    expect(await screen.findAllByTestId("sensor-row")).toHaveLength(25);
    fireEvent.click(screen.getByRole("button", { name: S.panel.next }));
    expect(screen.getAllByTestId("sensor-row")[0]).toHaveAttribute("data-sensor-name", "Lab sensor 25");
    fireEvent.change(screen.getByTestId("sensor-search"), { target: { value: "Lab sensor 241" } });
    expect(screen.getByTestId("sensor-row")).toHaveAttribute("data-sensor-name", "Lab sensor 241");
  });

  it("shows an API error with its code and a retry", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(500, { error: "internal_error" }) });
    expect(await screen.findByTestId("sensors-error")).toBeInTheDocument();
    expect(screen.getByTestId("sensors-error-code")).toHaveTextContent("internal_error");
  });

  it("does not display a verified heartbeat without its timestamp", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([
      { ...remote, connection_state: "verified_recent", last_authenticated_heartbeat_at: null },
    ])) });
    expect(await screen.findByTestId("sensors-error")).toBeVisible();
    expect(screen.queryByTestId("sensor-row-heartbeat")).toBeNull();
  });

  it("shows the disconnected state when the API is unreachable", async () => {
    const f = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    renderWithSession(<SensorsView labels={S} locale="tr" />, "analyst", f as unknown as typeof fetch);
    expect(await screen.findByTestId("sensors-error")).toHaveTextContent(S.states.disconnectedTitle);
  });

  it("asks for confirmation before disabling, then PATCHes with the CSRF token", async () => {
    const f = ui("admin", {
      "GET /api/v1/sensors": () => json(200, list([remote])),
      "PATCH /api/v1/admin/sensors/s-remote": () => json(200, { ...remote, enabled: false, status: "disabled", status_reason: "administratively_disabled" }),
    });
    await screen.findByTestId("sensor-row");
    fireEvent.click(screen.getByTestId("sensor-toggle-enabled"));
    expect(screen.getByTestId("sensor-disable-dialog")).toBeInTheDocument();
    expect(f.mock.calls.some(([, i]) => i?.method === "PATCH")).toBe(false);
    fireEvent.click(screen.getByTestId("sensor-disable-confirm"));
    await waitFor(() => expect(f.mock.calls.some(([, i]) => i?.method === "PATCH")).toBe(true));
    const patch = f.mock.calls.find(([, i]) => i?.method === "PATCH")!;
    expect(headerOf(patch[1], "X-CSRF-Token")).toBe("csrf-admin");
    expect(JSON.parse(patch[1]!.body as string)).toEqual({ enabled: false, expected_updated_at: remote.updated_at });
  });
});

describe("SensorForm", () => {
  function form(routes: Parameters<typeof stubFetch>[0] = {}) {
    const f = stubFetch(routes);
    const onSaved = vi.fn();
    renderWithSession(<SensorForm labels={S} onSaved={onSaved} />, "admin", f as unknown as typeof fetch);
    return { f, onSaved };
  }

  it("validates the name client-side and does not call the API", () => {
    const { f } = form();
    fireEvent.change(screen.getByTestId("sensor-name"), { target: { value: "-bad" } });
    fireEvent.click(screen.getByTestId("sensor-submit"));
    expect(screen.getByText(S.form.fieldErrors.name)).toBeInTheDocument();
    expect(f).not.toHaveBeenCalled();
  });

  it("registers a remote sensor with a normalised body", async () => {
    const created = { ...remote, name: "e2e-new" };
    const { f, onSaved } = form({ "POST /api/v1/admin/sensors": () => json(201, created) });
    fireEvent.change(screen.getByTestId("sensor-name"), { target: { value: "e2e-new" } });
    fireEvent.change(screen.getByLabelText(S.form.networkScope, { exact: false }), { target: { value: "10.20.0.0/16" } });
    fireEvent.click(screen.getByTestId("sensor-submit"));
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    const [, init] = f.mock.calls[0]!;
    expect(headerOf(init, "X-CSRF-Token")).toBe("csrf-admin");
    expect(JSON.parse(init!.body as string)).toMatchObject({
      name: "e2e-new",
      kind: "suricata",
      mode: "remote",
      network_scope: "10.20.0.0/16",
      hostname: null,
      enabled: true,
      analyst_visible: true,
    });
    expect(await screen.findByTestId("sensor-form-saved")).toHaveTextContent("e2e-new");
  });

  it("explains a 409 sensor_conflict", async () => {
    form({ "POST /api/v1/admin/sensors": () => json(409, { error: "sensor_conflict" }) });
    fireEvent.change(screen.getByTestId("sensor-name"), { target: { value: "dup-name" } });
    fireEvent.click(screen.getByTestId("sensor-submit"));
    expect(await screen.findByTestId("sensor-form-error")).toHaveTextContent(S.errors.sensor_conflict);
  });
});

describe("connection log health (B18)", () => {
  const zeek = { ...offline, id: "s-zeek", name: "offline-zeek", kind: "zeek" };
  const source = (state: string, warning = false) => ({
    source: "connection_log", state, warning, since: warning ? "2026-12-23T12:00:00Z" : null, last_ok_at: "2026-12-23T11:00:00Z",
  });

  it("names a lost log beside an unchanged sensor status, to an analyst as well", async () => {
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([{ ...zeek, source_health: source("missing", true) }, offline])) });
    const note = await screen.findByTestId("source-health");
    expect(note).toHaveAttribute("data-state", "missing");
    expect(note).toHaveTextContent(S.sourceHealth.notes.missing);
    expect(note).toHaveTextContent(S.sourceHealth.lastOk);
    expect(within(note.closest("[data-testid=sensor-row]") as HTMLElement).getByTestId("sensor-status")).toHaveAttribute("data-value", "inactive");
  });

  it("clears the notice after recovery", async () => {
    let state = source("missing", true);
    ui("analyst", { "GET /api/v1/sensors": () => json(200, list([{ ...zeek, source_health: state }])) });
    expect(await screen.findByTestId("source-health")).toHaveTextContent(S.sourceHealth.states.missing);
    state = source("ok");
    fireEvent.click(screen.getByTestId("sensors-refresh"));
    await waitFor(() => expect(screen.getByTestId("source-health")).toHaveAttribute("data-state", "ok"));
    expect(screen.queryByText(S.sourceHealth.notes.missing)).toBeNull();
  });

  it("has a text for every state in both languages and refuses a contradicting payload", () => {
    for (const labels of [tr.sensors.sourceHealth, en.sensors.sourceHealth])
      for (const state of SOURCE_STATES) {
        expect(labels.states[state]).toBeTruthy();
        expect(labels.notes[state]).toBeTruthy();
      }
    expect(parseSensor(zeek)?.source_health).toBeUndefined();
    expect(parseSensor({ ...zeek, source_health: null })?.source_health).toBeUndefined();
    expect(parseSensor({ ...zeek, source_health: source("ok", true) })).toBeNull();
    expect(parseSensor({ ...zeek, source_health: source("C:\\Users") })).toBeNull();
  });
});
