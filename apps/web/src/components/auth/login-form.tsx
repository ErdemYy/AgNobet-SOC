"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import { login, type LoginError } from "@/lib/auth";
import { format } from "@/lib/format";
import { afterLogin } from "@/lib/onboarding";

import { Button, Notice, PasswordField, TextField } from "../ui/primitives";

export type LoginLabels = Dictionary["auth"]["login"];

/** Checking a password is slow on purpose; after this long the form says that it is still working. */
export const SLOW_MS = 4_000;
const never = () => () => {};

export function loginErrorText(error: LoginError, labels: LoginLabels, remaining: number | null): string {
  const e = labels.errors;
  switch (error.kind) {
    case "invalid_credentials":
      return e.invalid;
    case "rate_limited":
      return remaining !== null && remaining > 0 ? format(e.rateLimited, { seconds: remaining }) : error.retryAfter === null ? e.rateLimitedUnknown : format(e.rateLimited, { seconds: 0 });
    case "unavailable":
      return e.unavailable;
    case "network":
      return e.network;
    case "origin":
      return e.origin;
    case "validation":
      return e.validation;
    default:
      return e.unknown;
  }
}

export function LoginForm({ labels, next, expired }: { labels: LoginLabels; next: string; expired: boolean }) {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [missing, setMissing] = useState<{ username: boolean; password: boolean }>({ username: false, password: false });
  const [busy, setBusy] = useState(false);
  const [slow, setSlow] = useState(false);
  const sending = useRef(false);   // two submits in one tick would both see `busy` false
  // Until the script runs the browser would submit the form by itself: the button waits for it.
  const ready = useSyncExternalStore(never, () => true, () => false);
  const [error, setError] = useState<LoginError | null>(null);
  const [until, setUntil] = useState<number | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const userRef = useRef<HTMLInputElement>(null);
  const passRef = useRef<HTMLInputElement>(null);

  // Countdown for the rate-limit wait; the submit button stays disabled until it ends.
  useEffect(() => {
    if (until === null) return;
    const tick = () => {
      const left = Math.max(0, Math.ceil((until - Date.now()) / 1000));
      setRemaining(left);
      if (left === 0) setUntil(null);
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [until]);

  useEffect(() => {
    if (!busy) return;
    const timer = window.setTimeout(() => setSlow(true), SLOW_MS);
    return () => { window.clearTimeout(timer); setSlow(false); };
  }, [busy]);

  const waiting = remaining !== null && remaining > 0 && until !== null;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (sending.current || waiting) return;
    const miss = { username: username.trim() === "", password: password === "" };
    setMissing(miss);
    if (miss.username || miss.password) {
      (miss.username ? userRef.current : passRef.current)?.focus();
      return;
    }

    sending.current = true;
    setBusy(true);
    setError(null);
    const result = await login(username, password);
    sending.current = false;
    // The password never stays in component state after the request.
    setPassword("");
    setBusy(false);

    if (result.ok) {
      // `next` was validated on the server; afterLogin sanitizes it again before navigating.
      router.replace(afterLogin(result.session.user, result.session.first_login === true, next));
      router.refresh();
      return;
    }
    setError(result.error);
    passRef.current?.focus();
    if (result.error.kind === "rate_limited" && result.error.retryAfter !== null) {
      setUntil(Date.now() + result.error.retryAfter * 1000);
      setRemaining(result.error.retryAfter);
    }
  }

  return (
    // POST: should the browser ever submit this form itself, the password cannot end up in the address.
    <form method="post" onSubmit={(e) => void onSubmit(e)} noValidate className="auth-form" data-testid="login-form">
      {expired && !error && (
        <Notice tone="warning" testId="login-expired">
          {labels.expired}
        </Notice>
      )}

      <TextField
        ref={userRef}
        label={labels.username}
        name="username"
        autoComplete="username"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        value={username}
        onChange={(e) => setUsername(e.target.value)}
        error={missing.username ? labels.required : null}
        required
        autoFocus
        data-testid="login-username"
      />
      <PasswordField
        ref={passRef}
        label={labels.password}
        name="password"
        autoComplete="current-password"
        showLabel={labels.showPassword}
        hideLabel={labels.hidePassword}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        error={missing.password ? labels.required : null}
        required
        data-testid="login-password"
      />

      {error && (
        <div>
          <Notice tone="danger" testId="login-error">
            <span data-error-kind={error.kind}>{loginErrorText(error, labels, remaining)}</span>
          </Notice>
        </div>
      )}

      <Button type="submit" variant="primary" loading={busy} disabled={waiting || !ready} className="auth-submit" data-testid="login-submit">
        {busy ? labels.submitting : waiting ? format(labels.waiting, { seconds: remaining ?? 0 }) : labels.submit}
      </Button>
      <p className="auth-slow" role="status" data-testid="login-slow">{busy && slow ? labels.slow : ""}</p>
    </form>
  );
}
