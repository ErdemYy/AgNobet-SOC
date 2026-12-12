import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { publicEnv } from "@/lib/env";
import { parseReadyBody, RELEASE_VERSION_RE } from "@/lib/health";

import pkg from "../../../package.json";
import { HealthProvider } from "./health-provider";
import { StatusPanel } from "./status-panel";

const ready = {
  status: "ready", mode: "restricted",
  checks: { database: { status: "up", kind: "local_json_store" }, redis: { status: "not_used", kind: "not_used" } },
};

async function flush() {
  await act(async () => {
    await Promise.resolve();
    await new Promise((r) => setTimeout(r, 0));
  });
}

function renderPanel(body: unknown, dict = tr, locale = "tr") {
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  render(<HealthProvider><StatusPanel labels={dict.status} locale={locale} /></HealthProvider>);
}

describe("release version (Phase 4J)", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => vi.unstubAllGlobals());

  it("has one source: the footer/About version is apps/web/package.json and is a release version", () => {
    expect(publicEnv.version).toBe(pkg.version);
    expect(publicEnv.version).toMatch(RELEASE_VERSION_RE);
  });

  it.each([["tr", tr], ["en", en]] as const)("About shows matching interface and server versions (%s)", async (locale, dict) => {
    renderPanel({ ...ready, version: publicEnv.version }, dict, locale);
    await flush();
    const about = screen.getByTestId("status-about");
    expect(about).toHaveAttribute("data-match", "true");
    expect(about).toHaveTextContent(dict.status.about.title);
    expect(screen.getByTestId("about-ui-version")).toHaveTextContent(publicEnv.version);
    expect(screen.getByTestId("about-api-version")).toHaveTextContent(publicEnv.version);
    expect(screen.queryByTestId("about-version-mismatch")).toBeNull();
  });

  it("warns when the server reports another version or cannot tell", async () => {
    renderPanel({ ...ready, version: "1.2.4" });
    await flush();
    expect(screen.getByTestId("status-about")).toHaveAttribute("data-match", "false");
    expect(screen.getByTestId("about-version-mismatch")).toHaveTextContent(tr.status.about.mismatch);
  });

  it("shows an unknown server version as unknown, never as the interface version", async () => {
    renderPanel({ ...ready, version: null });
    await flush();
    expect(screen.getByTestId("about-api-version")).toHaveTextContent(tr.status.about.unknown);
    expect(screen.getByTestId("about-version-mismatch")).toBeInTheDocument();
  });

  it("rejects a malformed version in the readiness contract", () => {
    for (const version of ["1.3", "v1.3.0", "1.3.0-rc2", "1.3.0-beta.1", 13, "<b>1.3.0</b>"]) {
      expect(parseReadyBody({ ...ready, version })).toBeNull();
    }
    expect(parseReadyBody({ ...ready, version: "1.3.0-rc.3" })?.version).toBe("1.3.0-rc.3");
    expect(parseReadyBody(ready)?.version).toBeUndefined();
  });
});
