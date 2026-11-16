import { BrandMark, Wordmark } from "./brand";
import { IntroSeen } from "./intro-seen";

export const INTRO_COOKIE = "agn_intro";

/**
 * Short intro (~1.5 s), pure CSS: it fades itself out without JavaScript and
 * never blocks input (pointer-events: none, aria-hidden). No percentage — the
 * line is a timed transition, not a fake progress value. Rendered only when
 * the intro cookie is absent, so it plays once per browser session.
 */
export function Preloader({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <>
      <div className="lp-preloader" aria-hidden data-testid="preloader">
        <div className="lp-preloader-mark flex items-center gap-4">
          <BrandMark className="size-12 sm:size-14" gradientId="agn-pre" />
          <span className="h-12 w-px bg-line-strong" />
          <Wordmark className="text-3xl sm:text-4xl" />
        </div>
        <div className="lp-preloader-bar" />
      </div>
      <IntroSeen name={INTRO_COOKIE} />
    </>
  );
}
