import Link from "next/link";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import { DEFAULT_AFTER_LOGIN, loginUrl } from "@/lib/safe-redirect";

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
      {/* It stands in place of the page, so it carries the page's heading. */}
      <h1 className="state-title" data-tone={tone}>{title}</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-muted">{body}</p>
      <div className="mt-6">{children}</div>
    </section>
  );
}

const ACTION = "auth-button";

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
export function Forbidden({ labels, home = DEFAULT_AFTER_LOGIN }: { labels: AuthStateLabels; home?: string }) {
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
