/**
 * Decorative, original network illustration for the login screen: a drifting
 * constellation of nodes and links with a few quiet "signal" pulses. Pure SVG +
 * CSS (no canvas, no scripts), deterministic so server and client markup match,
 * and explicitly aria-hidden. All motion stops under `prefers-reduced-motion`.
 */
interface Node {
  x: number;
  y: number;
  r: number;
}

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const W = 800;
const H = 640;

function build() {
  const rand = rng(20261114);
  const nodes: Node[] = [];
  const rows = 6;
  const cols = 8;
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      const x = 50 + col * 100 + (row % 2) * 50 + (rand() - 0.5) * 46;
      const y = 50 + row * 108 + (rand() - 0.5) * 46;
      nodes.push({ x, y, r: 1.4 + rand() * 2 });
    }
  }
  const links: [number, number][] = [];
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      const d = Math.hypot(nodes[i]!.x - nodes[j]!.x, nodes[i]!.y - nodes[j]!.y);
      if (d < 128 && rand() > 0.28) links.push([i, j]);
    }
  }
  const flowing = new Set<number>();
  while (flowing.size < 9) flowing.add(Math.floor(rand() * links.length));
  const bright = new Set<number>();
  while (bright.size < 7) bright.add(Math.floor(rand() * nodes.length));
  return { nodes, links, flowing, bright };
}

const FIELD = build();

export function NetworkField({ className = "" }: { className?: string }) {
  const { nodes, links, flowing, bright } = FIELD;
  const core = nodes[19]!;
  return (
    <div className={`pointer-events-none select-none ${className}`} aria-hidden>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-full w-full" preserveAspectRatio="xMidYMid slice">
        <defs>
          <radialGradient id="net-fade" cx="50%" cy="50%" r="70%">
            <stop offset="0.35" stopColor="#fff" />
            <stop offset="1" stopColor="#000" />
          </radialGradient>
          <mask id="net-mask">
            <rect width={W} height={H} fill="url(#net-fade)" />
          </mask>
          <linearGradient id="net-line" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="var(--color-cyan)" />
            <stop offset="1" stopColor="var(--color-violet)" />
          </linearGradient>
          <radialGradient id="net-core" cx="50%" cy="50%" r="50%">
            <stop offset="0" stopColor="var(--color-primary)" stopOpacity="0.55" />
            <stop offset="1" stopColor="var(--color-primary)" stopOpacity="0" />
          </radialGradient>
        </defs>

        <g mask="url(#net-mask)">
          <g stroke="rgb(228 232 236 / 0.10)" strokeWidth="1">
            {links.map(([a, b], i) => (
              <line key={`l${i}`} x1={nodes[a]!.x} y1={nodes[a]!.y} x2={nodes[b]!.x} y2={nodes[b]!.y} />
            ))}
          </g>
          <g stroke="url(#net-line)" strokeWidth="1.4" strokeLinecap="round" opacity="0.75">
            {links.map(([a, b], i) =>
              flowing.has(i) ? (
                <line
                  key={`f${i}`}
                  className="net-flow"
                  style={{ animationDelay: `${-(i % 7) * 1.3}s` }}
                  x1={nodes[a]!.x}
                  y1={nodes[a]!.y}
                  x2={nodes[b]!.x}
                  y2={nodes[b]!.y}
                />
              ) : null,
            )}
          </g>
          <g>
            {nodes.map((n, i) => (
              <circle
                key={`n${i}`}
                cx={n.x}
                cy={n.y}
                r={n.r}
                fill={bright.has(i) ? "var(--color-cyan)" : "var(--color-fg)"}
                opacity={bright.has(i) ? 1 : 0.45}
                className={bright.has(i) ? "net-twinkle" : undefined}
                style={bright.has(i) ? { animationDelay: `${-(i % 5) * 1.1}s` } : undefined}
              />
            ))}
          </g>
        </g>

        <circle cx={core.x} cy={core.y} r="70" fill="url(#net-core)" />
        <circle cx={core.x} cy={core.y} r="26" fill="none" stroke="url(#net-line)" strokeOpacity="0.6" className="net-twinkle" />
        <circle cx={core.x} cy={core.y} r="9" fill="none" stroke="var(--color-fg)" strokeOpacity="0.5" />
        <circle cx={core.x} cy={core.y} r="3.6" fill="var(--color-fg)" />
      </svg>
    </div>
  );
}
