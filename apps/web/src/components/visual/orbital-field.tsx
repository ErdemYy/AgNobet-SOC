/**
 * Decorative, original orbital-network illustration for the hero (pure SVG + CSS).
 * It is explicitly decorative (aria-hidden) and depicts no data. The interactive
 * 3D Orbital Threat Map is a later phase (React Three Fiber).
 */
const NODES = [
  { r: 120, a: 18, s: 3 },
  { r: 120, a: 205, s: 2.2 },
  { r: 190, a: 72, s: 2.6 },
  { r: 190, a: 160, s: 2 },
  { r: 190, a: 300, s: 3.2 },
  { r: 260, a: 40, s: 2 },
  { r: 260, a: 128, s: 2.8 },
  { r: 260, a: 236, s: 2.2 },
  { r: 260, a: 338, s: 2.4 },
];

function polar(r: number, deg: number) {
  const rad = (deg * Math.PI) / 180;
  return { x: 300 + r * Math.cos(rad), y: 300 + r * Math.sin(rad) };
}

export function OrbitalField({ className = "" }: { className?: string }) {
  return (
    <div className={`pointer-events-none select-none ${className}`} aria-hidden>
      <svg viewBox="0 0 600 600" className="h-full w-full overflow-visible">
        <defs>
          <radialGradient id="agn-core" cx="50%" cy="45%" r="55%">
            <stop offset="0" stopColor="#1d2a66" />
            <stop offset="0.55" stopColor="#0b0f24" />
            <stop offset="1" stopColor="#000" />
          </radialGradient>
          <radialGradient id="agn-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0" stopColor="var(--color-primary)" stopOpacity="0.35" />
            <stop offset="1" stopColor="var(--color-primary)" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="agn-rim" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="var(--color-cyan)" />
            <stop offset="1" stopColor="var(--color-violet)" />
          </linearGradient>
        </defs>

        <circle cx="300" cy="300" r="290" fill="url(#agn-glow)" />

        <g className="orbit-spin-slow">
          {[120, 190, 260].map((r) => (
            <circle key={r} cx="300" cy="300" r={r} fill="none" stroke="rgb(228 232 236 / 0.09)" strokeDasharray={r === 190 ? "2 6" : undefined} />
          ))}
          {NODES.map((n, i) => {
            const p = polar(n.r, n.a);
            return <circle key={i} cx={p.x} cy={p.y} r={n.s} fill={i % 3 === 0 ? "var(--color-cyan)" : "var(--color-fg)"} opacity={0.85} />;
          })}
          {NODES.slice(0, 6).map((n, i) => {
            const a = polar(n.r, n.a);
            const b = polar(NODES[(i + 3) % NODES.length]!.r, NODES[(i + 3) % NODES.length]!.a);
            return <line key={`l${i}`} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="rgb(91 120 255 / 0.18)" />;
          })}
        </g>

        <ellipse cx="300" cy="300" rx="250" ry="70" fill="none" stroke="url(#agn-rim)" strokeOpacity="0.55" transform="rotate(-18 300 300)" className="orbit-pulse" />

        <circle cx="300" cy="300" r="86" fill="url(#agn-core)" stroke="rgb(155 84 255 / 0.45)" />
        <circle cx="300" cy="300" r="86" fill="none" stroke="url(#agn-rim)" strokeOpacity="0.7" strokeDasharray="1 540" strokeWidth="3" className="orbit-spin" />
      </svg>
    </div>
  );
}
