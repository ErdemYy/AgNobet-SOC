import { expect, request as pwRequest, test } from "@playwright/test";

import { account } from "./accounts";
import { apiFetch, openMenu, overflow, randomPassword, signIn, uniqueName, VIEWPORTS, watchCsp, expectRecordLayout } from "./helpers";

/**
 * Authentication, RBAC, administration and CSP against the REAL stack
 * (Next on :3000 -> rewrite -> FastAPI -> Postgres/Redis). No network mocking.
 */

const GENERIC_ERROR = "Kullanıcı adı veya şifre hatalı.";

test.describe("anonymous access", () => {
  for (const path of ["/telemetry", "/sensors", "/admin/users", "/admin/audit"]) {
    test(`${path} redirects to /login with a safe next`, async ({ page }) => {
      await page.goto(path);
      await expect(page).toHaveURL(new RegExp(`/login\\?next=${encodeURIComponent(path)}$`));
      await expect(page.getByTestId("login-form")).toBeVisible();
    });
  }

  test("the login page is admin-managed: no sign-up, no password-reset link", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Nöbete başla.");
    await expect(page.getByTestId("login-admin-managed")).toContainText("yönetici");
    await expect(page.getByRole("link", { name: /kayıt ol|sign up|şifremi unuttum|forgot/i })).toHaveCount(0);
    await expect(page.getByLabel(/beni hatırla|remember me/i)).toHaveCount(0);
    await expect(page.getByTestId("login-username")).toHaveAttribute("autocomplete", "username");
    await expect(page.getByTestId("login-password")).toHaveAttribute("autocomplete", "current-password");
  });

  test("API data is not reachable without a session", async ({ request }) => {
    for (const path of ["/api/v1/telemetry/summary", "/api/v1/sensors", "/api/v1/admin/users", "/api/v1/auth/session"]) {
      const res = await request.get(path);
      expect(res.status(), path).toBe(401);
    }
  });

  test("a malicious next parameter never leaves the site after login", async ({ page,baseURL }) => {
    const creds = account("analyst");
    await page.goto(`/login?next=${encodeURIComponent("//evil.example")}`);
    await page.getByTestId("login-username").fill(creds.username);
    await page.getByTestId("login-password").fill(creds.password);
    await page.getByTestId("login-submit").click();
    await expect(page).toHaveURL(`${baseURL}/command-center`, { timeout: 20_000 });
  });

  test("an authenticated visitor on /login is sent on to next", async ({ page }) => {
    await signIn(page, "analyst");
    await page.goto("/login?next=%2Fsensors");
    await expect(page).toHaveURL(/\/sensors$/);
  });
});

test.describe("login", () => {
  test("wrong password shows one generic message (same as an unknown user)", async ({ page }) => {
    const creds = account("analyst");
    await page.goto("/login");
    await page.getByTestId("login-username").fill(creds.username);
    await page.getByTestId("login-password").fill("definitely-not-the-password");
    await page.getByTestId("login-submit").click();
    const first = await page.getByTestId("login-error").innerText();
    expect(first).toBe(GENERIC_ERROR);
    await expect(page.getByTestId("login-password")).toHaveValue("");
    await expect(page).toHaveURL(/\/login/);

    await page.getByTestId("login-username").fill("e2e-no-such-user-zzz");
    await page.getByTestId("login-password").fill("definitely-not-the-password");
    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("login-error")).toHaveText(GENERIC_ERROR);
  });

  test("client-side validation requires both fields", async ({ page }) => {
    await page.goto("/login");
    await page.getByTestId("login-submit").click();
    await expect(page.getByText("Bu alan zorunludur.")).toHaveCount(2);
    await expect(page).toHaveURL(/\/login/);
  });

  test("password show/hide toggle", async ({ page }) => {
    await page.goto("/login");
    const input = page.getByTestId("login-password");
    await expect(input).toHaveAttribute("type", "password");
    await page.getByRole("button", { name: "Şifreyi göster" }).click();
    await expect(input).toHaveAttribute("type", "text");
    await page.getByRole("button", { name: "Şifreyi gizle" }).click();
    await expect(input).toHaveAttribute("type", "password");
  });

  test("the expired-session banner is shown for reason=expired", async ({ page }) => {
    await page.goto("/login?reason=expired&next=%2Fsensors");
    await expect(page.getByTestId("login-expired")).toContainText("süresi doldu");
  });

  test("the login page switches to English", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/login");
    await page.getByRole("button", { name: "English" }).first().click();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Start your watch.");
    await expect(page.getByTestId("login-submit")).toHaveText("Sign in");
  });

  test("admin signs in and sees real telemetry rows, name and role", async ({ page }) => {
    await signIn(page, "admin");
    await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("event-row").first()).toBeVisible({ timeout: 20_000 });
    await page.setViewportSize({ width: 1440, height: 900 });
    // The sections are in the bar; the account and the remaining pages are in one menu, closed until it is opened.
    for (const id of ["nav-status", "nav-analysis", "nav-admin"]) await expect(page.locator(`[data-testid=${id}]:visible`)).toHaveCount(1);
    await expect(page.getByTestId("app-navigation")).toBeHidden();
    await openMenu(page);
    await expect(page.getByTestId("user-name")).toHaveText("E2E Admin");
    await expect(page.getByTestId("role-badge").first()).toHaveText(/admin|yönetici/i);
    await page.keyboard.press("Escape");
    // The pages of a section are tabs under the bar.
    await page.getByTestId("nav-admin").click();
    await expect(page).toHaveURL(/\/admin\/users$/);
    await page.getByTestId("view-audit").click();
    await expect(page).toHaveURL(/\/admin\/audit$/);
  });
});

test.describe("analyst (read-only)", () => {
  test("has no admin navigation and cannot open /admin pages", async ({ page }) => {
    await signIn(page, "analyst");
    await page.setViewportSize({ width: 1440, height: 900 });
    await openMenu(page);
    await expect(page.getByTestId("role-badge").first()).toHaveText(/analist/i);
    await expect(page.locator("[data-testid=nav-status]:visible")).toHaveCount(1);
    await expect(page.locator("[data-testid=nav-analysis]:visible")).toHaveCount(1);
    await expect(page.getByTestId("nav-admin")).toHaveCount(0);
    await expect(page.getByTestId("nav-users")).toHaveCount(0);
    await expect(page.getByTestId("nav-audit")).toHaveCount(0);
    // The introduction is there for every role.
    await expect(page.locator("[data-testid=nav-welcome]:visible")).toHaveCount(1);

    for (const path of ["/admin/users", "/admin/audit"]) {
      await page.goto(path);
      await expect(page.getByTestId("forbidden")).toBeVisible();
      await expect(page.getByTestId("forbidden")).toContainText("erişim yetkiniz yok");
      await expect(page.getByTestId("users-table")).toHaveCount(0);
      await expect(page.getByTestId("audit-table")).toHaveCount(0);
      await expect(page.getByTestId("create-user-form")).toHaveCount(0);
    }
  });

  test("the API itself denies admin endpoints (403), even from the page", async ({ page }) => {
    await signIn(page, "analyst");
    expect((await apiFetch(page, "/api/v1/admin/users")).status).toBe(403);
    expect((await apiFetch(page, "/api/v1/admin/audit")).status).toBe(403);
    const denied = await apiFetch(page, "/api/v1/admin/sensors", {
      method: "POST",
      body: { name: "e2e-should-not-exist", kind: "zeek", mode: "remote" },
    });
    expect(denied.status).toBe(403);
    // Reads that analysts are allowed to do still work.
    expect((await apiFetch(page, "/api/v1/sensors")).status).toBe(200);
  });

  test("telemetry is visible; sensors list has no admin controls", async ({ page }) => {
    await signIn(page, "analyst");
    await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("event-row").first()).toBeVisible({ timeout: 20_000 });

    await page.goto("/sensors");
    await expect(page.getByTestId("sensors-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("sensor-row").first()).toBeVisible();
    await expect(page.getByTestId("sensor-register")).toHaveCount(0);
    await expect(page.getByTestId("sensor-toggle-enabled")).toHaveCount(0);
    await expect(page.getByTestId("sensor-toggle-visible")).toHaveCount(0);

    // Detail page: evidence timestamps are labelled; no edit button.
    await page.getByTestId("sensor-name-link").first().click();
    await expect(page.getByTestId("sensor-detail-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("sensor-last-activity")).toBeVisible();
    await expect(page.getByTestId("sensor-last-traffic")).toBeVisible();
    await expect(page.getByText("Son etkinlik").first()).toBeVisible();
    await expect(page.getByText("Son trafik").first()).toBeVisible();
    await expect(page.getByTestId("sensor-edit")).toHaveCount(0);
  });
});

test.describe("admin: users", () => {
  test("creates a user and deactivates them (deactivated accounts cannot sign in)", async ({ page, browser }) => {
    // Three real sign-ins plus a user creation = four Argon2id hashes.
    test.slow();
    const username = uniqueName("user");
    const password = randomPassword();
    await signIn(page, "admin", "/admin/users");
    await expect(page.getByTestId("users-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });

    await expect(page.getByTestId("password-policy")).toContainText("En az 12");
    await page.getByTestId("new-username").fill(username);
    await page.getByTestId("new-display-name").fill("E2E Created User");
    await page.getByTestId("new-role").selectOption("analyst");
    await page.getByTestId("new-password").fill(password);
    await page.getByTestId("create-user-submit").click();
    await expect(page.getByTestId("create-user-success")).toContainText(username);
    await expect(page.getByTestId("new-password")).toHaveValue("");

    const row = page.locator(`[data-testid=user-row][data-username="${username}"]`);
    await expect(row).toBeVisible();
    await expect(row.getByTestId("user-status")).toHaveAttribute("data-value", "active");

    // The new account works...
    const other = await browser.newContext();
    const otherPage = await other.newPage();
    await otherPage.goto("/login");
    await otherPage.getByTestId("login-username").fill(username);
    await otherPage.getByTestId("login-password").fill(password);
    await otherPage.getByTestId("login-submit").click();
    // UI-03: a new account's first sign-in opens the introduction; it can be left at once.
    await expect(otherPage).toHaveURL(/\/welcome\?step=1$/, { timeout: 20_000 });
    await otherPage.getByTestId("welcome-later").click();
    await expect(otherPage).toHaveURL(/\/command-center$/, { timeout: 20_000 });

    // ...until an admin deactivates it (confirmation required).
    await row.getByTestId("user-toggle").click();
    await expect(page.getByTestId("user-action-dialog")).toContainText("tüm oturumları hemen kapatılır");
    await page.getByTestId("action-confirm").click();
    await expect(page.getByTestId("users-notice")).toContainText("devre dışı bırakıldı");
    await expect(row.getByTestId("user-status")).toHaveAttribute("data-value", "inactive");

    // Their open session was revoked server-side...
    expect((await apiFetch(otherPage, "/api/v1/auth/session")).status).toBe(401);
    await other.close();

    // ...and signing in again gives the same generic error.
    const again = await browser.newContext();
    const againPage = await again.newPage();
    await againPage.goto("/login");
    await againPage.getByTestId("login-username").fill(username);
    await againPage.getByTestId("login-password").fill(password);
    await againPage.getByTestId("login-submit").click();
    await expect(againPage.getByTestId("login-error")).toHaveText(GENERIC_ERROR);
    await again.close();
  });

  test("duplicate usernames and weak passwords are rejected with clear messages", async ({ page }) => {
    await signIn(page, "admin", "/admin/users");
    await expect(page.getByTestId("users-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    const creds = account("analyst");

    await page.getByTestId("new-username").fill(creds.username);
    await page.getByTestId("new-display-name").fill("Dup");
    await page.getByTestId("new-password").fill(randomPassword());
    await page.getByTestId("create-user-submit").click();
    await expect(page.getByTestId("create-user-error")).toContainText("zaten alınmış");

    await page.getByTestId("new-username").fill(uniqueName("weak"));
    await page.getByTestId("new-password").fill("short");
    await page.getByTestId("create-user-submit").click();
    await expect(page.getByText("Şifre ilkesine uymuyor.")).toBeVisible();
  });

  test("self-targeting admin actions carry an explicit warning and can be cancelled", async ({ page }) => {
    await signIn(page, "admin", "/admin/users");
    await expect(page.getByTestId("users-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    const me = account("admin").username;
    const row = page.locator(`[data-testid=user-row][data-username="${me}"]`);
    await expect(row).toContainText("(siz)");
    await row.getByTestId("user-toggle").click();
    // Self-targeting actions carry an explicit warning before anything is sent.
    await expect(page.getByTestId("self-warning")).toBeVisible();
    await page.getByRole("button", { name: "Vazgeç" }).click();
    await expect(page.getByTestId("user-action-dialog")).toHaveCount(0);
    await expect(row.getByTestId("user-status")).toHaveAttribute("data-value", "active");
  });
});

test.describe("admin: sensors", () => {
  test("registers a remote sensor (status 'registered', no ingestion path) and disables it", async ({ page }) => {
    const name = uniqueName("sensor");
    await signIn(page, "admin", "/sensors");
    await expect(page.getByTestId("sensors-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });

    await page.getByTestId("sensor-name").fill(name);
    await page.getByTestId("sensor-kind").selectOption("zeek");
    await page.getByTestId("sensor-mode").selectOption("remote");
    await page.getByLabel("Ana makine adı").fill("edge-sensor.lab.example");
    await page.getByLabel("Ağ kapsamı (CIDR)").fill("10.77.0.0/16");
    await page.getByTestId("sensor-submit").click();
    await expect(page.getByTestId("sensor-form-saved")).toContainText(name);

    const row = page.locator(`[data-testid=sensor-row][data-sensor-name="${name}"]`);
    await expect(row).toBeVisible();
    await expect(row.getByTestId("sensor-status")).toHaveAttribute("data-value", "registered");
    await expect(row.getByTestId("sensor-status")).toHaveText("Kayıtlı");
    await expect(row.getByTestId("sensor-reason")).toContainText("Genel uzak veri alımı kapalı");
    // A registered sensor is never presented as connected / active.
    await expect(row).not.toContainText(/aktif|bağlı|canlı/i);

    // Detail page: remote note + evidence timestamps are empty ("Hiç").
    await row.getByTestId("sensor-name-link").click();
    await expect(page.getByTestId("sensor-detail-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.getByTestId("sensor-remote-note")).toContainText("Genel uzak alım kapalı");
    await expect(page.getByTestId("sensor-last-activity")).toContainText("Hiç");
    await expect(page.getByTestId("sensor-last-traffic")).toContainText("Hiç");
    await expect(page.getByTestId("sensor-observations")).toContainText("0");

    // Admin edit: change the description.
    await page.getByTestId("sensor-edit").click();
    await page.getByLabel("Açıklama").fill("created by the e2e suite");
    await page.getByTestId("sensor-submit").click();
    await expect(page.getByText("created by the e2e suite")).toBeVisible();

    // Disable from the list (with confirmation).
    await page.getByRole("link", { name: /Veri kaynaklarına dön/ }).click();
    const again = page.locator(`[data-testid=sensor-row][data-sensor-name="${name}"]`);
    await expect(again).toBeVisible({ timeout: 20_000 });
    await again.getByTestId("sensor-toggle-enabled").click();
    await expect(page.getByTestId("sensor-disable-dialog")).toBeVisible();
    await page.getByTestId("sensor-disable-confirm").click();
    await expect(again.getByTestId("sensor-status")).toHaveAttribute("data-value", "disabled", { timeout: 20_000 });
    await expect(again.getByTestId("sensor-reason")).toContainText("devre dışı bıraktı");
  });

  test("a second offline_pcap sensor of the same kind is rejected as a conflict", async ({ page }) => {
    await signIn(page, "admin", "/sensors");
    await expect(page.getByTestId("sensors-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await page.getByTestId("sensor-name").fill(uniqueName("dup-offline"));
    await page.getByTestId("sensor-kind").selectOption("suricata");
    await page.getByTestId("sensor-mode").selectOption("offline_pcap");
    await page.getByTestId("sensor-submit").click();
    await expect(page.getByTestId("sensor-form-error")).toContainText("zaten");
  });
});

test.describe("admin: audit log", () => {
  test("lists auth.login events, filters by action prefix and outcome, and paginates", async ({ page }) => {
    await signIn(page, "admin", "/admin/audit");
    await expect(page.getByTestId("audit-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await expect(page.locator("[data-testid=audit-row][data-action='auth.login']").first()).toBeVisible();
    await expect(page.getByTestId("audit-summary")).toContainText("/");

    await page.getByTestId("audit-filter-action").selectOption("auth");
    await expect(page.getByTestId("audit-state")).toHaveAttribute("data-state", "ready");
    await expect(page.locator("[data-testid=audit-row][data-action='auth.login']").first()).toBeVisible();
    // Auto-retrying: the previous (unfiltered) rows stay rendered until the
    // filtered response arrives, so a one-shot read could see stale rows.
    await expect(page.locator("[data-testid=audit-row]:not([data-action^='auth.'])")).toHaveCount(0);
    expect(await page.locator("[data-testid=audit-row]").count()).toBeGreaterThan(0);

    await page.getByTestId("audit-filter-outcome").selectOption("success");
    await expect(page.locator("[data-testid=audit-row][data-outcome='failure']")).toHaveCount(0);
    await expect(page.locator("[data-testid=audit-row][data-outcome='success']").first()).toBeVisible();

    // Details are key/value pairs and the actor is mapped to a username.
    const row = page.locator("[data-testid=audit-row][data-action='auth.login']").first();
    await expect(row.getByTestId("audit-actor")).not.toHaveText("");
    await row.getByTestId("audit-details").locator("summary").click();
    await expect(row.getByTestId("audit-details").locator("dt").first()).toBeVisible();

    await page.getByTestId("audit-reset").click();
    await expect(page.getByTestId("audit-state")).toHaveAttribute("data-state", "ready");
    const next = page.getByTestId("audit-next");
    if (await next.isEnabled()) {
      await next.click();
      await expect(page.getByTestId("audit-prev")).toBeEnabled();
      await expect(page.getByTestId("audit-row").first()).toBeVisible({ timeout: 20_000 });
    }
  });

  test("failed logins are recorded as failures without any secret", async ({ page, browser }) => {
    const ctx = await browser.newContext();
    const anon = await ctx.newPage();
    const creds = account("analyst");
    await anon.goto("/login");
    await anon.getByTestId("login-username").fill(creds.username);
    await anon.getByTestId("login-password").fill("a-wrong-password-for-audit");
    await anon.getByTestId("login-submit").click();
    await expect(anon.getByTestId("login-error")).toBeVisible();
    await ctx.close();

    await signIn(page, "admin", "/admin/audit");
    await page.getByTestId("audit-filter-outcome").selectOption("failure");
    await expect(page.locator("[data-testid=audit-row][data-action='auth.login'][data-outcome='failure']").first()).toBeVisible({ timeout: 20_000 });
    const text = await page.getByTestId("audit-table").innerText();
    expect(text).not.toContain("a-wrong-password-for-audit");
    expect(text).not.toContain(creds.password);
  });
});

test.describe("session lifecycle", () => {
  test("logout ends the session: protected pages redirect, the old cookie is dead server-side", async ({ page, baseURL }) => {
    await signIn(page, "analyst");
    const cookies = await page.context().cookies();
    const session = cookies.find((c) => c.name === "__Host-agnobet_session");
    expect(session, "session cookie").toBeDefined();
    expect(session!.httpOnly).toBe(true);
    expect(session!.secure).toBe(true);
    expect(session!.sameSite).toBe("Strict");
    // JS can never read it.
    expect(await page.evaluate(() => document.cookie)).not.toContain("agnobet_session");

    await page.setViewportSize({ width: 1440, height: 900 });
    await openMenu(page);
    await page.getByRole("button", { name: "Çıkış yap" }).click();
    await expect(page).toHaveURL(/\/login$/, { timeout: 20_000 });
    await expect(page.getByTestId("login-form")).toBeVisible();

    // Back button: the protected page is not restored from a cache, it is redirected to login.
    await page.goBack();
    await expect(page).toHaveURL(/\/login\?next=%2Ftelemetry$/, { timeout: 20_000 });
    await expect(page.getByTestId("telemetry-state")).toHaveCount(0);
    await expect(page.getByTestId("event-row")).toHaveCount(0);
    // Visiting a protected page directly is redirected as well.
    await page.goto("/sensors");
    await expect(page).toHaveURL(/\/login\?next=%2Fsensors$/);

    // Replaying the old cookie value is rejected by the API.
    const replay = await pwRequest.newContext({
      baseURL: baseURL!,
      extraHTTPHeaders: { Cookie: `__Host-agnobet_session=${session!.value}` },
    });
    expect((await replay.get("/api/v1/auth/session")).status()).toBe(401);
    expect((await replay.get("/api/v1/telemetry/summary")).status()).toBe(401);
    expect((await replay.get("/api/v1/sensors")).status()).toBe(401);
    await replay.dispose();
  });

  test("CSRF: a state-changing request without the token or a trusted Origin is refused", async ({ page }) => {
    await signIn(page, "admin", "/sensors");
    await expect(page.getByTestId("sensors-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    // From the page: same-origin Origin header is added by the browser, but no CSRF token.
    const noToken = await apiFetch(page, "/api/v1/admin/sensors", { method: "POST", body: { name: "e2e-csrf-probe", kind: "zeek", mode: "remote" } });
    expect(noToken.status).toBe(403);
    expect((noToken.body as { error: string }).error).toBe("csrf_failed");
  });

  test("a vanished session turns the page into the expired state with a login link", async ({ page }) => {
    await signIn(page, "analyst", "/sensors");
    await expect(page.getByTestId("sensors-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    await page.context().clearCookies();
    await page.getByTestId("sensors-refresh").click();
    await expect(page.getByTestId("session-expired")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("sensor-row")).toHaveCount(0);
    await expect(page.getByTestId("session-expired-login")).toHaveAttribute("href", "/login?next=%2Fsensors&reason=expired");
    await page.getByTestId("session-expired-login").click();
    await expect(page.getByTestId("login-expired")).toBeVisible();
  });
});

test.describe("Content-Security-Policy", () => {
  test("every page ships a nonce CSP and raises no CSP violations", async ({ page }) => {
    const violations = watchCsp(page);
    let cspHeader = "";

    page.on("response", (res) => {
      if (res.request().resourceType() === "document" && res.url().endsWith("/login")) cspHeader = res.headers()["content-security-policy"] ?? "";
    });
    await page.goto("/login");
    await expect(page.getByTestId("login-form")).toBeVisible();
    expect(cspHeader).toMatch(/script-src 'self' 'nonce-[A-Za-z0-9+/=]+' 'strict-dynamic'(?!.*unsafe-eval)/);
    expect(cspHeader).not.toMatch(/script-src[^;]*unsafe-inline/);
    expect(cspHeader).not.toContain("upgrade-insecure-requests");

    // Every <script> in the document carries the request nonce.
    const scripts = await page.evaluate(() => Array.from(document.querySelectorAll("script")).map((s) => ({ src: s.src, nonce: s.nonce || s.getAttribute("nonce") })));
    expect(scripts.length).toBeGreaterThan(0);
    for (const s of scripts) expect(s.nonce, s.src || "inline script").toBeTruthy();

    // A nonce is fresh per request.
    const nonceA = /'nonce-([^']+)'/.exec(cspHeader)?.[1];
    await page.reload();
    expect(cspHeader).toContain("nonce-");
    expect(/'nonce-([^']+)'/.exec(cspHeader)?.[1]).not.toBe(nonceA);

    await signIn(page, "admin");
    await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    for (const path of ["/sensors", "/admin/users", "/admin/audit", "/"]) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
    }
    await page.goto("/sensors");
    await page.getByTestId("sensor-name-link").first().click();
    await expect(page.getByTestId("sensor-detail-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
    expect(violations, violations.join("\n")).toEqual([]);
  });

  // Code passed to page.evaluate runs through the DevTools protocol, which
  // Chromium exempts from CSP, so injecting a <script> from there proves
  // nothing. These checks make the *page* execute the injected code and use
  // the browser's own violation reports as evidence.
  test("an injected inline script is blocked by the policy", async ({ page }) => {
    await page.goto("/login");
    const csp = (await page.request.get("/login")).headers()["content-security-policy"] ?? "";
    expect(csp).toContain("'strict-dynamic'");

    // 1. Parser-inserted inline script without the nonce, under the real policy.
    await page.route("**/__csp-probe", (route) =>
      route.fulfill({
        status: 200,
        headers: { "content-type": "text/html", "content-security-policy": csp },
        body: "<!doctype html><title>probe</title><script>window.__injected = true</script>",
      }),
    );
    const violations = watchCsp(page);
    await page.goto("/__csp-probe");
    expect(await page.evaluate(() => (window as unknown as { __injected?: boolean }).__injected === true)).toBe(false);
    expect(violations.some((v) => /inline script/i.test(v))).toBe(true);

    // 2. Inline event handlers and string-to-code on the real login page.
    await page.goto("/login");
    const outcome = await page.evaluate(async () => {
      const w = window as unknown as { __handler?: boolean; __timer?: boolean };
      const reported: string[] = [];
      document.addEventListener("securitypolicyviolation", (e) => reported.push(e.violatedDirective));
      w.__handler = false;
      w.__timer = false;
      const img = document.createElement("img");
      img.setAttribute("onerror", "window.__handler = true");
      img.src = "data:image/png;base64,invalid";
      document.body.appendChild(img);
      // A string timer is evaluated by the page itself (subject to CSP).
      (setTimeout as unknown as (code: string, ms: number) => number)("window.__timer = true", 0);
      await new Promise((r) => setTimeout(r, 300));
      return { handler: w.__handler, timer: w.__timer, reported };
    });
    expect(outcome.handler).toBe(false);
    expect(outcome.timer).toBe(false);
    expect(outcome.reported).toEqual(expect.arrayContaining(["script-src-attr", "script-src"]));
  });
});

test.describe("responsive layout (no horizontal overflow, cards on mobile)", () => {
  for (const vp of VIEWPORTS) {
    test(`/login at ${vp.width}px`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto("/login");
      await expect(page.getByTestId("login-form")).toBeVisible();
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `test-results/screens/login-${vp.width}.png`, fullPage: true });
    });

    test(`/telemetry /sensors /admin/users /admin/audit at ${vp.width}px`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await signIn(page, "admin");
      await expect(page.getByTestId("telemetry-state")).toHaveAttribute("data-state", "ready", { timeout: 20_000 });
      expect(await overflow(page)).toBeLessThanOrEqual(0);

      await page.goto("/sensors");
      await expect(page.getByTestId("sensor-row").first()).toBeVisible({ timeout: 20_000 });
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `test-results/screens/sensors-${vp.width}.png`, fullPage: true });
      await expectRecordLayout(page);

      await page.goto("/admin/users");
      await expect(page.getByTestId("user-row").first()).toBeVisible({ timeout: 20_000 });
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `test-results/screens/admin-users-${vp.width}.png`, fullPage: true });

      await page.goto("/admin/audit");
      await expect(page.getByTestId("audit-row").first()).toBeVisible({ timeout: 20_000 });
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `test-results/screens/admin-audit-${vp.width}.png`, fullPage: true });
    });
  }

  test("the mobile menu shows the authorised modules and sign-out", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await signIn(page, "analyst");
    const more = await openMenu(page);
    const menu = page.getByTestId("app-navigation");
    await expect(menu).toBeVisible();
    await expect(menu).toContainText("E2E Analyst");
    await expect(page.getByTestId("nav-sensors")).toBeVisible();
    await expect(page.getByRole("link", { name: "Kullanıcılar" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Çıkış yap" }).last()).toBeVisible();
    await page.screenshot({ path: "test-results/screens/menu-analyst-375.png" });
    await page.keyboard.press("Escape");
    await expect(menu).toBeHidden();
    await expect(more).toBeFocused();
  });
});
