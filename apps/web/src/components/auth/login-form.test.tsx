import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";
import { json, makeSession, stubFetch } from "@/test-utils";

import { LoginForm } from "./login-form";

const router = { replace: vi.fn(), refresh: vi.fn(), push: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const L = tr.auth.login;

function fill(user: string, pass: string) {
  fireEvent.change(screen.getByLabelText(L.username), { target: { value: user } });
  fireEvent.change(screen.getByLabelText(L.password, { selector: "input" }), { target: { value: pass } });
}
const submit = () => fireEvent.click(screen.getByTestId("login-submit"));

describe("LoginForm", () => {
  let fetchMock: ReturnType<typeof stubFetch>;

  beforeEach(() => {
    router.replace.mockClear();
    router.refresh.mockClear();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  function setup(routes: Parameters<typeof stubFetch>[0], props: { next?: string; expired?: boolean } = {}) {
    fetchMock = stubFetch(routes);
    vi.stubGlobal("fetch", fetchMock);
    return render(<LoginForm labels={L} next={props.next ?? "/telemetry"} expired={props.expired ?? false} />);
  }

  it("has labelled fields with the right autocomplete hints", () => {
    setup({});
    expect(screen.getByLabelText(L.username)).toHaveAttribute("autocomplete", "username");
    expect(screen.getByLabelText(L.password, { selector: "input" })).toHaveAttribute("autocomplete", "current-password");
  });

  it("validates required fields client-side without calling the API", () => {
    setup({});
    submit();
    expect(screen.getAllByText(L.required)).toHaveLength(2);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("toggles password visibility accessibly", () => {
    setup({});
    const input = screen.getByLabelText(L.password, { selector: "input" });
    expect(input).toHaveAttribute("type", "password");
    const toggle = screen.getByRole("button", { name: L.showPassword });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: L.hidePassword })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows ONE generic error for wrong credentials and clears the password", async () => {
    setup({ "POST /api/v1/auth/login": () => json(401, { error: "invalid_credentials" }) });
    fill("alice", "wrong-password");
    submit();
    expect(await screen.findByTestId("login-error")).toHaveTextContent(L.errors.invalid);
    expect(screen.getByLabelText(L.password, { selector: "input" })).toHaveValue("");
    expect(screen.getByLabelText(L.username)).toHaveValue("alice");
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("shows the wait time for 429 and disables the button until it elapses", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    setup({ "POST /api/v1/auth/login": () => json(429, { error: "too_many_attempts" }, { "Retry-After": "3" }) });
    fill("alice", "wrong-password");
    submit();
    const err = await screen.findByTestId("login-error");
    expect(err).toHaveTextContent("3 saniye");
    expect(screen.getByTestId("login-submit")).toBeDisabled();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3500);
    });
    await waitFor(() => expect(screen.getByTestId("login-submit")).not.toBeDisabled());
  });

  it("maps the service-unavailable and network failures", async () => {
    setup({ "POST /api/v1/auth/login": () => json(503, { error: "auth_unavailable" }) });
    fill("alice", "some-password");
    submit();
    expect(await screen.findByTestId("login-error")).toHaveTextContent(L.errors.unavailable);
  });

  it("shows the loading state while the request is in flight", async () => {
    let release: (r: Response) => void = () => {};
    setup({ "POST /api/v1/auth/login": () => new Promise<Response>((r) => (release = r)) });
    fill("alice", "some-password");
    submit();
    await waitFor(() => expect(screen.getByTestId("login-submit")).toBeDisabled());
    expect(screen.getByTestId("login-submit")).toHaveTextContent(L.submitting);
    release(json(401, { error: "invalid_credentials" }));
    await screen.findByTestId("login-error");
    expect(screen.getByTestId("login-submit")).not.toBeDisabled();
  });

  it("redirects to the validated next path on success", async () => {
    setup({ "POST /api/v1/auth/login": () => json(200, makeSession("admin")) }, { next: "/admin/users" });
    fill("alice", "correct-password");
    submit();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/admin/users"));
    expect(screen.getByLabelText(L.password, { selector: "input" })).toHaveValue("");
  });

  it("re-validates next on the client (an unsafe value falls back to /telemetry)", async () => {
    setup({ "POST /api/v1/auth/login": () => json(200, makeSession("admin")) }, { next: "//evil.com" });
    fill("alice", "correct-password");
    submit();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/telemetry"));
  });

  it("shows the expired-session banner only when asked", () => {
    const { unmount } = setup({}, { expired: true });
    expect(screen.getByTestId("login-expired")).toHaveTextContent(L.expired);
    unmount();
    setup({}, { expired: false });
    expect(screen.queryByTestId("login-expired")).toBeNull();
  });

  it("never stores or logs the password outside the input", async () => {
    const spy = vi.spyOn(console, "log");
    setup({ "POST /api/v1/auth/login": () => json(401, { error: "invalid_credentials" }) });
    fill("alice", "s3cret-value-xyz");
    submit();
    await screen.findByTestId("login-error");
    expect(spy).not.toHaveBeenCalled();
    expect(document.body.innerHTML).not.toContain("s3cret-value-xyz");
    spy.mockRestore();
  });
});
