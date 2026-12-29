"use client";

import { codeText } from "@/lib/code-text";
import { publicEnv } from "@/lib/env";
import type { ComponentState, ConnectionState } from "@/lib/health";

import { useHealth } from "./health-provider";
import { STATE_TONE } from "./status-pill";

export interface StatusPanelLabels {
  states: Record<ConnectionState, string>;
  stateHints: Record<ConnectionState, string>;
  components: { api: string; database: string; redis: string; localStore: string };
  componentStates: Record<ComponentState, string>;
  restrictionsTitle: string;
  restrictions: Record<string, string>;
  unknownRestriction: string;
  warningsTitle: string;
  warnings: Record<string, string>;
  unknownWarning: string;
  lastChecked: string;
  never: string;
  about: { title: string; ui: string; api: string; unknown: string; mismatch: string };
  retry: string;
}

const COMPONENT_TONE: Record<ComponentState, string> = {
  up: "text-success",
  degraded: "text-warning",
  down: "text-danger",
  unknown: "text-muted",
  not_used: "text-muted",
};

export function StatusPanel({ labels, locale }: { labels: StatusPanelLabels; locale: string }) {
  const { health, refresh } = useHealth();
  const checked = health.checkedAt
    ? new Intl.DateTimeFormat(locale, { timeStyle: "medium" }).format(new Date(health.checkedAt))
    : labels.never;

  const uiVersion = publicEnv.version;
  const versionMatch = health.version === uiVersion;

  const rows = [
    { key: "api", name: labels.components.api, state: health.api },
    {
      key: "database",
      // The Windows profile has no PostgreSQL: its readiness check measures the local JSON store.
      name: health.databaseKind === "local_json_store" ? labels.components.localStore : labels.components.database,
      state: health.database,
    },
    { key: "redis", name: labels.components.redis, state: health.redis },
  ] as const;

  return (
    <div className="card-surface overflow-hidden" data-testid="status-panel" data-state={health.state}>
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line p-5 sm:p-6">
        <div className="flex items-center gap-3" role="status" aria-live="polite">
          <span className={`size-2.5 rounded-full ${STATE_TONE[health.state]}`} aria-hidden />
          <div>
            <p className="font-display text-lg font-semibold text-fg">{labels.states[health.state]}</p>
            <p className="text-sm text-muted">{labels.stateHints[health.state]}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={refresh}
          className="touch-target rounded-md border border-line px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
        >
          {labels.retry}
        </button>
      </div>
      <dl className="divide-y divide-line">
        {rows.map((row) => (
          <div key={row.key} className="flex items-center justify-between px-5 py-3.5 sm:px-6">
            <dt className="text-sm text-fg">{row.name}</dt>
            <dd className={`font-mono text-xs tracking-wide uppercase ${COMPONENT_TONE[row.state]}`} data-testid={`component-${row.key}`}>
              {labels.componentStates[row.state]}
            </dd>
          </div>
        ))}
      </dl>
      {health.restrictions && health.restrictions.length > 0 && (
        <div className="border-t border-line px-5 py-3.5 sm:px-6" data-testid="status-restrictions">
          <p className="text-sm text-fg">{labels.restrictionsTitle}</p>
          <ul className="mt-1.5 space-y-1 text-xs text-muted">
            {health.restrictions.map((code) => (
              <li key={code} data-code={code}>{codeText(labels.restrictions, code, labels.unknownRestriction)}</li>
            ))}
          </ul>
        </div>
      )}
      {health.warnings && health.warnings.length > 0 && (
        <div className="border-t border-line px-5 py-3.5 sm:px-6" data-testid="status-warnings" role="note">
          <p className="text-sm font-medium text-warning">{labels.warningsTitle}</p>
          <ul className="mt-1.5 space-y-1 text-xs text-fg">
            {health.warnings.map((code) => (
              <li key={code} data-code={code}>{codeText(labels.warnings, code, labels.unknownWarning)}</li>
            ))}
          </ul>
        </div>
      )}
      {health.version !== undefined && (
        <div className="border-t border-line px-5 py-3.5 sm:px-6" data-testid="status-about"
          data-ui-version={uiVersion} data-api-version={health.version ?? ""} data-match={String(versionMatch)}>
          <p className="text-sm text-fg">{labels.about.title}</p>
          <dl className="mt-1.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 font-mono text-xs text-muted">
            <dt>{labels.about.ui}</dt><dd data-testid="about-ui-version">{uiVersion}</dd>
            <dt>{labels.about.api}</dt><dd data-testid="about-api-version">{health.version ?? labels.about.unknown}</dd>
          </dl>
          {!versionMatch && <p className="mt-1.5 text-xs font-medium text-warning" role="note" data-testid="about-version-mismatch">{labels.about.mismatch}</p>}
        </div>
      )}
      <p className="border-t border-line px-5 py-3 font-mono text-[11px] text-muted sm:px-6">
        {labels.lastChecked}: <time dateTime={health.checkedAt ?? undefined}>{checked}</time>
      </p>
    </div>
  );
}
