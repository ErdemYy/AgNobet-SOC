/** A drawn net behind the screens outside the application. It is a picture of nothing measured: fixed places, a slow glow, and at
 * rest for whoever asks for less motion. No request, no script. */
const NODES = [[6, 22], [17, 9], [28, 26], [41, 12], [55, 24], [69, 10], [83, 21], [95, 8], [10, 48], [24, 60], [77, 55], [92, 42], [5, 78], [19, 90], [38, 82], [57, 92], [72, 80], [88, 88]] as const;
const LINKS = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [0, 8], [8, 9], [2, 9], [6, 11], [7, 11], [10, 11], [8, 12], [9, 13], [12, 13], [13, 14], [14, 15], [15, 16], [16, 17], [10, 16], [11, 17], [9, 14]] as const;

export function NetBackdrop() {
  return <div className="net-back" aria-hidden><svg viewBox="0 0 160 100" preserveAspectRatio="xMidYMid slice">
    {LINKS.map(([a, b], i) => <line key={i} x1={NODES[a][0] * 1.6} y1={NODES[a][1]} x2={NODES[b][0] * 1.6} y2={NODES[b][1]} />)}
    {LINKS.map(([a, b], i) => i % 5 === 1 && <line key={`l${i}`} className="net-light" pathLength={100} style={{ animationDelay: `${i * -0.9}s` }} x1={NODES[a][0] * 1.6} y1={NODES[a][1]} x2={NODES[b][0] * 1.6} y2={NODES[b][1]} />)}
    {NODES.map(([x, y], i) => <circle key={i} cx={x * 1.6} cy={y} r={i % 4 ? 0.42 : 0.7} />)}
  </svg></div>;
}
