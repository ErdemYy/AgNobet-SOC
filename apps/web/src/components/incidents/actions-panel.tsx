"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { ApiFailure, ApiResult } from "@/lib/api";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import {
  addNote,
  assignIncident,
  DISPOSITIONS,
  getAssignees,
  isConflict,
  isReopen,
  newRequestId,
  NOTE_MAX,
  REASON_MAX,
  reasonRequired,
  SEVERITIES,
  setDisposition,
  setSeverity,
  transitionIncident,
  type Disposition,
  type IncidentDetail,
  type Severity,
  type Status,
  type UserRef,
} from "@/lib/incidents";

import { Button, Notice, SelectField } from "../ui/primitives";
import { CardSection, TextAreaField, useLoad, type IncidentLabels } from "./shared";

type Scope = "assign" | "transition" | "disposition" | "severity" | "note";
type ActionName = Scope | "claim" | "release";
type Result = { scope: Scope; kind: "ok" | "error"; message: string };

type Invalid = { select?: string | undefined; reason?: string | undefined };

const scopeOf = (name: ActionName): Scope => (name === "claim" || name === "release" ? "assign" : name);

interface Ctx {
  detail: IncidentDetail;
  labels: IncidentLabels;
  busy: boolean;
  pending: ActionName | null;
  result: Result | null;
  run: <T>(name: ActionName, call: () => Promise<ApiResult<T>>, onOk: (data: T) => void) => Promise<boolean>;
  onUpdated: (detail: IncidentDetail) => void;
  onNoteAdded: () => void;
}

/** A 403 without a more specific mapped code is shown as "not allowed". */
function failureText(labels: IncidentLabels, failure: ApiFailure): string {
  const errors = labels.errors as Record<string, string>;
  if (failure.kind === "api" && failure.status === 403 && !Object.hasOwn(errors, failure.code)) return errors.forbidden ?? errorMessage(errors, failure);
  return errorMessage(errors, failure);
}

function ResultNotice({ ctx, scope }: { ctx: Ctx; scope: Scope }) {
  const r = ctx.result;
  if (!r || r.scope !== scope) return null;
  return (
    <Notice tone={r.kind === "ok" ? "success" : "danger"} testId={r.kind === "ok" ? "action-success" : "action-error"}>
      {r.message}
    </Notice>
  );
}

function Block({ title, children, testId, note }: { title: string; children: ReactNode; testId: string; note?: string | undefined }) {
  return (
    <section className="space-y-3 border-t border-line pt-4 first:border-t-0 first:pt-0" data-testid={testId}>
      <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{title}</h3>
      {note && <p className="text-xs leading-relaxed text-muted">{note}</p>}
      {children}
    </section>
  );
}

// --------------------------------------------------------------------------- assignment

function AssignAny({ ctx }: { ctx: Ctx }) {
  const { request } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.assign;
  const users = useLoad((s) => getAssignees(request, s), [request]);
  const current = detail.assignee?.id ?? "";
  const [draft, setDraft] = useState<string | null>(null);
  const value = draft ?? current;

  const known: UserRef[] = users.status === "ready" ? users.data : [];
  const list = detail.assignee && !known.some((u) => u.id === detail.assignee!.id) ? [detail.assignee, ...known] : known;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void ctx.run("assign", () => assignIncident(request, detail.id, detail.version, value || null), ctx.onUpdated).then((ok) => ok && setDraft(null));
  };

  return (
    <form onSubmit={submit} className="space-y-3">
      <SelectField
        label={t.select}
        value={value}
        disabled={ctx.busy}
        options={[{ value: "", label: t.unassigned }, ...list.map((u) => ({ value: u.id, label: u.display_name }))]}
        onChange={(e) => setDraft(e.target.value)}
        data-testid="action-assign-select"
      />
      {users.status === "loading" && (
        <p className="text-xs text-muted" role="status">
          {t.loadingUsers}
        </p>
      )}
      {users.status === "error" && <p className="text-xs text-danger">{t.usersError}</p>}
      <Button type="submit" variant="primary" loading={ctx.pending === "assign"} disabled={ctx.busy || value === current} data-testid="action-assign-submit">
        {t.submit}
      </Button>
    </form>
  );
}

function AssignSection({ ctx }: { ctx: Ctx }) {
  const { request, user } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.assign;
  const mode = detail.allowed.assign;
  if (!mode) return null;
  return (
    <Block title={t.title} testId="action-assign">
      {mode === "any" && <AssignAny ctx={ctx} />}
      {mode === "claim" && (
        <Button
          variant="primary"
          loading={ctx.pending === "claim"}
          disabled={ctx.busy || !user}
          onClick={() => user && void ctx.run("claim", () => assignIncident(request, detail.id, detail.version, user.id), ctx.onUpdated)}
          data-testid="action-claim"
        >
          {t.claim}
        </Button>
      )}
      {mode === "release" && (
        <Button
          loading={ctx.pending === "release"}
          disabled={ctx.busy}
          onClick={() => void ctx.run("release", () => assignIncident(request, detail.id, detail.version, null), ctx.onUpdated)}
          data-testid="action-release"
        >
          {t.release}
        </Button>
      )}
      <ResultNotice ctx={ctx} scope="assign" />
    </Block>
  );
}

// --------------------------------------------------------------------------- status

function TransitionSection({ ctx }: { ctx: Ctx }) {
  const { request } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.transition;
  const a = labels.actions;
  const [target, setTarget] = useState<Status | "">("");
  const [reason, setReason] = useState("");
  const [invalid, setInvalid] = useState<Invalid>({});
  if (detail.allowed.transitions.length === 0) return null;

  const needsDisposition = target === "resolved" && detail.allowed.resolve_requires_disposition;
  const needsReason = target !== "" && reasonRequired(detail.status, target);
  const optionLabel = (s: Status) => (isReopen(detail.status, s) ? format(t.reopen, { status: labels.status[s] }) : labels.status[s]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (target === "") return setInvalid({ select: a.selectRequired });
    if (needsDisposition) return;
    if (needsReason && !reason.trim()) return setInvalid({ reason: a.reasonRequired });
    setInvalid({});
    void ctx.run("transition", () => transitionIncident(request, detail.id, detail.version, target, reason), ctx.onUpdated).then((ok) => {
      if (ok) {
        setTarget("");
        setReason("");
      }
    });
  };

  return (
    <Block title={t.title} testId="action-transition">
      <form onSubmit={submit} className="space-y-3" noValidate>
        <SelectField
          label={t.select}
          value={target}
          disabled={ctx.busy}
          options={[{ value: "", label: t.placeholder }, ...detail.allowed.transitions.map((s) => ({ value: s, label: optionLabel(s) }))]}
          onChange={(e) => {
            setTarget(e.target.value as Status | "");
            setInvalid({});
          }}
          data-testid="action-transition-select"
        />
        {invalid.select && (
          <p role="alert" className="text-xs text-danger">
            {invalid.select}
          </p>
        )}
        <TextAreaField
          label={a.reason}
          optionalLabel={needsReason ? undefined : a.reasonOptional}
          hint={t.reasonHint}
          error={invalid.reason}
          value={reason}
          maxLength={REASON_MAX}
          disabled={ctx.busy}
          onChange={(e) => {
            setReason(e.target.value);
            setInvalid((v) => ({ ...v, reason: undefined }));
          }}
          data-testid="action-transition-reason"
          {...(needsReason ? { required: true } : {})}
        />
        {needsDisposition && (
          <p className="text-xs text-warning" role="status" data-testid="action-transition-hint">
            {t.needDisposition}
          </p>
        )}
        <Button type="submit" variant="primary" loading={ctx.pending === "transition"} disabled={ctx.busy || needsDisposition} data-testid="action-transition-submit">
          {t.submit}
        </Button>
      </form>
      <ResultNotice ctx={ctx} scope="transition" />
    </Block>
  );
}

// --------------------------------------------------------------------------- disposition

function DispositionSection({ ctx }: { ctx: Ctx }) {
  const { request } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.disposition;
  const a = labels.actions;
  const [value, setValue] = useState<Disposition | "">("");
  const [reason, setReason] = useState("");
  const [invalid, setInvalid] = useState<Invalid>({});
  if (!detail.allowed.disposition) return null;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const next: Invalid = {};
    if (value === "") next.select = a.selectRequired;
    if (!reason.trim()) next.reason = a.reasonRequired;
    setInvalid(next);
    if (value === "" || next.reason) return;
    void ctx.run("disposition", () => setDisposition(request, detail.id, detail.version, value, reason), ctx.onUpdated).then((ok) => {
      if (ok) {
        setValue("");
        setReason("");
      }
    });
  };

  return (
    <Block title={t.title} testId="action-disposition" note={t.note}>
      {detail.disposition && (
        <p className="text-sm text-fg" data-testid="action-disposition-current">
          {format(t.current, { value: labels.dispositions[detail.disposition] })}
          {detail.disposition_by && detail.disposition_at ? (
            <span className="text-muted"> · {format(labels.detail.dispositionBy, { who: detail.disposition_by.display_name, when: formatDateTime(detail.disposition_at) })}</span>
          ) : null}
        </p>
      )}
      <form onSubmit={submit} className="space-y-3" noValidate>
        <SelectField
          label={t.select}
          value={value}
          disabled={ctx.busy}
          options={[{ value: "", label: t.placeholder }, ...DISPOSITIONS.map((d) => ({ value: d, label: labels.dispositions[d] }))]}
          onChange={(e) => {
            setValue(e.target.value as Disposition | "");
            setInvalid((v) => ({ ...v, select: undefined }));
          }}
          data-testid="action-disposition-select"
        />
        {invalid.select && (
          <p role="alert" className="text-xs text-danger">
            {invalid.select}
          </p>
        )}
        <TextAreaField
          label={a.reason}
          error={invalid.reason}
          value={reason}
          maxLength={REASON_MAX}
          disabled={ctx.busy}
          onChange={(e) => {
            setReason(e.target.value);
            setInvalid((v) => ({ ...v, reason: undefined }));
          }}
          data-testid="action-disposition-reason"
        />
        <Button type="submit" variant="primary" loading={ctx.pending === "disposition"} disabled={ctx.busy} data-testid="action-disposition-submit">
          {t.submit}
        </Button>
      </form>
      <ResultNotice ctx={ctx} scope="disposition" />
    </Block>
  );
}

// --------------------------------------------------------------------------- severity

const COMPUTED = "computed";

function SeveritySection({ ctx }: { ctx: Ctx }) {
  const { request } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.severity;
  const a = labels.actions;
  const current: string = detail.severity_override ?? COMPUTED;
  const [draft, setDraft] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [invalid, setInvalid] = useState<string | null>(null);
  if (!detail.allowed.severity) return null;
  const value = draft ?? current;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!reason.trim()) return setInvalid(a.reasonRequired);
    setInvalid(null);
    const severity = value === COMPUTED ? null : (value as Severity);
    void ctx.run("severity", () => setSeverity(request, detail.id, detail.version, severity, reason), ctx.onUpdated).then((ok) => {
      if (ok) {
        setDraft(null);
        setReason("");
      }
    });
  };

  return (
    <Block title={t.title} testId="action-severity" note={t.note}>
      <p className="text-sm text-fg">{format(t.current, { severity: labels.severity[detail.severity] })}</p>
      <form onSubmit={submit} className="space-y-3" noValidate>
        <SelectField
          label={t.select}
          value={value}
          disabled={ctx.busy}
          options={[
            { value: COMPUTED, label: format(t.computed, { severity: labels.severity[detail.computed_severity] }) },
            ...SEVERITIES.map((s) => ({ value: s, label: labels.severity[s] })),
          ]}
          onChange={(e) => setDraft(e.target.value)}
          data-testid="action-severity-select"
        />
        <TextAreaField
          label={a.reason}
          error={invalid}
          value={reason}
          maxLength={REASON_MAX}
          disabled={ctx.busy}
          onChange={(e) => {
            setReason(e.target.value);
            setInvalid(null);
          }}
          data-testid="action-severity-reason"
        />
        <Button type="submit" variant="primary" loading={ctx.pending === "severity"} disabled={ctx.busy || value === current} data-testid="action-severity-submit">
          {t.submit}
        </Button>
      </form>
      <ResultNotice ctx={ctx} scope="severity" />
    </Block>
  );
}

// --------------------------------------------------------------------------- notes

function NoteSection({ ctx }: { ctx: Ctx }) {
  const { request } = useSession();
  const { detail, labels } = ctx;
  const t = labels.actions.notes;
  const [body, setBody] = useState("");
  const [invalid, setInvalid] = useState<string | null>(null);
  /**
   * One idempotency key per draft: a retry of the *same* text after a network
   * failure reuses it (the server then returns the stored note instead of
   * creating a second one). Editing the text starts a new draft and key.
   */
  const attempt = useRef<{ id: string; body: string } | null>(null);
  if (!detail.allowed.note) return null;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!body.trim()) return setInvalid(t.empty);
    setInvalid(null);
    if (!attempt.current || attempt.current.body !== body) attempt.current = { id: newRequestId(), body };
    const { id } = attempt.current;
    void ctx.run("note", () => addNote(request, detail.id, id, body), () => ctx.onNoteAdded()).then((ok) => {
      if (ok) {
        attempt.current = null;
        setBody("");
      }
    });
  };

  return (
    <Block title={t.title} testId="action-note">
      <form onSubmit={submit} className="space-y-3" noValidate>
        <TextAreaField
          label={t.body}
          hint={t.hint}
          error={invalid}
          value={body}
          rows={4}
          maxLength={NOTE_MAX}
          disabled={ctx.busy}
          onChange={(e) => {
            setBody(e.target.value);
            setInvalid(null);
          }}
          data-testid="action-note-body"
        />
        <p className="font-mono text-[11px] text-muted" data-testid="action-note-counter">
          {format(t.counter, { n: body.length, max: NOTE_MAX })}
        </p>
        <Button type="submit" variant="primary" loading={ctx.pending === "note"} disabled={ctx.busy} data-testid="action-note-submit">
          {t.submit}
        </Button>
      </form>
      <ResultNotice ctx={ctx} scope="note" />
    </Block>
  );
}

// --------------------------------------------------------------------------- panel

/**
 * Renders only what `allowed` permits (the server re-checks every request).
 * Every state change names the version it was based on; one request at a time.
 */
export function ActionsPanel({
  detail,
  labels,
  conflict,
  onReload,
  onUpdated,
  onConflict,
  onNoteAdded,
}: {
  detail: IncidentDetail;
  labels: IncidentLabels;
  conflict: boolean;
  onReload: () => void;
  onUpdated: (detail: IncidentDetail) => void;
  onConflict: () => void;
  onNoteAdded: () => void;
}) {
  const [pending, setPending] = useState<ActionName | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const inFlight = useRef(false);

  const run: Ctx["run"] = async (name, call, onOk) => {
    if (inFlight.current) return false;
    inFlight.current = true;
    setPending(name);
    setResult(null);
    const r = await call();
    inFlight.current = false;
    setPending(null);
    if (r.ok) {
      onOk(r.data);
      setResult({ scope: scopeOf(name), kind: "ok", message: labels.actions.success[scopeOf(name)] });
      return true;
    }
    if (isConflict(r.failure)) {
      onConflict();
      return false;
    }
    setResult({ scope: scopeOf(name), kind: "error", message: failureText(labels, r.failure) });
    return false;
  };

  const ctx: Ctx = { detail, labels, busy: pending !== null, pending, result, run, onUpdated, onNoteAdded };
  const t = labels.actions;
  const a = detail.allowed;
  const any = a.assign !== null || a.transitions.length > 0 || a.disposition || a.severity || a.note;

  return (
    <CardSection title={t.title} lead={t.lead} testId="incident-actions">
      <div className="space-y-5" aria-busy={pending !== null}>
        {conflict && (
          <div className="space-y-3">
            <Notice tone="warning" testId="incident-conflict">
              {labels.conflict.message}
            </Notice>
            <Button onClick={onReload} data-testid="incident-conflict-reload">
              {labels.conflict.reload}
            </Button>
          </div>
        )}
        {!any && <p className="text-sm text-muted">{t.none}</p>}
        <AssignSection ctx={ctx} />
        <TransitionSection ctx={ctx} />
        <DispositionSection ctx={ctx} />
        <SeveritySection ctx={ctx} />
        <NoteSection ctx={ctx} />
      </div>
    </CardSection>
  );
}
