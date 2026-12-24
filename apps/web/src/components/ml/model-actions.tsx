"use client";

import { useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { ApiFailure } from "@/lib/api";
import { errorMessage } from "@/lib/error-messages";
import { activateModel, reasonValid, REASON_MAX, retireModel, type ModelDetail } from "@/lib/ml";

import { Button, Notice, TextField } from "../ui/primitives";
import { CardSection, TextAreaField, type MlLabels } from "./shared";

type Result = { kind: "ok" | "error"; message: string; code?: string };

/** A 403 without a more specific mapped code is shown as "not allowed". */
function failureText(labels: MlLabels, failure: ApiFailure): string {
  const errors = labels.errors as Record<string, string>;
  if (failure.kind === "api" && failure.status === 403 && !Object.hasOwn(errors, failure.code)) return errors.forbidden ?? errorMessage(errors, failure);
  return errorMessage(errors, failure);
}

/** Admin-only activate / retire. The session `request` adds the CSRF token; the server re-checks the role. */
export function ModelActions({ model, labels, onChanged }: { model: ModelDetail; labels: MlLabels; onChanged: () => void }) {
  const { request, isAdmin } = useSession();
  const t = labels.detail.actions;
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);
  const [pending, setPending] = useState<"activate" | "retire" | null>(null);
  const [result, setResult] = useState<Result | null>(null);

  if (!isAdmin) return null;

  const invalid = touched && !reasonValid(reason);

  async function run(action: "activate" | "retire") {
    setTouched(true);
    if (!reasonValid(reason)) return;
    setPending(action);
    setResult(null);
    const call = action === "activate" ? activateModel : retireModel;
    const r = await call(request, model.id, reason, model.version_lock);
    setPending(null);
    if (r.ok) {
      setResult({ kind: "ok", message: action === "activate" ? t.successActivate : t.successRetire });
      setReason("");
      setTouched(false);
      onChanged();
    } else {
      setResult({ kind: "error", message: failureText(labels, r.failure), ...(r.failure.kind === "api" ? { code: r.failure.code } : {}) });
      // A stale version means the model changed under us; reload so the next attempt uses the new one.
      if (r.failure.kind === "api" && r.failure.code === "model_conflict") onChanged();
    }
  }

  const submit = (e: FormEvent) => e.preventDefault();

  return (
    <CardSection title={t.title} lead={t.lead} testId="model-actions">
      <form onSubmit={submit} className="max-w-2xl space-y-4" noValidate>
        <TextAreaField
          label={t.reason}
          hint={t.reasonHint}
          error={invalid ? t.reasonInvalid : null}
          value={reason}
          maxLength={REASON_MAX + 100}
          disabled={pending !== null}
          onChange={(e) => setReason(e.target.value)}
          data-testid="action-reason"
        />
        <TextField label={t.expectedVersion} hint={t.expectedVersionHint} value={String(model.version_lock)} readOnly data-testid="action-expected-version" />
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" loading={pending === "activate"} disabled={pending !== null || model.status === "active"} onClick={() => void run("activate")} data-testid="action-activate">
            {t.activate}
          </Button>
          <Button variant="danger" loading={pending === "retire"} disabled={pending !== null || model.status === "retired"} onClick={() => void run("retire")} data-testid="action-retire">
            {t.retire}
          </Button>
        </div>
        <p className="text-xs text-muted">{t.researchNote}</p>
        {result && (
          <Notice tone={result.kind === "ok" ? "success" : "danger"} testId={result.kind === "ok" ? "action-success" : "action-error"}>
            <span data-code={result.code}>{result.message}</span>
            {result.code === "activation_refused" && (
              <span className="mt-1 block text-xs" data-testid="action-refused-note">
                {t.refusedNote}
              </span>
            )}
          </Notice>
        )}
      </form>
    </CardSection>
  );
}
