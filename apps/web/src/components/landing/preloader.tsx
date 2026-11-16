import { Wordmark } from "./brand";
import { IntroSeen } from "./intro-seen";

export const INTRO_COOKIE = "agn_intro";

/**
 * Short intro (fade starts at 1 s, gone by ~1.55 s), pure CSS: it fades
 * itself out without JavaScript and never blocks input (pointer-events: none,
 * aria-hidden). The orbit ring draws itself, the sentinel node and satellite
 * appear, the wordmark wipes in and a line fills — a timed transition, not a
 * progress value. Rendered only when the intro cookie is absent (once per
 * browser session).
 */
export function Preloader({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <>
      <div className="lp-preloader" aria-hidden data-testid="preloader">
        <div className="flex items-center gap-4 sm:gap-5">
          <svg viewBox="0 0 32 32" className="size-12 overflow-visible sm:size-14">
            <defs>
              <linearGradient id="agn-pre" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="var(--color-cyan)" />
                <stop offset="1" stopColor="var(--color-violet)" />
              </linearGradient>
            </defs>
            <ellipse
              className="lp-pre-orbit"
              cx="16"
              cy="16"
              rx="13"
              ry="6.5"
              fill="none"
              stroke="url(#agn-pre)"
              strokeWidth="1.6"
              pathLength={1}
              transform="rotate(-28 16 16)"
            />
            <circle className="lp-pre-core" cx="16" cy="16" r="4.2" fill="var(--color-fg-strong)" />
            <circle className="lp-pre-sat" cx="26.2" cy="10.4" r="1.9" fill="var(--color-primary)" />
          </svg>
          <span className="lp-pre-divider h-12 w-px bg-line-strong" />
          <span className="lp-pre-word">
            <Wordmark className="text-3xl sm:text-4xl" />
          </span>
        </div>
        <div className="lp-preloader-bar" />
      </div>
      <IntroSeen name={INTRO_COOKIE} />
    </>
  );
}
