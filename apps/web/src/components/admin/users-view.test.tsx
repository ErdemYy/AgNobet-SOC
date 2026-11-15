import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";
import { headerOf, json, makeUser, renderWithSession, stubFetch } from "@/test-utils";

import { CreateUserForm } from "./create-user-form";
import { UsersView } from "./users-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/users" }));

const U = tr.admin.users;
const me = makeUser("admin");
const other = makeUser("analyst", { id: "00000000-0000-4000-8000-0000000000c3", username: "bob.analyst", display_name: "Bob" });

function ui(routes: Parameters<typeof stubFetch>[0]) {
  const f = stubFetch({ "GET /api/v1/admin/users": () => json(200, { items: [me, other] }), ...routes });
  renderWithSession(<UsersView labels={U} roleLabels={tr.auth.roles} />, "admin", f as unknown as typeof fetch);
  return f;
}

const rowOf = async (username: string) => {
  const rows = await screen.findAllByTestId("user-row");
  return rows.find((r) => r.getAttribute("data-username") === username)!;
};

describe("UsersView", () => {
  it("lists the users and marks the current account", async () => {
    ui({});
    const mine = await rowOf(me.username);
    expect(mine).toHaveTextContent(`(${U.you})`);
    expect(within(await rowOf(other.username)).getByTestId("user-status")).toHaveTextContent(U.active);
  });

  it("deactivating needs a confirmation and warns about session revocation", async () => {
    const f = ui({ "PATCH /api/v1/admin/users/00000000-0000-4000-8000-0000000000c3": () => json(200, { ...other, is_active: false }) });
    fireEvent.click(within(await rowOf(other.username)).getByTestId("user-toggle"));
    const dialog = screen.getByTestId("user-action-dialog");
    expect(dialog).toHaveTextContent("tüm oturumları hemen kapatılır");
    expect(f.mock.calls.some(([, i]) => i?.method === "PATCH")).toBe(false);
    fireEvent.click(screen.getByTestId("action-confirm"));
    await waitFor(() => expect(screen.getByTestId("users-notice")).toHaveTextContent(U.results.deactivated));
    const patch = f.mock.calls.find(([, i]) => i?.method === "PATCH")!;
    expect(JSON.parse(patch[1]!.body as string)).toEqual({ is_active: false });
    expect(headerOf(patch[1], "X-CSRF-Token")).toBe("csrf-admin");
  });

  it("shows the last_admin error clearly and keeps the dialog open", async () => {
    ui({ "PATCH /api/v1/admin/users/00000000-0000-4000-8000-0000000000a1": () => json(409, { error: "last_admin" }) });
    fireEvent.click(within(await rowOf(me.username)).getByTestId("user-toggle"));
    expect(screen.getByTestId("self-warning")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("action-confirm"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(U.errors.last_admin);
    expect(screen.getByTestId("user-action-dialog")).toBeInTheDocument();
  });

  it("changing a role asks for confirmation before PATCHing the role", async () => {
    const f = ui({ "PATCH /api/v1/admin/users/00000000-0000-4000-8000-0000000000c3": () => json(200, { ...other, role: "admin" }) });
    fireEvent.change(within(await rowOf(other.username)).getByTestId("user-role-select"), { target: { value: "admin" } });
    expect(screen.getByTestId("user-action-dialog")).toHaveTextContent(U.confirm.roleTitle);
    expect(f.mock.calls.some(([, i]) => i?.method === "PATCH")).toBe(false);
    fireEvent.click(screen.getByTestId("action-confirm"));
    await waitFor(() => expect(screen.getByTestId("users-notice")).toHaveTextContent(U.results.roleChanged));
  });

  it("password reset validates the policy locally before calling the API", async () => {
    const f = ui({});
    fireEvent.click(within(await rowOf(other.username)).getByTestId("user-reset"));
    fireEvent.change(screen.getByTestId("reset-password-input"), { target: { value: "short" } });
    fireEvent.click(screen.getByTestId("action-confirm"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(U.reset.weak);
    expect(f.mock.calls.some(([, i]) => i?.method === "POST")).toBe(false);
  });

  it("password reset posts the new password and clears it", async () => {
    const f = ui({ "POST /api/v1/admin/users/00000000-0000-4000-8000-0000000000c3/password": () => json(204, null) });
    fireEvent.click(within(await rowOf(other.username)).getByTestId("user-reset"));
    fireEvent.change(screen.getByTestId("reset-password-input"), { target: { value: "a-brand-new-password" } });
    fireEvent.click(screen.getByTestId("action-confirm"));
    await waitFor(() => expect(screen.getByTestId("users-notice")).toHaveTextContent(U.results.passwordReset));
    const post = f.mock.calls.find(([, i]) => i?.method === "POST")!;
    expect(JSON.parse(post[1]!.body as string)).toEqual({ password: "a-brand-new-password" });
    expect(document.body.innerHTML).not.toContain("a-brand-new-password");
  });

  it("revoking sessions shows the active count and reports how many were closed", async () => {
    ui({
      "GET /api/v1/admin/users/00000000-0000-4000-8000-0000000000c3/sessions": () => json(200, { active_sessions: 2 }),
      "POST /api/v1/admin/users/00000000-0000-4000-8000-0000000000c3/sessions/revoke": () => json(200, { revoked: 2 }),
    });
    fireEvent.click(within(await rowOf(other.username)).getByTestId("user-revoke"));
    expect(await screen.findByTestId("active-sessions")).toHaveTextContent("2 etkin oturum");
    fireEvent.click(screen.getByTestId("action-confirm"));
    await waitFor(() => expect(screen.getByTestId("users-notice")).toHaveTextContent("2 oturum kapatıldı"));
  });
});

describe("CreateUserForm", () => {
  function form(routes: Parameters<typeof stubFetch>[0] = {}) {
    const f = stubFetch(routes);
    const onCreated = vi.fn();
    renderWithSession(<CreateUserForm labels={U} roleLabels={tr.auth.roles} onCreated={onCreated} />, "admin", f as unknown as typeof fetch);
    return { f, onCreated };
  }
  const fill = (u: string, d: string, p: string) => {
    fireEvent.change(screen.getByTestId("new-username"), { target: { value: u } });
    fireEvent.change(screen.getByTestId("new-display-name"), { target: { value: d } });
    fireEvent.change(screen.getByTestId("new-password"), { target: { value: p } });
  };
  const submit = () => fireEvent.click(screen.getByTestId("create-user-submit"));

  it("shows the password policy hints", () => {
    form();
    expect(screen.getByTestId("password-policy")).toHaveTextContent("En az 12");
  });

  it("validates every field locally and never calls the API on bad input", () => {
    const { f } = form();
    fill("A", "", "short");
    submit();
    expect(screen.getByText(U.create.fieldErrors.username)).toBeInTheDocument();
    expect(screen.getByText(U.create.fieldErrors.display_name)).toBeInTheDocument();
    expect(screen.getByText(U.create.fieldErrors.password)).toBeInTheDocument();
    expect(f).not.toHaveBeenCalled();
  });

  it("creates the user with a lowercased username, CSRF token, and clears the password", async () => {
    const { f, onCreated } = form({ "POST /api/v1/admin/users": () => json(201, makeUser("analyst", { username: "new.user" })) });
    fill("New.User", "New User", "a-strong-enough-password");
    submit();
    await waitFor(() => expect(onCreated).toHaveBeenCalled());
    const [, init] = f.mock.calls[0]!;
    expect(JSON.parse(init!.body as string)).toEqual({
      username: "new.user",
      display_name: "New User",
      role: "analyst",
      password: "a-strong-enough-password",
    });
    expect(headerOf(init, "X-CSRF-Token")).toBe("csrf-admin");
    expect(await screen.findByTestId("create-user-success")).toHaveTextContent("new.user");
    expect(screen.getByTestId("new-password")).toHaveValue("");
  });

  it.each([
    ["username_taken", 409],
    ["password_too_common", 422],
    ["password_contains_username", 422],
  ])("maps %s to a localized message", async (code, status) => {
    form({ "POST /api/v1/admin/users": () => json(status, { error: code }) });
    fill("someone", "Some One", "a-strong-enough-password");
    submit();
    expect(await screen.findByTestId("create-user-error")).toHaveTextContent((U.errors as Record<string, string>)[code]!);
  });
});
