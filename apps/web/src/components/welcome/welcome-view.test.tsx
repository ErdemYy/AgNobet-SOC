import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { HealthProvider } from "@/components/health/health-provider";
import { welcomeLabels } from "@/i18n/welcome";
import type { Role } from "@/lib/auth";
import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import type { LiveSnapshot } from "@/lib/live-network";
import { readProgress, saveProgress } from "@/lib/onboarding";
import { json, makeUser, renderWithSession, stubFetch } from "@/test-utils";

import { readinessRows } from "./readiness";
import { WelcomeView } from "./welcome-view";

const router = { replace: vi.fn(), refresh: vi.fn(), push: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/i18n/actions", () => ({ setLocale: vi.fn() }));

const T = welcomeLabels.tr, language = { label: "Dil", tr: "Türkçe", en: "English" };
const sensors = { items: [], active_window_minutes: 15 };

function show(step: number, { role = "admin" as Role, next = undefined as string | undefined, windows = true } = {}) {
  const fetch = stubFetch({
    "GET /health/ready": () => json(200, { status: "ready", checks: { database: { status: "up" }, redis: { status: "not_used" } } }),
    "GET /api/v1/live/snapshot": () => json(200, SNAPSHOT_IDLE), "GET /api/v1/sensors": () => json(200, sensors),
  });
  vi.stubGlobal("fetch", fetch);
  renderWithSession(<HealthProvider><WelcomeView locale="tr" language={language} step={step} next={next} windows={windows} /></HealthProvider>, role, fetch);
  return fetch;
}

describe("WelcomeView", () => {
  beforeEach(() => { window.localStorage.clear(); router.push.mockClear(); });

  it("keeps the step in the address and remembers it for the account", () => {
    show(2, { next: "/sensors" });
    expect(screen.getByTestId("welcome-progress")).toHaveTextContent("Adım 2 / 4: Sistem durumu");
    expect(screen.getByTestId("welcome-next")).toHaveAttribute("href", "/welcome?step=3&next=%2Fsensors");
    expect(screen.getByTestId("welcome-back")).toHaveAttribute("href", "/welcome?step=1&next=%2Fsensors");
    expect(readProgress(makeUser("admin").id)).toEqual({ status: "open", step: 2 });
  });

  it("can be put off, and finished on the requested page only", () => {
    show(1, { next: "//evil.example" });
    fireEvent.click(screen.getByTestId("welcome-later"));
    expect(router.push).toHaveBeenCalledWith("/command-center");
    expect(readProgress(makeUser("admin").id)?.status).toBe("later");
  });

  it("finishes, and reading it again does not make it unfinished", () => {
    const id = makeUser("analyst").id;
    saveProgress(id, { status: "done", step: 4 });
    show(1, { role: "analyst" });
    expect(readProgress(id)?.status).toBe("done");
    fireEvent.click(screen.getByTestId("welcome-later"));
    expect(readProgress(id)?.status).toBe("done");
  });

  it("offers an analyst no administrator setting", () => {
    show(3, { role: "analyst" });
    expect(screen.getByTestId("welcome-editable")).toHaveTextContent(T.privacy.editableAnalyst);
    expect(screen.getByTestId("welcome-editable").querySelectorAll("a")).toHaveLength(0);
  });

  it("only reads: no step sends anything but GET", async () => {
    const fetch = show(2);
    await waitFor(() => expect(screen.getByTestId("ready-capture")).not.toHaveAttribute("data-state", "checking"));
    fireEvent.click(screen.getByTestId("welcome-refresh"));
    await waitFor(() => expect(fetch.mock.calls.length).toBeGreaterThan(4));
    expect(fetch.mock.calls.every(([, init]) => (init?.method ?? "GET") === "GET")).toBe(true);
  });
});

describe("readinessRows", () => {
  const ready = <X,>(data: X) => ({ status: "ready" as const, data, refreshing: false });
  const snap = (over: object, session: object = {}) => ({ ...SNAPSHOT_IDLE, ...over, session: { ...SNAPSHOT_IDLE.session, ...session } }) as LiveSnapshot;
  const states = (...args: Parameters<typeof readinessRows>) => Object.fromEntries(readinessRows(...args).map(r => [r.id, r.state]));

  it("never calls something missing that could not be read", () => {
    expect(states(T.system, true, "disconnected", { status: "error" }, { status: "error" }))
      .toEqual({ service: "unreachable", capture: "unreachable", npcap: "unreachable", permission: "unreachable", sensors: "unreachable" });
  });
  it("tells unscanned, missing, off and ready apart", () => {
    const auth = SNAPSHOT_IDLE.authorization;
    expect(states(T.system, true, "restricted", ready(snap({}, { dependency: "not_scanned" })), ready(sensors)))
      .toEqual({ service: "ready", capture: "unchecked", npcap: "ready", permission: "off", sensors: "off" });
    expect(states(T.system, true, "connected", ready(snap({ authorization: { ...auth, npcap: "BLOCKED", physicalLive: "ACCEPTED" } }, { dependency: "wifi_unavailable" })), ready(sensors)))
      .toMatchObject({ capture: "missing", npcap: "missing", permission: "ready" });
  });
  it("says that capture is not part of the server installation", () => {
    expect(states(T.system, false, "connected", { status: "absent" }, ready(sensors))).toEqual({ service: "ready", capture: "unsupported", sensors: "missing" });
  });
});
