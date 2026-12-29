import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";

import { HealthProvider } from "./health-provider";
import { StatusPanel } from "./status-panel";
import { StatusPill } from "./status-pill";

const windowsReady = {
  status: "ready",
  mode: "restricted",
  checks: { database: { status: "up", kind: "local_json_store" }, redis: { status: "not_used", kind: "not_used" } },
  restrictions: ["suricata_live_engine_blocked", "offline_replay_catalog_unavailable", "future_code"],
};

async function flush() {
  await act(async () => {
    await Promise.resolve();
    await new Promise((r) => setTimeout(r, 0));
  });
}

describe("restricted health UI", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => vi.unstubAllGlobals());

  it.each([["tr", tr], ["en", en]] as const)("shows restricted mode honestly (%s)", async (locale, dict) => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(windowsReady), { status: 200 }));
    render(
      <HealthProvider>
        <StatusPill labels={dict.status} />
        <StatusPanel labels={dict.status} locale={locale} />
      </HealthProvider>,
    );
    await flush();
    expect(screen.getByTestId("status-pill")).toHaveAttribute("data-state", "restricted");
    expect(screen.getByTestId("status-pill")).toHaveTextContent(dict.status.states.restricted);
    expect(screen.getByText(dict.status.stateHints.restricted)).toBeInTheDocument();
    // The Windows store is not PostgreSQL and Redis is not used: neither is mislabelled.
    expect(screen.getByText(dict.status.components.localStore)).toBeInTheDocument();
    expect(screen.queryByText(dict.status.components.database)).toBeNull();
    expect(screen.getByTestId("component-redis")).toHaveTextContent(dict.status.componentStates.not_used);
    const list = screen.getByTestId("status-restrictions");
    expect(list).toHaveTextContent(dict.status.restrictions.suricata_live_engine_blocked);
    expect(list).toHaveTextContent(dict.status.restrictions.offline_replay_catalog_unavailable);
    // Never dropped, and never shown as a bare code.
    expect(list).toHaveTextContent(dict.status.unknownRestriction);
    expect(list).not.toHaveTextContent("future_code");
    expect(list.querySelector("[data-code=future_code]")).not.toBeNull();
  });

  it.each([["tr", tr], ["en", en]] as const)("shows Npcap warnings apart from design restrictions (%s)", async (locale, dict) => {
    const body = { ...windowsReady, warnings: ["npcap_admin_only_disabled", "lab_capture_blocked_by_npcap", "npcap_future"] };
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
    render(
      <HealthProvider>
        <StatusPanel labels={dict.status} locale={locale} />
      </HealthProvider>,
    );
    await flush();
    expect(screen.getByTestId("status-panel")).toHaveAttribute("data-state", "restricted");
    const warnings = screen.getByTestId("status-warnings");
    expect(warnings).toHaveTextContent(dict.status.warningsTitle);
    expect(warnings).toHaveTextContent(dict.status.warnings.npcap_admin_only_disabled);
    expect(warnings).toHaveTextContent(dict.status.warnings.lab_capture_blocked_by_npcap);
    expect(warnings).toHaveTextContent(dict.status.unknownWarning);
    expect(warnings).not.toHaveTextContent("npcap_future");
    expect(warnings.querySelector("[data-code=npcap_future]")).not.toBeNull();
    expect(screen.getByTestId("status-restrictions")).not.toHaveTextContent(dict.status.warnings.npcap_admin_only_disabled);
  });

  it.each([["tr", tr], ["en", en]] as const)("names an older, inherited profile ACL (%s)", async (locale, dict) => {
    const body = { ...windowsReady, warnings: ["profile_acl_not_hardened"] };
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
    render(
      <HealthProvider>
        <StatusPanel labels={dict.status} locale={locale} />
      </HealthProvider>,
    );
    await flush();
    expect(screen.getByTestId("status-warnings")).toHaveTextContent(dict.status.warnings.profile_acl_not_hardened);
    expect(screen.getByTestId("status-panel")).toHaveAttribute("data-state", "restricted");
  });

  it("shows no warning block when the preflight passes", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(windowsReady), { status: 200 }));
    render(
      <HealthProvider>
        <StatusPanel labels={tr.status} locale="tr" />
      </HealthProvider>,
    );
    await flush();
    expect(screen.queryByTestId("status-warnings")).toBeNull();
  });

  it("shows a 503 as a service problem, not as restricted mode", async () => {
    const body = { ...windowsReady, status: "not_ready", checks: { ...windowsReady.checks, database: { status: "down", kind: "local_json_store" } } };
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status: 503 }));
    render(
      <HealthProvider>
        <StatusPanel labels={tr.status} locale="tr" />
      </HealthProvider>,
    );
    await flush();
    expect(screen.getByTestId("status-panel")).toHaveAttribute("data-state", "degraded");
    expect(screen.getByText(tr.status.states.degraded)).toBeInTheDocument();
    expect(screen.getByTestId("component-database")).toHaveTextContent(tr.status.componentStates.down);
  });
});
