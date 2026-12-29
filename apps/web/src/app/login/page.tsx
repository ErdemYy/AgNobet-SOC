import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LoginForm } from "@/components/auth/login-form";
import { SessionProvider } from "@/components/auth/session-provider";
import { EntryFrame } from "@/components/shell/entry-frame";
import { Icon } from "@/components/shell/icons";
import { LogoMark } from "@/components/shell/logo";
import { FlowRing } from "@/components/akis/flow-ring";
import { getDictionary, getLocale } from "@/i18n/server";
import { sanitizeNext } from "@/lib/safe-redirect";
import { getServerSession } from "@/lib/server-session";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).auth.login;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

/** Sign-in. Nothing about the system, its network or its accounts is requested or shown before it succeeds. */
export default async function LoginPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const rawNext = typeof params.next === "string" ? params.next : undefined;
  const next = sanitizeNext(rawNext);
  const expired = params.reason === "expired";

  // Already signed in (valid session): skip the form.
  const current = await getServerSession();
  if (current.status === "ok") redirect(next);

  const locale = await getLocale();
  const { auth: { login: t }, language, nav } = getDictionary(locale);

  return <SessionProvider initialSession={null}>
    <EntryFrame locale={locale} language={language} home={t.home} skip={nav.skipToContent} split>
      <section className="auth-brand">
        {/* The mark of the product, at rest: before sign-in nothing is known about monitoring, so nothing may look as if it runs. */}
        <div className="auth-ring" aria-hidden><FlowRing mode="off" moving={false} /><LogoMark /></div>
        <div className="auth-brand-text">
          <h2>{t.brandLine}</h2>
          <ul>{t.points.map(p => <li key={p}><Icon name="shield" size={18} />{p}</li>)}</ul>
        </div>
      </section>
      <section className="auth-panel" aria-labelledby="login-title">
        <div className="auth-card">
          {/* The Windows launcher looks for this id to know that the interface is up. */}
          <h1 id="login-title">{t.title}</h1>
          <p className="auth-lead">{t.lead}</p>
          <LoginForm labels={t} next={next} expired={expired} />
          <div className="auth-notes">
            <p data-testid="login-admin-managed">{t.adminManaged}</p>
            <p>{t.sessionNote}</p>
          </div>
        </div>
      </section>
    </EntryFrame>
  </SessionProvider>;
}
