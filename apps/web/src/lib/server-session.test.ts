import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const store = new Map<string, string>();

vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) => (store.has(name) ? { name, value: store.get(name)! } : undefined),
  }),
}));

class Redirect extends Error {
  constructor(readonly to: string) {
    super(`redirect:${to}`);
  }
}
vi.mock("next/navigation", () => ({
  redirect: (to: string) => {
    throw new Redirect(to);
  },
}));

const { getServerSession, guardPage } = await import("./server-session");

const user = (role: string) => ({
  id: "u1",
  username: "x",
  display_name: "X",
  role,
  is_active: true,
  created_at: "2026-11-14T10:00:00Z",
  last_login_at: null,
  password_changed_at: "2026-11-14T10:00:00Z",
});
const session = (role: string) => ({
  user: user(role),
  csrf_token: "c",
  idle_expires_at: "2026-11-14T10:30:00Z",
  absolute_expires_at: "2026-11-14T22:00:00Z",
});
const res = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("server-side session guard", () => {
  beforeEach(() => {
    store.clear();
    vi.stubEnv("AGNOBET_API_INTERNAL_URL", undefined);
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {vi.unstubAllGlobals();vi.unstubAllEnvs();});

  it("without a cookie it never calls the API and redirects to login", async () => {
    await expect(guardPage("/telemetry")).rejects.toMatchObject({ to: "/login?next=%2Ftelemetry" });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("forwards ONLY the session cookie, uncached, to the API session endpoint", async () => {
    store.set("__Host-agnobet_session", "tok123");
    store.set("agnobet-locale", "en");
    vi.mocked(fetch).mockResolvedValue(res(200, session("analyst")));
    const out = await getServerSession();
    expect(out.status).toBe("ok");
    const [url, init] = vi.mocked(fetch).mock.calls[0]!;
    expect(String(url)).toBe("http://127.0.0.1:8000/api/v1/auth/session");
    expect((init!.headers as Record<string, string>).Cookie).toBe("__Host-agnobet_session=tok123");
    expect(init!.cache).toBe("no-store");
  });

  it("redirects an expired session to login with reason=expired", async () => {
    store.set("__Host-agnobet_session", "tok");
    vi.mocked(fetch).mockResolvedValue(res(401, { error: "session_expired" }));
    await expect(guardPage("/admin/users", "admin")).rejects.toMatchObject({ to: "/login?next=%2Fadmin%2Fusers&reason=expired" });
  });

  it("redirects a missing/unknown session without a reason", async () => {
    store.set("__Host-agnobet_session", "tok");
    vi.mocked(fetch).mockResolvedValue(res(401, { error: "not_authenticated" }));
    await expect(guardPage("/sensors")).rejects.toMatchObject({ to: "/login?next=%2Fsensors" });
  });

  it("reports forbidden for an analyst on an admin route (no data access implied)", async () => {
    store.set("__Host-agnobet_session", "tok");
    vi.mocked(fetch).mockResolvedValue(res(200, session("analyst")));
    expect(await guardPage("/admin/users", "admin")).toMatchObject({ kind: "forbidden" });
  });

  it("lets an admin through and any role through when no role is required", async () => {
    store.set("__Host-agnobet_session", "tok");
    vi.mocked(fetch).mockResolvedValue(res(200, session("admin")));
    expect(await guardPage("/admin/users", "admin")).toMatchObject({ kind: "ready" });
    vi.mocked(fetch).mockResolvedValue(res(200, session("analyst")));
    expect(await guardPage("/telemetry")).toMatchObject({ kind: "ready" });
  });

  it("reports unavailable (not a redirect) when the API is down or answers garbage", async () => {
    store.set("__Host-agnobet_session", "tok");
    vi.mocked(fetch).mockRejectedValue(new TypeError("fetch failed"));
    expect(await guardPage("/telemetry")).toEqual({ kind: "unavailable" });
    vi.mocked(fetch).mockResolvedValue(res(200, { nope: true }));
    expect(await guardPage("/telemetry")).toEqual({ kind: "unavailable" });
    vi.mocked(fetch).mockResolvedValue(res(503, { error: "auth_unavailable" }));
    expect(await guardPage("/telemetry")).toEqual({ kind: "unavailable" });
  });
});
