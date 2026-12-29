import Link from "next/link";
import { codeText } from "@/lib/code-text";
import { format, formatDateTime } from "@/lib/format";
import { detectionKind, signatureId } from "@/lib/detections";
import { ENTITY_ROLES, mitreUrl, titleOf, type EntityRole, type IncidentDetail, type MemberSignal } from "@/lib/incidents";

import { DataTable, type Column } from "../ui/data-table";
import { Chip } from "../ui/primitives";
import { CardSection, flowText, SeverityChip, type IncidentLabels } from "./shared";

/** Member signals with the independence the score recorded for each one. */
export function SignalsSection({ detail, labels, locale }: { detail: IncidentDetail; labels: IncidentLabels; locale: string }) {
  const t = labels.signals;
  const scored = new Map(detail.score_breakdown.signals.map((s) => [s.signal_id, s]));
  const roles = t.roles as Record<string, string>;

  const columns: Column<MemberSignal>[] = [
    {
      key: "signal",
      header: t.columns.signal,
      cell: (s) => (
        <span className="min-w-0 text-right md:text-left">
          <Link href={`/detections?signal=${encodeURIComponent(s.id)}`} className="block text-sm text-primary underline [overflow-wrap:anywhere]" data-testid="incident-signal-title">
            {titleOf(s, locale)}
          </Link>
          <span className="mt-0.5 block font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
            {s.detector}.{s.rule} · {format(t.evidenceCount, { n: s.evidence_count })}
          </span>
          <span className="mt-1 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <Chip tone={detectionKind(s.detector) === "signature" ? "primary" : "muted"} testId="incident-signal-kind" data={detectionKind(s.detector)}>
              {t.kind[detectionKind(s.detector)]}
            </Chip>
            {signatureId(s.rule) !== null && (
              <span className="font-mono text-[11px] text-fg" data-testid="incident-signal-sid">{format(t.sid, { sid: signatureId(s.rule)! })}</span>
            )}
          </span>
        </span>
      ),
    },
    {
      key: "relation",
      header: `${t.columns.role} · ${t.columns.relation}`,
      className: "text-xs",
      cell: (s) => (
        <span className="flex min-w-0 flex-col items-end gap-1 text-right md:items-start md:text-left">
          <Chip tone={s.role === "duplicate" ? "muted" : "primary"}>{roles[s.role] ?? s.role}</Chip>
          {s.rule_id ? (
            <>
              <span className="block text-fg" data-code={s.rule_id}>{codeText(labels.rules, s.rule_id, labels.unknownValue)}</span>
              {s.relation && <span className="block text-muted" data-code={s.relation}>{codeText(labels.relations, s.relation, labels.unknownValue)}</span>}
            </>
          ) : (
            <span className="text-muted">{t.noRelation}</span>
          )}
        </span>
      ),
    },
    {
      key: "severity",
      header: `${t.columns.severity} · ${t.columns.confidence}`,
      cell: (s) => (
        <span className="flex flex-col items-end gap-1 md:items-start">
          <SeverityChip severity={s.severity} labels={labels} testId="incident-signal-severity" />
          <span className="font-mono text-[11px] text-muted">
            {s.confidence.toFixed(2)} · {t.confidenceHeuristic}
          </span>
        </span>
      ),
    },
    {
      key: "flow",
      header: t.columns.flow,
      className: "font-mono text-xs",
      cell: (s) => <span className="min-w-0 text-right break-all md:text-left">{flowText(s, locale)}</span>,
    },
    {
      key: "independence",
      header: `${t.columns.observed} · ${t.columns.independence}`,
      className: "font-mono text-xs",
      cell: (s) => {
        const sc = scored.get(s.id);
        const value = sc ? sc.independence : s.independence;
        const counted = sc ? sc.counted : s.role !== "duplicate" && value > 0;
        return (
          <span className="min-w-0 text-right md:text-left">
            <span className="block">{formatDateTime(s.first_observed_at)}</span>
            <span className="block text-muted">→ {formatDateTime(s.last_observed_at)}</span>
            <span className="mt-1 block" data-testid="incident-signal-independence" data-counted={counted ? "true" : "false"}>
              <span className="block text-fg">{value.toFixed(2)}</span>
              {!counted && <span className="block text-warning">{s.role === "duplicate" ? labels.risk.duplicateNotCounted : labels.risk.notCounted}</span>}
            </span>
          </span>
        );
      },
    },
  ];

  return (
    <CardSection title={t.title} lead={t.lead} testId="incident-signals" id="incident-signals">
      <div className="cc-datatable cc-bleed"><DataTable
        columns={columns}
        rows={detail.signals}
        rowKey={(s) => s.id}
        rowTestId="incident-signal-row"
        label={t.title}
        testId="incident-signals-table"
        rowAttrs={(s) => ({ "data-signal-id": s.id, "data-role": s.role, "data-detector": s.detector })}
      /></div>
      {detail.duplicate_count > 0 && (
        <p className="mt-3 text-xs text-muted" data-testid="incident-duplicates">
          {format(labels.detail.duplicates, { n: detail.duplicate_count })}
        </p>
      )}
    </CardSection>
  );
}

export function EntitiesSection({ detail, labels }: { detail: IncidentDetail; labels: IncidentLabels }) {
  const t = labels.entities;
  const roles = t.roles as Record<EntityRole, string>;
  return (
    <CardSection title={t.title} testId="incident-entities">
      {detail.entities.length === 0 ? (
        <p className="text-sm text-muted">{t.none}</p>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2">
          {ENTITY_ROLES.map((role) => {
            const list = detail.entities.filter((e) => e.role === role);
            if (list.length === 0) return null;
            return (
              <div key={role} data-role={role}>
                <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{roles[role]}</h3>
                <ul className="mt-2 space-y-1.5">
                  {list.map((e) => (
                    <li key={`${e.kind}-${e.value}`} className="flex flex-wrap items-baseline gap-x-2 font-mono text-xs" data-testid="incident-entity" data-role={e.role} data-kind={e.kind}>
                      <span className="min-w-0 text-fg [overflow-wrap:anywhere]">{e.value}</span>
                      <span className="text-[10px] tracking-wider text-muted uppercase">{e.kind}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      )}
    </CardSection>
  );
}

export function MitreSection({ detail, labels }: { detail: IncidentDetail; labels: IncidentLabels }) {
  const t = labels.mitre;
  return (
    <CardSection title={t.title} testId="incident-mitre">
      {detail.mitre_techniques.length === 0 ? (
        <p className="text-sm text-muted" data-testid="incident-mitre-none">
          {t.none}
        </p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {detail.mitre_techniques.map((id) => {
            const url = mitreUrl(id);
            return (
              <li key={id}>
                {url ? (
                  <a
                    href={url}
                    target="_blank"
                    rel="noreferrer noopener"
                    aria-label={format(t.open, { id })}
                    data-testid="incident-mitre-link"
                    className="inline-flex items-center rounded-full border border-primary/40 bg-primary/10 px-2.5 py-0.5 font-mono text-[11px] tracking-wide text-primary transition-colors hover:bg-primary/20"
                  >
                    {id}
                  </a>
                ) : (
                  <Chip tone="primary">{id}</Chip>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <p className="mt-3 text-xs leading-relaxed text-muted">{t.note}</p>
    </CardSection>
  );
}
