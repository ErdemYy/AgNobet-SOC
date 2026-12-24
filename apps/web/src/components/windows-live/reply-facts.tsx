import type { Locale } from "@/i18n/config";
import { replyLabels } from "@/i18n/reply-observation";
import type { ReplyObservation } from "@/lib/live-ids";

/** DETECT-03B: the replies seen in one alert's window. Counts first, the share beside its denominator. */
export function ReplyFacts({ value: v, locale }: { value: ReplyObservation; locale: Locale }) {
  const t = replyLabels[locale];
  const n = (x: number | null) => (x === null ? t.unknown : x.toLocaleString(locale));
  const share = v.replyShare === null || v.replied === null || v.evaluable === null ? t.unknown
    : t.of(n(v.replied), n(v.evaluable), (v.replyShare * 100).toLocaleString(locale, { maximumFractionDigits: 1 }));
  const facts: [string, string, string][] = [
    [t.replied, share, "share"], [t.attempts, n(v.attempts), "attempts"], [t.repeated, n(v.repeatedSyn), "repeated"],
    [t.accepted, n(v.accepted), "accepted"], [t.refused, n(v.refused), "refused"],
    [t.completed, n(v.completed), "completed"], [t.peerData, n(v.peerData), "peer-data"],
  ];
  return <section className="space-y-1" aria-label={t.title} data-testid="ids-alert-replies" data-unavailable={v.unavailable ?? undefined}>
    <p className="text-xs text-muted">{t.title} · TCP · {t.direction[v.direction]} · {v.windowSeconds} {locale === "tr" ? "sn" : "s"}</p>
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm lg:grid-cols-4">
      {facts.map(([label, text, id]) => <div key={id}><dt className="text-xs text-muted">{label}</dt>
        <dd className="font-mono text-xs" data-testid={`ids-alert-replies-${id}`}>{text}</dd></div>)}
    </dl>
    {v.unavailable && <p className="text-xs" data-testid="ids-alert-replies-why">{t.why[v.unavailable]}</p>}
    <p className="text-xs text-muted">{t.note}</p>
  </section>;
}
