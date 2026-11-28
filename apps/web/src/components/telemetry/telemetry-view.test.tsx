import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { DETAIL_ALERT, EVENT_ALERT, EVENT_FLOW, HEALTH, RUN, SUMMARY } from "@/lib/telemetry.fixtures";

import { TelemetryView } from "./telemetry-view";

type Handler = (url: URL) => Response | Promise<Response>;

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** Routes mocked fetch calls by telemetry path. Mocks live only in unit tests. */
function mockApi(routes: Record<string, Handler>) {
  const fn = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input), "http://localhost");
    const path = url.pathname.replace("/api/v1/telemetry", "");
    const handler = routes[path] ?? (path.startsWith("/events/") ? routes["/events/:id"] : undefined);
    if (!handler) return json(404, { error: "not_found" });
    return handler(url);
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

const readyRoutes = (): Record<string, Handler> => ({
  "/health": () => json(200, HEALTH),
  "/summary": () => json(200, SUMMARY),
  "/events": () => json(200, { items: [EVENT_ALERT, EVENT_FLOW], next_cursor: null, limit: 50 }),
  "/events/:id": () => json(200, DETAIL_ALERT),
});

function ui(labels = tr.telemetry) {
  return render(<TelemetryView labels={labels} locale="tr" />);
}

const state = () => screen.getByTestId("telemetry-state");

async function flush() {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
}

describe("TelemetryView states", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("starts in the loading state with a skeleton and claims nothing", () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    ui();
    expect(state()).toHaveAttribute("data-state", "loading");
    expect(screen.getByTestId("telemetry-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("source-status")).toBeNull();
    expect(screen.queryByTestId("event-row")).toBeNull();
  });

  it("shows the disconnected state when the API is unreachable", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("Failed to fetch"));
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "disconnected"));
    expect(screen.getByTestId("telemetry-disconnected")).toHaveTextContent(tr.telemetry.states.disconnectedTitle);
    expect(screen.queryByTestId("event-row")).toBeNull();
  });

  it.each([
    [403, "local_access_only"],
    [503, "telemetry_disabled"],
  ])("shows the API error code for HTTP %i", async (status, code) => {
    mockApi({
      "/health": () => json(status, { error: code }),
      "/summary": () => json(status, { error: code }),
      "/events": () => json(status, { error: code }),
    });
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "error"));
    expect(screen.getByTestId("telemetry-error-code")).toHaveTextContent(code);
    expect(screen.getByTestId("telemetry-error")).toHaveTextContent(
      (tr.telemetry.states.errorHints as Record<string, string>)[code]!,
    );
  });

  it("treats a malformed payload as an error, not as data", async () => {
    mockApi({ ...readyRoutes(), "/summary": () => json(200, { total_events: "many" }) });
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "error"));
    expect(screen.getByTestId("telemetry-error-code")).toHaveTextContent("malformed_response");
  });

  it("uses the status instead of exposing an unknown error message", async () => {
    mockApi({
      ...readyRoutes(),
      "/summary": () => json(503, { error: "internal-only diagnostic" }),
    });
    ui();
    const failure = await screen.findByTestId("telemetry-error");
    expect(failure).toHaveTextContent("HTTP 503");
    expect(failure).not.toHaveTextContent("internal-only diagnostic");
  });

  it("distinguishes a pending run from a fresh setup", async () => {
    mockApi({
      ...readyRoutes(),
      "/summary": () => json(200, { ...SUMMARY, total_events: 0, last_run: { ...RUN, status: "published" } }),
    });
    ui();
    expect(await screen.findByTestId("telemetry-processing")).toHaveTextContent(tr.telemetry.states.processing);
    expect(screen.getByTestId("telemetry-empty")).toHaveTextContent(tr.telemetry.states.noOutput);
    expect(screen.getByTestId("telemetry-empty")).not.toHaveTextContent("scripts.v1_local_acceptance");
  });

  it("retries after an error", async () => {
    let healthy = false;
    const routes = readyRoutes();
    mockApi({
      ...routes,
      "/health": (url) => (healthy ? routes["/health"]!(url) : json(503, { error: "telemetry_disabled" })),
    });
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "error"));
    healthy = true;
    fireEvent.click(screen.getByTestId("telemetry-retry"));
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "ready"));
  });

  it("shows the empty state with the ingest commands when there are no observations", async () => {
    mockApi({
      "/health": () => json(200, { ...HEALTH, state: "no_data", total_events: 0, last_persisted_at: null }),
      "/summary": () =>
        json(200, {
          ...SUMMARY,
          total_events: 0,
          synthetic_events: 0,
          by_engine: {},
          by_kind: {},
          by_app_protocol: {},
          first_observed_at: null,
          last_observed_at: null,
          runs_total: 0,
          last_run: null,
        }),
      "/events": () => json(200, { items: [], next_cursor: null, limit: 50 }),
    });
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "empty"));
    const empty = screen.getByTestId("telemetry-empty");
    for (const step of tr.telemetry.states.emptySteps) expect(empty).toHaveTextContent(step);
    expect(screen.getByTestId("source-status")).toHaveAttribute("data-state", "no_data");
    expect(screen.queryByTestId("provenance-badge")).toBeNull();
    expect(screen.queryByTestId("event-row")).toBeNull();
  });

  it("renders real data when ready: source status, last run, counts, rows, provenance", async () => {
    mockApi(readyRoutes());
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "ready"));

    const source = screen.getByTestId("source-status");
    expect(source).toHaveAttribute("data-state", "connected");
    expect(screen.getByTestId("source-mode")).toHaveTextContent("Çevrimdışı PCAP analizi");

    const run = screen.getByTestId("last-run");
    expect(within(run).getByTestId("run-pcap-name")).toHaveTextContent(RUN.pcap_name);
    expect(within(run).getByTestId("run-pcap-sha256")).toHaveTextContent("4ee8ebddc4…6cf88c");
    expect(within(run).getByTitle(RUN.pcap_sha256!)).toBeInTheDocument();
    expect(run).toHaveTextContent("8.0.8");
    expect(run).toHaveTextContent("9.0.1");
    expect(run).toHaveTextContent(RUN.ruleset!);

    expect(screen.getByTestId("total-observations-value")).toHaveTextContent("24");
    expect(screen.getByTestId("count-suricata")).toHaveTextContent("13");
    expect(screen.getByTestId("count-ids_alert")).toHaveTextContent("1");

    expect(screen.getByTestId("provenance-badge")).toHaveTextContent("Laboratuvar / PCAP Kaydı");
    expect(screen.getByTestId("provenance-note")).toHaveTextContent("sentetik laboratuvar trafiğinin");
    expect(screen.getAllByTestId("event-row")).toHaveLength(2);
    expect(screen.getByTestId("event-alert-signature")).toHaveTextContent(EVENT_ALERT.alert_signature!);
    expect(screen.getByTestId("events-count")).toHaveTextContent("2");
    expect(screen.queryByTestId("events-load-more")).toBeNull();
  });

  it("labels authorized PCAP recordings differently and never as live", async () => {
    const routes = readyRoutes();
    mockApi({
      ...routes,
      "/summary": () =>
        json(200, { ...SUMMARY, last_run: { ...RUN, classification: "authorized_capture", origin: "pcap_replay" } }),
    });
    ui(en.telemetry);
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "ready"));
    expect(screen.getByTestId("provenance-badge")).toHaveTextContent("Authorized PCAP recording");
    expect(screen.getByTestId("provenance-badge")).toHaveAttribute("data-provenance", "authorized");
  });

  it("renders English labels from the English dictionary", async () => {
    mockApi(readyRoutes());
    ui(en.telemetry);
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "ready"));
    expect(screen.getByTestId("provenance-badge")).toHaveTextContent("Lab / PCAP Recording");
  });
});

describe("TelemetryView events", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("refetches from scratch with API parameters when filters change", async () => {
    const calls: URL[] = [];
    mockApi({
      ...readyRoutes(),
      "/events": (url) => {
        calls.push(url);
        const alertsOnly = url.searchParams.get("kind") === "ids_alert";
        return json(200, { items: alertsOnly ? [EVENT_ALERT] : [EVENT_ALERT, EVENT_FLOW], next_cursor: null, limit: 50 });
      },
    });
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(2));
    expect(calls[0]!.searchParams.has("engine")).toBe(false);

    fireEvent.change(screen.getByTestId("filter-engine"), { target: { value: "suricata" } });
    fireEvent.change(screen.getByTestId("filter-kind"), { target: { value: "ids_alert" } });
    fireEvent.change(screen.getByTestId("filter-protocol"), { target: { value: "http" } });
    fireEvent.change(screen.getByTestId("filter-since"), { target: { value: "2026-01-15T10:00" } });
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(1));

    const last = calls.at(-1)!;
    expect(last.searchParams.get("engine")).toBe("suricata");
    expect(last.searchParams.get("kind")).toBe("ids_alert");
    expect(last.searchParams.get("app_protocol")).toBe("http");
    expect(last.searchParams.get("since")).toBe(new Date("2026-01-15T10:00").toISOString());
    expect(last.searchParams.has("cursor")).toBe(false);
    expect(screen.getByTestId("event-row")).toHaveAttribute("data-kind", "ids_alert");
  });

  it("only offers protocols the backend reported", async () => {
    mockApi(readyRoutes());
    ui();
    await waitFor(() => expect(state()).toHaveAttribute("data-state", "ready"));
    const options = within(screen.getByTestId("filter-protocol")).getAllByRole("option").map((o) => o.getAttribute("value"));
    expect(options).toEqual(["", "dns", "http", "ssh", "tls"]);
  });

  it("shows a filter-empty message (not the empty state) when filters match nothing", async () => {
    mockApi({
      ...readyRoutes(),
      "/events": (url) =>
        json(200, { items: url.searchParams.has("engine") ? [] : [EVENT_FLOW], next_cursor: null, limit: 50 }),
    });
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(1));
    fireEvent.change(screen.getByTestId("filter-engine"), { target: { value: "zeek" } });
    await waitFor(() => expect(screen.getByTestId("events-empty")).toBeInTheDocument());
    expect(state()).toHaveAttribute("data-state", "ready");
  });

  it("loads more pages with the cursor and stops when exhausted", async () => {
    const calls: URL[] = [];
    mockApi({
      ...readyRoutes(),
      "/events": (url) => {
        calls.push(url);
        return url.searchParams.get("cursor") === "CUR1"
          ? json(200, { items: [EVENT_FLOW, { ...EVENT_FLOW, id: "second" }], next_cursor: null, limit: 50 })
          : json(200, { items: [EVENT_ALERT, EVENT_FLOW], next_cursor: "CUR1", limit: 50 });
      },
    });
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(2));
    fireEvent.click(screen.getByTestId("events-load-more"));
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(3)); // duplicate id deduped
    expect(calls.at(-1)!.searchParams.get("cursor")).toBe("CUR1");
    expect(screen.queryByTestId("events-load-more")).toBeNull();
    expect(screen.getByTestId("events-count")).toHaveTextContent(tr.telemetry.events.allLoaded);
  });

  it("shows the API error code when loading more fails and keeps existing rows", async () => {
    mockApi({
      ...readyRoutes(),
      "/events": (url) =>
        url.searchParams.has("cursor")
          ? json(422, { error: "invalid_cursor" })
          : json(200, { items: [EVENT_ALERT], next_cursor: "BAD", limit: 50 }),
    });
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(1));
    fireEvent.click(screen.getByTestId("events-load-more"));
    await waitFor(() => expect(screen.getByTestId("events-more-error")).toHaveTextContent("invalid_cursor"));
    expect(screen.getAllByTestId("event-row")).toHaveLength(1);
  });

  it("shows an inline error when the events request fails but the overview succeeded", async () => {
    mockApi({ ...readyRoutes(), "/events": () => json(422, { error: "invalid_time_range" }) });
    ui();
    await waitFor(() => expect(screen.getByTestId("events-error-code")).toHaveTextContent("invalid_time_range"));
    expect(state()).toHaveAttribute("data-state", "ready");
  });
});

describe("TelemetryView detail drawer", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("opens an accessible dialog with source pointer and provenance, closes on Esc and restores focus", async () => {
    mockApi(readyRoutes());
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(2));

    const opener = within(screen.getAllByTestId("event-row")[0]!).getByTestId("event-open");
    opener.focus();
    fireEvent.click(opener);

    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleName();
    expect(screen.getByTestId("event-detail-close")).toHaveFocus();

    await waitFor(() => expect(dialog).toHaveAttribute("data-state", "ready"));
    expect(screen.getByTestId("detail-log-file")).toHaveTextContent("eve.json:3");
    expect(screen.getByTestId("detail-source")).toHaveTextContent(DETAIL_ALERT.source.record_sha256!);
    expect(screen.getByTestId("detail-source")).toHaveTextContent(DETAIL_ALERT.source.evidence_path!);
    expect(screen.getByTestId("detail-source")).toHaveTextContent("8.0.8");
    expect(screen.getByTestId("detail-attributes")).toHaveTextContent("alert.signature_id");
    expect(screen.getByTestId("detail-attributes")).toHaveTextContent("9000001");
    expect(screen.getByTestId("detail-provenance")).toHaveTextContent("Laboratuvar / PCAP Kaydı");
    expect(screen.getByTestId("detail-provenance-fields")).toHaveTextContent("suricata-offline");

    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(opener).toHaveFocus();
  });

  it("traps Tab focus inside the dialog", async () => {
    mockApi(readyRoutes());
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(2));
    fireEvent.click(within(screen.getAllByTestId("event-row")[0]!).getByTestId("event-open"));
    const dialog = await screen.findByRole("dialog");
    const close = screen.getByTestId("event-detail-close");
    expect(close).toHaveFocus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(document, { key: "Tab" });
    expect(dialog.contains(document.activeElement)).toBe(true);
  });

  it("closes via the close button and shows the API error code if the detail call fails", async () => {
    mockApi({ ...readyRoutes(), "/events/:id": () => json(404, { error: "not_found" }) });
    ui();
    await waitFor(() => expect(screen.getAllByTestId("event-row")).toHaveLength(2));
    fireEvent.click(within(screen.getAllByTestId("event-row")[0]!).getByTestId("event-open"));
    await waitFor(() => expect(screen.getByTestId("event-detail-error-code")).toHaveTextContent("not_found"));
    fireEvent.click(screen.getByTestId("event-detail-close"));
    expect(screen.queryByRole("dialog")).toBeNull();
    await flush();
  });
});
