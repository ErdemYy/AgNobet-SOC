"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { LanguageSwitcher } from "@/components/shell/language-switcher";
import type { Locale } from "@/i18n/config";
import { welcomeLabels } from "@/i18n/welcome";
import { format } from "@/lib/format";
import { clampStep, readProgress, saveProgress, STEPS, welcomeTarget, welcomeUrl } from "@/lib/onboarding";
import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";
import { Readiness } from "./readiness";

/**
 * The four-step introduction. The step lives in the address, so back, forward and reload work by themselves. It calls
 * only read endpoints: no step starts monitoring, scans adapters or changes a setting.
 */
export function WelcomeView({ locale, language, step: rawStep, next: rawNext, windows }: {
  locale: Locale; language: { label: string } & Record<Locale, string>; step: number; next?: string | undefined; windows: boolean;
}) {
  const t = welcomeLabels[locale], router = useRouter();
  const { user, isAdmin } = useSession();
  const step = clampStep(rawStep), id = STEPS[step - 1]!, target = welcomeTarget(rawNext);
  const heading = useRef<HTMLHeadingElement>(null), shown = useRef(step);
  const userId = user?.id;

  useEffect(() => {
    if (!userId) return;
    const known = readProgress(userId);
    // Reading it again after "done" or "later" does not make it unfinished.
    if (!known || known.status === "open") saveProgress(userId, { status: "open", step });
  }, [userId, step]);
  useEffect(() => {
    if (shown.current === step) return;
    shown.current = step;
    heading.current?.focus();
  }, [step]);

  function leave(status: "later" | "done") {
    if (userId && !(status === "later" && readProgress(userId)?.status === "done")) saveProgress(userId, { status, step });
    router.push(target);
  }
  const title = { start: t.start, system: t.system, privacy: t.privacy, finish: t.finishStep }[id];
  const p = t.privacy;
  const settings: [string, string][] = !isAdmin ? []
    : windows ? [["/live", p.links.live], ["/admin/tablet", p.links.tablet]] : [["/sensors", p.links.sensors], ["/admin/users", p.links.users]];

  return <div className="wl" data-testid="welcome" data-step={step}>
    <ol className="wl-steps" aria-label={t.title}>
      {t.steps.map((name, i) => <li key={name} aria-current={i + 1 === step ? "step" : undefined} data-state={i + 1 < step ? "done" : undefined}><span>{name}</span></li>)}
    </ol>
    <p className="wl-count" data-testid="welcome-progress">{format(t.progress, { n: step, total: STEPS.length, name: t.steps[step - 1]! })}</p>
    <section className="wl-body" aria-labelledby="welcome-title">
      <h1 id="welcome-title" ref={heading} tabIndex={-1}>{title.title}</h1>
      <p>{title.lead}</p>
      {id === "start" && <ul className="wl-cards" data-testid="welcome-answers">{t.answers.map(([icon, name, text]) => <li key={name}><Icon name={icon} size={24} /><h2>{name}</h2><p>{text}</p></li>)}</ul>}
      {id === "start" && <dl className="wl-rows">
        <div><dt>{t.start.language}</dt><dd><LanguageSwitcher current={locale} labels={language} /></dd></div>
        <div><dt>{t.start.role}</dt><dd data-testid="welcome-role">{isAdmin ? t.start.roles.admin : t.start.roles.analyst}</dd></div>
        <div><dt>{t.start.sees}</dt><dd>{t.start.seesText}</dd></div>
        <div><dt>{t.start.limits}</dt><dd>{t.start.limitsText}</dd></div>
      </dl>}
      {id === "system" && <Readiness labels={t.system} windows={windows} />}
      {id === "privacy" && <dl className="wl-rows">
        <div><dt>{p.collected}</dt><dd>{windows ? p.collectedWindows : p.collectedServer}</dd></div>
        <div><dt>{p.masking}</dt><dd>{windows ? p.maskingWindows : p.maskingServer}</dd></div>
        <div><dt>{p.retention}</dt><dd>{p.retentionText}</dd></div>
        <div><dt>{p.source}</dt><dd>{p.sourceText}</dd></div>
        <div data-testid="welcome-editable"><dt>{p.editable}</dt><dd>{!isAdmin ? p.editableAnalyst : windows ? p.editableAdmin : p.editableAdminServer}
          {settings.length > 0 && <span className="wl-links">{settings.map(([href, label]) => <Link key={href} href={href} className="cc-link">{label}</Link>)}</span>}</dd></div>
      </dl>}
      {id === "finish" && windows && <ol className="wl-how" data-testid="welcome-how">{t.how.map(([name, text], i) => <li key={name}><b aria-hidden>{i + 1}</b><div><h2>{name}</h2><p>{text}</p></div></li>)}</ol>}
      {id === "finish" && <details className="wl-guide" data-testid="welcome-guide"><summary>{t.finishStep.guide}</summary>
        <ol>{t.finishStep.items.map(i => <li key={i.href}><Link href={i.href} className="cc-link">{i.name}</Link><br />{i.text}</li>)}</ol>
      </details>}
    </section>
    <div className="wl-actions">
      {step < STEPS.length
        ? <Link className="auth-button" href={welcomeUrl(step + 1, target)} data-testid="welcome-next">{t.next}</Link>
        : <button type="button" className="auth-button" onClick={() => leave("done")} data-testid="welcome-finish">{target === DEFAULT_AFTER_LOGIN ? t.finish : t.finishTo}</button>}
      {step > 1 && <Link className="auth-button" data-kind="quiet" href={welcomeUrl(step - 1, target)} data-testid="welcome-back">{t.back}</Link>}
      {step < STEPS.length && <button type="button" className="auth-button" data-kind="quiet" onClick={() => leave("later")} data-testid="welcome-later">{t.later}</button>}
    </div>
  </div>;
}
