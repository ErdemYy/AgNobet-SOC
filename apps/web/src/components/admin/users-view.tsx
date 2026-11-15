"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { activeSessions, listUsers, passwordProblems, patchUser, resetPassword, revokeSessions } from "@/lib/admin";
import { apiFailureCode, type ApiFailure } from "@/lib/api";
import { ROLES, type Role, type UserOut } from "@/lib/auth";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import type { Dictionary } from "@/i18n/dictionaries/tr";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Button, Chip, Dialog, Notice, PasswordField } from "../ui/primitives";
import { CreateUserForm } from "./create-user-form";

export type UsersLabels = Dictionary["admin"]["users"];

type State = { status: "loading" } | { status: "ready"; users: UserOut[] } | { status: "error"; failure: ApiFailure };

type Pending =
  | { kind: "role"; user: UserOut; role: Role }
  | { kind: "toggle"; user: UserOut }
  | { kind: "reset"; user: UserOut }
  | { kind: "revoke"; user: UserOut };

export function UsersView({ labels, roleLabels }: { labels: UsersLabels; roleLabels: Record<Role, string> }) {
  const { request, user: me } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [reload, setReload] = useState(0);
  const [pending, setPending] = useState<Pending | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const t = labels;

  useEffect(() => {
    const ctrl = new AbortController();
    void listUsers(request, ctrl.signal).then((result) => {
      if (ctrl.signal.aborted) return;
      setState(result.ok ? { status: "ready", users: result.data.items } : { status: "error", failure: result.failure });
    });
    return () => ctrl.abort();
  }, [request, reload]);

  const refresh = useCallback(() => {
    setState((prev) => (prev.status === "ready" ? prev : { status: "loading" }));
    setReload((n) => n + 1);
  }, []);

  const columns: Column<UserOut>[] = [
    {
      key: "user",
      header: t.columns.user,
      cell: (u) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block font-medium text-fg">
            {u.display_name}
            {me?.id === u.id && <span className="ml-2 font-mono text-[10px] tracking-wider text-primary uppercase">({t.you})</span>}
          </span>
          <span className="block font-mono text-[11px] break-all text-muted" data-testid="user-username">
            {u.username}
          </span>
        </span>
      ),
    },
    {
      key: "role",
      header: t.columns.role,
      cell: (u) => (
        <span className="w-full max-w-[11rem] md:w-auto">
          <label className="sr-only" htmlFor={`role-${u.id}`}>
            {format(t.actions.roleAria, { name: u.username })}
          </label>
          <select
            id={`role-${u.id}`}
            data-testid="user-role-select"
            value={u.role}
            onChange={(e) => {
              const next = e.target.value as Role;
              if (next !== u.role) setPending({ kind: "role", user: u, role: next });
            }}
            className="w-full min-w-0 rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm text-fg hover:border-line-strong focus-visible:border-primary [color-scheme:dark]"
          >
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {roleLabels[r]}
              </option>
            ))}
          </select>
        </span>
      ),
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (u) => (
        <Chip tone={u.is_active ? "success" : "muted"} testId="user-status" data={u.is_active ? "active" : "inactive"}>
          {u.is_active ? t.active : t.inactive}
        </Chip>
      ),
    },
    {
      key: "last",
      header: t.columns.lastLogin,
      className: "font-mono text-xs",
      cell: (u) => <span className="text-right md:text-left">{formatDateTime(u.last_login_at, t.never)}</span>,
    },
    {
      key: "actions",
      header: t.columns.actions,
      unlabeled: true,
      cell: (u) => (
        <span className="flex w-full flex-wrap gap-2 md:w-auto">
          <Button data-testid="user-toggle" onClick={() => setPending({ kind: "toggle", user: u })}>
            {u.is_active ? t.actions.deactivate : t.actions.activate}
          </Button>
          <Button data-testid="user-reset" onClick={() => setPending({ kind: "reset", user: u })}>
            {t.actions.resetPassword}
          </Button>
          <Button data-testid="user-revoke" onClick={() => setPending({ kind: "revoke", user: u })}>
            {t.actions.revokeSessions}
          </Button>
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-8" data-testid="users-state" data-state={state.status}>
      {notice && (
        <Notice tone="success" testId="users-notice">
          {notice}
        </Notice>
      )}

      {state.status === "loading" && (
        <div role="status" data-testid="users-loading" className="space-y-2">
          <p className="sr-only">{t.states.loading}</p>
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
        </div>
      )}

      {state.status === "error" && (
        <div role="alert" className="card-surface p-6 sm:p-8" data-testid="users-error">
          <p className="font-display text-xl font-semibold text-danger">
            {state.failure.kind === "network" ? t.states.disconnectedTitle : t.states.errorTitle}
          </p>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            {state.failure.kind === "network" ? t.states.disconnectedBody : errorMessage(t.errors, state.failure)}
          </p>
          <p className="mt-4 font-mono text-xs text-fg">
            {t.states.errorCode}: {apiFailureCode(state.failure)}
          </p>
          <div className="mt-5">
            <Button onClick={refresh}>{t.states.retry}</Button>
          </div>
        </div>
      )}

      {state.status === "ready" && (
        <section aria-label={t.title} className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={refresh} data-testid="users-refresh">
              {t.states.refresh}
            </Button>
          </div>
          {state.users.length === 0 ? (
            <p className="card-surface p-6 text-sm text-muted" role="status">
              {t.states.empty}
            </p>
          ) : (
            <DataTable
              columns={columns}
              rows={state.users}
              rowKey={(u) => u.id}
              rowTestId="user-row"
              testId="users-table"
              label={t.title}
              rowAttrs={(u) => ({ "data-username": u.username, "data-role": u.role, "data-active": String(u.is_active) })}
            />
          )}
        </section>
      )}

      <section aria-labelledby="create-user-title" className="card-surface p-5 sm:p-7">
        <h2 id="create-user-title" className="font-display text-2xl font-semibold tracking-tight text-fg">
          {t.create.title}
        </h2>
        <p className="mt-1 mb-6 max-w-2xl text-sm leading-relaxed text-muted">{t.create.lead}</p>
        <CreateUserForm
          labels={t}
          roleLabels={roleLabels}
          onCreated={() => {
            setNotice(null);
            refresh();
          }}
        />
      </section>

      {pending && (
        <ActionDialog
          key={`${pending.kind}-${pending.user.id}`}
          pending={pending}
          labels={t}
          roleLabels={roleLabels}
          isSelf={me?.id === pending.user.id}
          onClose={() => setPending(null)}
          onDone={(message) => {
            setPending(null);
            setNotice(message);
            refresh();
          }}
        />
      )}
    </div>
  );
}

function ActionDialog({
  pending,
  labels: t,
  roleLabels,
  isSelf,
  onClose,
  onDone,
}: {
  pending: Pending;
  labels: UsersLabels;
  roleLabels: Record<Role, string>;
  isSelf: boolean;
  onClose: () => void;
  onDone: (message: string) => void;
}) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [sessions, setSessions] = useState<number | null>(null);
  const user = pending.user;
  const c = t.confirm;

  // For "revoke sessions": show how many sessions are currently active.
  useEffect(() => {
    if (pending.kind !== "revoke") return;
    let alive = true;
    void activeSessions(request, user.id).then((r) => {
      if (alive && r.ok) setSessions(r.data.active_sessions);
    });
    return () => {
      alive = false;
    };
  }, [pending.kind, request, user.id]);

  async function run() {
    if (busy) return;
    setError(null);
    if (pending.kind === "reset") {
      if (passwordProblems(password, user.username).length > 0) {
        setError(t.reset.weak);
        return;
      }
    }
    setBusy(true);
    try {
      if (pending.kind === "role") {
        const r = await patchUser(request, user.id, { role: pending.role });
        if (!r.ok) return setError(errorMessage(t.errors, r.failure));
        return onDone(t.results.roleChanged);
      }
      if (pending.kind === "toggle") {
        const r = await patchUser(request, user.id, { is_active: !user.is_active });
        if (!r.ok) return setError(errorMessage(t.errors, r.failure));
        return onDone(user.is_active ? t.results.deactivated : t.results.activated);
      }
      if (pending.kind === "reset") {
        const r = await resetPassword(request, user.id, password);
        if (!r.ok) return setError(errorMessage(t.errors, r.failure));
        return onDone(t.results.passwordReset);
      }
      const r = await revokeSessions(request, user.id);
      if (!r.ok) return setError(errorMessage(t.errors, r.failure));
      return onDone(format(t.results.revoked, { count: r.data.revoked }));
    } finally {
      setBusy(false);
      // Never keep the typed password after the request finished.
      setPassword("");
    }
  }

  const title =
    pending.kind === "role"
      ? c.roleTitle
      : pending.kind === "toggle"
        ? user.is_active
          ? c.deactivateTitle
          : c.activateTitle
        : pending.kind === "reset"
          ? t.reset.title
          : c.revokeTitle;

  const body =
    pending.kind === "role"
      ? format(c.roleBody, { name: user.username, role: roleLabels[pending.role] })
      : pending.kind === "toggle"
        ? format(user.is_active ? c.deactivateBody : c.activateBody, { name: user.username })
        : pending.kind === "reset"
          ? format(t.reset.body, { name: user.username })
          : format(c.revokeBody, { name: user.username });

  const destructive = pending.kind === "revoke" || pending.kind === "reset" || (pending.kind === "toggle" && user.is_active) || pending.kind === "role";
  const sensitiveToSelf = isSelf && (pending.kind === "role" || pending.kind === "revoke" || pending.kind === "reset" || (pending.kind === "toggle" && user.is_active));

  return (
    <Dialog title={title} onClose={onClose} testId="user-action-dialog">
      <p className="text-sm leading-relaxed text-muted">{body}</p>
      {pending.kind === "revoke" && sessions !== null && (
        <p className="mt-2 font-mono text-xs text-fg" data-testid="active-sessions">
          {format(c.revokeActive, { count: sessions })}
        </p>
      )}
      {sensitiveToSelf && (
        <div className="mt-3">
          <Notice tone="warning" testId="self-warning">
            {c.selfWarning}
          </Notice>
        </div>
      )}
      {pending.kind === "reset" && (
        <div className="mt-4">
          <PasswordField
            label={t.reset.password}
            showLabel={t.create.showPassword}
            hideLabel={t.create.hidePassword}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
            data-testid="reset-password-input"
            data-autofocus
          />
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-relaxed text-muted">
            {t.create.policy.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      )}
      {error && (
        <div className="mt-4">
          <Notice tone="danger" testId="action-error">
            {error}
          </Notice>
        </div>
      )}
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button onClick={onClose} disabled={busy} data-autofocus>
          {c.cancel}
        </Button>
        <Button variant={destructive ? "danger" : "primary"} loading={busy} onClick={() => void run()} data-testid="action-confirm">
          {busy ? c.working : pending.kind === "reset" ? t.reset.submit : c.confirm}
        </Button>
      </div>
    </Dialog>
  );
}
