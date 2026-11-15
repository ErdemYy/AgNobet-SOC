import { describe, expect, it, vi } from "vitest";

import { apiRequest, CSRF_HEADER, isForbidden, isUnauthorized, parseRetryAfter, type ApiFailure } from "./api";
import { fetchSession, login, logout, mapLoginFailure, parseSession } from "./auth";

const USER = {
  id: "11111111-1111-1111-1111-111111111111",
  username: "analyst.one",
  display_name: "Analyst One",
  role: "analyst",
  is_active: true,
  created_at: "2026-11-14T10:00:00Z",
  last_login_at: null,
  password_changed_at: "2026-11-14T10:00:00Z",
};
const SESSION = {
  user: USER,
  csrf_token: "csrf-abc",
  idle_expires_at: "2026-11-14T10:30:00Z",
  absolute_expires_at: "2026-11-14T22:00:00Z",
};

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.fn(
    async () =>
      new Response(status === 204 ? null : JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json", ...headers },
      }),
  ) as unknown as typeof fetch & ReturnType<typeof vi.fn>;
}

const lastCall = (f: ReturnType<typeof respond>) => vi.mocked(f).mock.calls.at(-1)! as unknown as [string, RequestInit];

describe("parseSession", () => {
  it("accepts the API contract", () => {
    expect(parseSession(SESSION)?.user.role).toBe("analyst");
  });

  it.each([null, "x", {}, { ...SESSION, csrf_token: "" }, { ...SESSION, user: { ...USER, role: "root" } }, { ...SESSION, user: { ...USER, is_active: "yes" } }])(
    "rejects malformed payload %#",
    (value) => {
      expect(parseSession(value)).toBeNull();
    },
  );
});

describe("login", () => {
  it("posts credentials same-origin and returns the session", async () => {
    const f = respond(200, SESSION);
    const result = await login("  Analyst.One ", "pw-secret-123", { fetchImpl: f });
    expect(result).toMatchObject({ ok: true, session: { csrf_token: "csrf-abc" } });
    const [url, init] = lastCall(f);
    expect(url).toBe("/api/v1/auth/login");
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin", cache: "no-store" });
    expect(JSON.parse(init.body as string)).toEqual({ username: "Analyst.One", password: "pw-secret-123" });
  });

  it("maps 401 to ONE generic invalid_credentials error", async () => {
    const r = await login("a", "b", { fetchImpl: respond(401, { error: "invalid_credentials" }) });
    expect(r).toEqual({ ok: false, error: { kind: "invalid_credentials" } });
  });

  it("maps 429 and exposes the Retry-After seconds", async () => {
    const r = await login("a", "b", { fetchImpl: respond(429, { error: "too_many_attempts" }, { "Retry-After": "42" }) });
    expect(r).toEqual({ ok: false, error: { kind: "rate_limited", retryAfter: 42 } });
  });

  it("maps 429 without a usable Retry-After to retryAfter null", async () => {
    const r = await login("a", "b", { fetchImpl: respond(429, { error: "too_many_attempts" }, { "Retry-After": "soon" }) });
    expect(r).toEqual({ ok: false, error: { kind: "rate_limited", retryAfter: null } });
  });

  it("maps 503, 422, csrf_origin, unknown and network failures", async () => {
    expect(await login("a", "b", { fetchImpl: respond(503, { error: "auth_unavailable" }) })).toMatchObject({ error: { kind: "unavailable" } });
    expect(await login("a", "b", { fetchImpl: respond(422, { error: "validation_error", fields: ["body.username"] }) })).toMatchObject({
      error: { kind: "validation" },
    });
    expect(await login("a", "b", { fetchImpl: respond(403, { error: "csrf_origin" }) })).toMatchObject({ error: { kind: "origin" } });
    expect(await login("a", "b", { fetchImpl: respond(500, { error: "internal_error" }) })).toMatchObject({ error: { kind: "unknown" } });
    const down = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }) as unknown as typeof fetch;
    expect(await login("a", "b", { fetchImpl: down })).toEqual({ ok: false, error: { kind: "network" } });
  });

  it("treats a 200 with a malformed body as an unknown error, not a session", async () => {
    const r = await login("a", "b", { fetchImpl: respond(200, { hello: "world" }) });
    expect(r).toEqual({ ok: false, error: { kind: "unknown" } });
  });
});

describe("mapLoginFailure", () => {
  it("does not distinguish unknown user / wrong password / inactive account", () => {
    const f: ApiFailure = { kind: "api", status: 401, code: "invalid_credentials", retryAfter: null, fields: [] };
    expect(mapLoginFailure(f)).toEqual(mapLoginFailure({ ...f, code: "something_else" }));
  });
});

describe("session + logout + CSRF", () => {
  it("fetchSession reports 401 not_authenticated / session_expired as unauthorized", async () => {
    for (const code of ["not_authenticated", "session_expired"]) {
      const r = await fetchSession({ fetchImpl: respond(401, { error: code }) });
      expect(r.ok).toBe(false);
      if (!r.ok) {
        expect(isUnauthorized(r.failure)).toBe(true);
        expect(r.failure).toMatchObject({ kind: "api", code });
      }
    }
  });

  it("logout sends the CSRF header and accepts 204", async () => {
    const f = respond(204, null);
    const r = await logout("csrf-abc", { fetchImpl: f });
    expect(r.ok).toBe(true);
    const [url, init] = lastCall(f);
    expect(url).toBe("/api/v1/auth/logout");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>)[CSRF_HEADER]).toBe("csrf-abc");
  });
});

describe("apiRequest CSRF handling", () => {
  const parse = (v: unknown) => v;

  it.each(["POST", "PATCH", "DELETE", "PUT"] as const)("attaches X-CSRF-Token on %s", async (method) => {
    const f = respond(200, { ok: true });
    await apiRequest("/api/v1/x", { method, csrfToken: "tok", parse, fetchImpl: f });
    expect((lastCall(f)[1].headers as Record<string, string>)[CSRF_HEADER]).toBe("tok");
  });

  it("does not attach it on GET", async () => {
    const f = respond(200, { ok: true });
    await apiRequest("/api/v1/x", { csrfToken: "tok", parse, fetchImpl: f });
    expect((lastCall(f)[1].headers as Record<string, string>)[CSRF_HEADER]).toBeUndefined();
  });

  it("sends a JSON body with a content type only when there is one", async () => {
    const f = respond(200, { ok: true });
    await apiRequest("/api/v1/x", { method: "POST", body: { a: 1 }, csrfToken: "t", parse, fetchImpl: f });
    const init = lastCall(f)[1];
    expect(init.body).toBe('{"a":1}');
    expect((init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });

  it("separates 403 forbidden from CSRF rejections", async () => {
    const forbidden = await apiRequest("/api/v1/x", { parse, fetchImpl: respond(403, { error: "forbidden" }) });
    const csrf = await apiRequest("/api/v1/x", { parse, fetchImpl: respond(403, { error: "csrf_failed" }) });
    expect(!forbidden.ok && isForbidden(forbidden.failure)).toBe(true);
    expect(!csrf.ok && isForbidden(csrf.failure)).toBe(false);
  });

  it("returns the field list from a 422", async () => {
    const r = await apiRequest("/api/v1/x", { parse, fetchImpl: respond(422, { error: "validation_error", fields: ["body.name", 7] }) });
    expect(r).toMatchObject({ ok: false, failure: { kind: "api", status: 422, fields: ["body.name"] } });
  });
});

describe("parseRetryAfter", () => {
  it.each([
    ["30", 30],
    [" 5 ", 5],
    ["0", null],
    ["-3", null],
    ["1.5", null],
    ["abc", null],
    ["999999", null],
    [null, null],
  ])("%s -> %s", (input, expected) => {
    expect(parseRetryAfter(input)).toBe(expected);
  });
});
