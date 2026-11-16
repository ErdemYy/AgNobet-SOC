/**
 * Original AğNöbet brand marks for the landing page (same orbit-and-sentinel
 * mark as the app logo, drawn at display scale) and a set of original 5×5
 * dot-matrix glyphs used as section and list markers.
 */

export function BrandMark({ className = "size-8", gradientId = "agn-mark" }: { className?: string; gradientId?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--color-cyan)" />
          <stop offset="1" stopColor="var(--color-violet)" />
        </linearGradient>
      </defs>
      <ellipse cx="16" cy="16" rx="13" ry="6.5" fill="none" stroke={`url(#${gradientId})`} strokeWidth="1.6" transform="rotate(-28 16 16)" />
      <circle cx="16" cy="16" r="4.2" fill="var(--color-fg-strong)" />
      <circle cx="26.2" cy="10.4" r="1.9" fill="var(--color-primary)" />
    </svg>
  );
}

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span className={`font-display font-semibold tracking-tight text-fg-strong ${className}`}>
      Ağ<span className="text-primary">Nöbet</span>
    </span>
  );
}

/** 5×5 patterns ("#" = lit). Original designs, one per concept. */
const GLYPHS = {
  scan: ["#.#.#", ".....", "#.#.#", ".....", "#.#.#"],
  key: [".###.", ".#.#.", ".###.", "..#..", "..##."],
  pulse: [".....", "#...#", "##.##", "#.#.#", "....."],
  tunnel: ["#####", ".....", "#.#.#", ".....", "#####"],
  dice: ["##..#", "#..##", ".#.#.", "##..#", ".##.#"],
  upload: ["..#..", ".###.", "#.#.#", "..#..", "..#.."],
  node: [".....", ".#.#.", "..#..", ".#.#.", "....."],
  shield: ["#####", "#...#", "#.#.#", ".#.#.", "..#.."],
  check: [".....", "....#", "...#.", "#.#..", ".#..."],
  plus: ["..#..", "..#..", "#####", "..#..", "..#.."],
} as const;

export type GlyphName = keyof typeof GLYPHS;

export function Glyph({ name, className = "size-5" }: { name: GlyphName; className?: string }) {
  return (
    <svg viewBox="0 0 5 5" className={className} aria-hidden shapeRendering="crispEdges">
      {GLYPHS[name].flatMap((row, y) =>
        [...row].map((c, x) => (c === "#" ? <rect key={`${x}-${y}`} x={x + 0.12} y={y + 0.12} width={0.76} height={0.76} fill="currentColor" /> : null)),
      )}
    </svg>
  );
}

export function ArrowIcon({ className = "size-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M3 8h10M9 4l4 4-4 4" />
    </svg>
  );
}
