"use client";

import { alertTitle } from "@/i18n/alert-names";
import Link from "next/link";
import type { ReactNode } from "react";

import { codeText } from "@/lib/code-text";
import { useSession } from "@/components/auth/session-provider";
import { endpointName } from "@/lib/command-center";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getTimeline, isUuid, type Timeline, type TimelineEntry, type UserRef } from "@/lib/incidents";
import type { Rec } from "@/lib/validate";

import { Skeleton } from "../telemetry/shared";
import { CardSection, FailurePanel, useLoad, useRetry, type IncidentLabels } from "./shared";

const dStr = (d: Rec, k: string): string | null => (typeof d[k] === "string" ? (d[k] as string) : null);
const dNum = (d: Rec, k: string): number | null => (typeof d[k] === "number" && Number.isFinite(d[k]) ? (d[k] as number) : null);

const BASIS_STYLE: Record<TimelineEntry["time_basis"], string> = {
  event: "border-cyan/50 bg-cyan/10 text-cyan",
  processing: "border-line-strong bg-surface text-muted",
  analyst: "border-violet/50 bg-violet/10 text-violet",
};

const DOT_STYLE: Record<TimelineEntry["time_basis"], string> = {
  event: "bg-cyan",
  processing: "bg-muted",
  analyst: "bg-violet",
};

function Line({ children }: { children: ReactNode }) {
  return <p className="text-sm leading-relaxed text-muted [overflow-wrap:anywhere]">{children}</p>;
}

function EntryBody({
  entry,
  labels,
  locale,
  userName,
}: {
  entry: TimelineEntry;
  labels: IncidentLabels;
  locale: string;
  userName: (id: string | null) => string;
}) {
  const t = labels.timeline;
  const d = entry.details;
  const status = (v: string | null) => (v ? ((labels.status as Record<string, string>)[v] ?? v) : "—");
  const severity = (v: string | null) => (v ? ((labels.severity as Record<string, string>)[v] ?? v) : "—");
  const disposition = (v: string | null) => (v ? ((labels.dispositions as Record<string, string>)[v] ?? v) : "—");
  const rule = (v: string | null) => (v ? codeText(labels.rules, v, labels.unknownValue) : null);
  const relation = (v: string | null) => (v ? codeText(labels.relations, v, labels.unknownValue) : null);
  const reason = dStr(d, "reason");
  const reasonLine = reason ? (
    <Line>
      <span className="text-fg">{t.reason}:</span> <span className="whitespace-pre-wrap">{reason}</span>
    </Line>
  ) : null;

  switch (entry.kind) {
    case "observations":
    case "signal_detected": {
      const raw = dStr(d, locale === "en" ? "title_en" : "title_tr");
      const title = raw && alertTitle(raw, locale);
      const src = dStr(d, "src_ip");
      const dst = dStr(d, "dst_ip");
      const n = dNum(d, "evidence_count");
      return (
        <>
          <Line>
            <span className="text-fg">{title ?? "—"}</span>
          </Line>
          <Line>
            <span className="font-mono text-xs">
              {dStr(d, "detector")}.{dStr(d, "rule")}
              {src ? ` · ${endpointName(src, locale)}${dst ? ` → ${endpointName(dst, locale)}` : ""}` : ""}
              {n !== null ? ` · ${format(t.evidenceCount, { n })}` : ""}
            </span>
          </Line>
        </>
      );
    }
    case "incident_created":
      return (
        <>
          <Line>{status(entry.to_status)}</Line>
          <Line>
            <span className="font-mono text-xs">
              {rule(dStr(d, "rule")) ?? "—"} · v{dStr(d, "rule_version") ?? "—"} · {dStr(d, "config_version") ?? "—"}
            </span>
          </Line>
        </>
      );
    case "correlation_matched": {
      const text = dStr(d, locale === "en" ? "explanation_en" : "explanation_tr");
      const gap = dNum(d, "gap_seconds");
      return (
        <>
          {text && (
            <p className="text-sm leading-relaxed text-fg [overflow-wrap:anywhere]" data-testid="timeline-explanation">
              {text}
            </p>
          )}
          <Line>
            <span className="font-mono text-xs">
              {rule(dStr(d, "rule")) ?? "—"}
              {relation(dStr(d, "relation")) ? ` · ${relation(dStr(d, "relation"))}` : ""}
              {gap !== null ? ` · ${format(t.gap, { gap })}` : ""}
            </span>
          </Line>
        </>
      );
    }
    case "score_set": {
      const score = dNum(d, "score");
      return <Line>{format(t.scoreSet, { score: score !== null ? score.toFixed(1) : "—", severity: severity(dStr(d, "severity")) })}</Line>;
    }
    case "score_changed": {
      const from = dNum(d, "from_score");
      const to = dNum(d, "to_score");
      const fromSev = dStr(d, "from_severity");
      const toSev = dStr(d, "to_severity");
      return (
        <>
          <Line>{format(t.scoreChange, { from: from !== null ? from.toFixed(1) : "—", to: to !== null ? to.toFixed(1) : "—" })}</Line>
          {fromSev !== toSev && <Line>{format(t.severityChange, { from: severity(fromSev), to: severity(toSev) })}</Line>}
        </>
      );
    }
    case "signal_attached": {
      const role = dStr(d, "role");
      const ruleId = dStr(d, "rule");
      return (
        <Line>
          {format(t.attached, { role: role ? ((labels.signals.roles as Record<string, string>)[role] ?? role) : "—" })}
          {ruleId ? ` · ${rule(ruleId)}` : ""}
          {d.late === true ? ` · ${t.lateAttached}` : ""}
        </Line>
      );
    }
    case "duplicate_recorded":
      return <Line>{t.duplicateNote}</Line>;
    case "related_activity_after_closure": {
      const id = dStr(d, "new_incident_id");
      return id && isUuid(id) ? (
        <Line>
          <Link href={`/incidents/${id}`} className="text-primary underline-offset-2 hover:underline">
            {t.relatedOpen}
          </Link>
        </Line>
      ) : null;
    }
    case "assigned": {
      const localAssignee = dStr(d, "assignee_id");
      return <Line>{localAssignee === "" ? labels.unassigned
        : format(t.assignedTo, { name: userName(dStr(d, "to_assignee") ?? localAssignee) })}</Line>;
    }
    case "unassigned":
      return <Line>{format(t.unassignedFrom, { name: userName(dStr(d, "from_assignee")) })}</Line>;
    case "status_changed":
    case "reopened":
      return (
        <>
          <Line>{format(t.statusChange, { from: status(entry.from_status), to: status(entry.to_status) })}</Line>
          {entry.kind === "reopened" && <Line>{t.reopenedNote}</Line>}
          {reasonLine}
        </>
      );
    case "disposition_set":
      return (
        <>
          <Line>{dStr(d, "disposition") ? disposition(dStr(d, "disposition"))
            : format(t.statusChange, { from: disposition(dStr(d, "from")), to: disposition(dStr(d, "to")) })}</Line>
          {reasonLine}
        </>
      );
    case "severity_changed":
      return (
        <>
          <Line>
            {dStr(d, "severity") ? severity(dStr(d, "severity"))
              : format(t.severityChange, { from: severity(dStr(d, "from")), to: severity(dStr(d, "to")) })}
            {d.override === null ? ` · ${t.overrideRevert}` : ""}
          </Line>
          {reasonLine}
        </>
      );
    case "note":
      return (
        // Analyst text: always rendered as text (React escapes it); never as HTML.
        <p className="rounded-md border border-line bg-surface/60 px-3 py-2 text-sm leading-relaxed whitespace-pre-wrap text-fg [overflow-wrap:anywhere]" data-testid="timeline-note-body">
          {entry.body}
        </p>
      );
    default:
      return reasonLine;
  }
}

function TimelineList({ timeline, labels, locale, known }: { timeline: Timeline; labels: IncidentLabels; locale: string; known: UserRef[] }) {
  const t = labels.timeline;
  const names = new Map<string, string>([...known, ...timeline.users].map((u) => [u.id, u.display_name]));
  for (const e of timeline.entries) if (e.actor) names.set(e.actor.id, e.actor.display_name);
  const userName = (id: string | null) => (id ? (names.get(id) ?? `${t.unknownUser} (${id.slice(0, 8)})`) : t.unknownUser);

  const noteIds = new Set(timeline.entries.filter(e => e.kind === "note" && e.note_id).map(e => e.note_id));
  const entries = timeline.entries.flatMap(e => {
    if (e.kind !== "note_added") return [e];
    // The local Windows API can carry the note body on the audit entry itself.
    if (!e.body || (e.note_id && noteIds.has(e.note_id))) return [];
    if (e.note_id) noteIds.add(e.note_id);
    return [{...e, kind: "note"}];
  });
  if (entries.length === 0) return <p className="text-sm text-muted">{t.empty}</p>;

  return (
    <ol className="relative space-y-5 border-l border-line pl-5" data-testid="incident-timeline-list">
      {entries.map((e, i) => {
        const kindLabel = codeText(labels.history, e.kind, labels.unknownValue);
        const actor = e.actor ? e.actor.display_name : e.actor_type === "system" ? t.actorSystem : e.actor_type === "user" ? t.unknownUser : null;
        const when = e.time_basis === "event" && e.end_time ? format(t.span, { start: formatDateTime(e.time), end: formatDateTime(e.end_time) }) : formatDateTime(e.time);
        return (
          <li key={`${e.kind}-${e.time}-${e.signal_id ?? e.note_id ?? i}-${i}`} className="relative min-w-0" data-testid="timeline-entry" data-kind={e.kind} data-basis={e.time_basis}>
            <span className={`absolute top-1.5 -left-[1.6rem] size-2 rounded-full ${DOT_STYLE[e.time_basis]}`} aria-hidden />
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
              <span
                className={`inline-flex items-center rounded-full border px-2 py-0.5 font-mono text-[10px] tracking-wider uppercase ${BASIS_STYLE[e.time_basis]}`}
                title={t.basisHint[e.time_basis]}
                data-testid="timeline-basis"
              >
                {t.basis[e.time_basis]}
              </span>
              <span className="text-sm font-medium text-fg">{kindLabel}</span>
              {actor && (
                <span className="font-mono text-[11px] text-muted" data-testid="timeline-actor">
                  {actor}
                </span>
              )}
            </div>
            <p className="mt-0.5 font-mono text-[11px] text-muted [overflow-wrap:anywhere]" data-testid="timeline-time">
              {when}
            </p>
            <div className="mt-1.5 space-y-1">
              <EntryBody entry={e} labels={labels} locale={locale} userName={userName} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/** Loads and shows the case timeline; `reloadKey` re-fetches it (after an action or a conflict reload). */
export function TimelineSection({ id, reloadKey, labels, locale, known }: { id: string; reloadKey: number; labels: IncidentLabels; locale: string; known: UserRef[] }) {
  const { request } = useSession();
  const [retry, setRetry] = useRetry();
  const state = useLoad((s) => getTimeline(request, id, s), [request, id, reloadKey, retry]);
  const t = labels.timeline;
  return (
    <CardSection title={t.title} lead={t.lead} testId="incident-timeline" id="incident-timeline">
      <div data-testid="incident-timeline-state" data-state={state.status}>
        {state.status === "loading" && (
          <div role="status" className="space-y-2" data-testid="timeline-loading">
            <p className="sr-only">{t.loading}</p>
            <Skeleton className="h-10" />
            <Skeleton className="h-10" />
          </div>
        )}
        {state.status === "error" && (
          <FailurePanel
            testId="timeline-error"
            title={t.errorTitle}
            body={errorMessage(labels.errors, state.failure)}
            retryLabel={t.retry}
            retryTestId="timeline-retry"
            onRetry={setRetry}
          />
        )}
        {state.status === "ready" && (
          <>
            {state.data.truncated && (
              <p className="mb-3 text-xs text-warning" role="status" data-testid="timeline-truncated">
                {t.truncated}
              </p>
            )}
            <TimelineList timeline={state.data} labels={labels} locale={locale} known={known} />
          </>
        )}
      </div>
    </CardSection>
  );
}
