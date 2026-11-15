"use client";

import { useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { createUser, validateNewUser, type UserFormError } from "@/lib/admin";
import { errorMessage } from "@/lib/error-messages";
import { format } from "@/lib/format";
import { ROLES, type Role, type UserOut } from "@/lib/auth";

import { Button, Notice, PasswordField, SelectField, TextField } from "../ui/primitives";
import type { UsersLabels } from "./users-view";

export function CreateUserForm({
  labels,
  roleLabels,
  onCreated,
}: {
  labels: UsersLabels;
  roleLabels: Record<Role, string>;
  onCreated: (user: UserOut) => void;
}) {
  const { request } = useSession();
  const t = labels.create;
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<Role>("analyst");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<UserFormError[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const problems = validateNewUser({ username, display_name: displayName, password });
    setErrors(problems);
    setApiError(null);
    setCreated(null);
    if (problems.length > 0) return;

    setBusy(true);
    const normalized = username.trim().toLowerCase();
    const result = await createUser(request, {
      username: normalized,
      display_name: displayName.trim(),
      role,
      password,
    });
    setBusy(false);
    // The password never stays in component state after the request.
    setPassword("");
    if (!result.ok) {
      setApiError(errorMessage(labels.errors, result.failure));
      return;
    }
    setUsername("");
    setDisplayName("");
    setRole("analyst");
    setCreated(format(t.created, { name: result.data.username }));
    onCreated(result.data);
  }

  const err = (f: UserFormError) => (errors.includes(f) ? t.fieldErrors[f] : null);

  return (
    <form onSubmit={(e) => void onSubmit(e)} noValidate className="space-y-5" data-testid="create-user-form">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t.username}
          hint={t.usernameHint}
          error={err("username")}
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={64}
          required
          data-testid="new-username"
        />
        <TextField
          label={t.displayName}
          error={err("display_name")}
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          autoComplete="off"
          maxLength={128}
          required
          data-testid="new-display-name"
        />
        <SelectField
          label={t.role}
          value={role}
          onChange={(e) => setRole(e.target.value as Role)}
          options={ROLES.map((r) => ({ value: r, label: roleLabels[r] }))}
          data-testid="new-role"
        />
        <PasswordField
          label={t.password}
          showLabel={t.showPassword}
          hideLabel={t.hidePassword}
          error={err("password")}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
          required
          data-testid="new-password"
        />
      </div>

      <div className="rounded-md border border-line bg-surface/40 px-4 py-3" data-testid="password-policy">
        <p className="section-index">{t.policyTitle}</p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-relaxed text-muted">
          {t.policy.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </div>

      {apiError && (
        <Notice tone="danger" testId="create-user-error">
          {apiError}
        </Notice>
      )}
      {created && (
        <Notice tone="success" testId="create-user-success">
          {created}
        </Notice>
      )}

      <Button type="submit" variant="primary" loading={busy} data-testid="create-user-submit">
        {busy ? t.submitting : t.submit}
      </Button>
    </form>
  );
}
