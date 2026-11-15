import Link from "next/link";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import { loginUrl } from "@/lib/safe-redirect";

export type AuthStateLabels = Dictionary["auth"]["states"];

function StateCard({
  title,
  body,
  tone,
  testId,
  children,
}: {
  title: string;
  body: string;
  tone: "warning" | "danger";
  testId: string;
  children: React.ReactNode;
}) {
  return (
    <section role="alert" data-testid={testId} className="card-surface mx-auto max-w-2xl p-6 sm:p-8">
      <p className="section-index">
        <span className={tone === "warning" ? "text-warning" : "text-danger"}>●</span> {title}
      </p>
      <h2 className="mt-3 font-display text-2xl font-semibold text-fg">{title}</h2>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted">{body}</p>
      <div className="mt-6">{children}</div>
    </section>
  );
}

const ACTION =
  "inline-flex rounded-full bg-fg px-5 py-2.5 text-sm font-medium text-bg transition-transform hover:-translate-y-0.5";

/** Shown in place of module content after the session ended (any 401). */
export function SessionExpired({ labels, next }: { labels: AuthStateLabels; next: string }) {
  return (
    <StateCard title={labels.expiredTitle} body={labels.expiredBody} tone="warning" testId="session-expired">
      <Link href={loginUrl(next, "expired")} className={ACTION} data-testid="session-expired-login">
        {labels.expiredAction}
      </Link>
    </StateCard>
  );
}

/** Role-based denial. Nothing from the protected module is rendered or fetched. */
export function Forbidden({ labels, home = "/telemetry" }: { labels: AuthStateLabels; home?: string }) {
  return (
    <StateCard title={labels.forbiddenTitle} body={labels.forbiddenBody} tone="danger" testId="forbidden">
      <Link href={home} className={ACTION}>
        {labels.forbiddenAction}
      </Link>
    </StateCard>
  );
}

export function AuthUnavailable({ labels, retryHref }: { labels: AuthStateLabels; retryHref: string }) {
  return (
    <StateCard title={labels.unavailableTitle} body={labels.unavailableBody} tone="danger" testId="auth-unavailable">
      <a href={retryHref} className={ACTION}>
        {labels.unavailableAction}
      </a>
    </StateCard>
  );
}
