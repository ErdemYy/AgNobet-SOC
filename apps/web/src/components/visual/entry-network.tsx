/** Still, decorative network lines beside the sign-in form. It shows no data and does not move. */
const NODES: readonly (readonly [number, number, boolean?])[] = [
  [70, 90], [210, 60, true], [350, 130], [500, 70], [610, 170, true], [130, 210], [280, 250, true], [440, 230], [570, 310], [60, 330],
  [200, 380], [360, 360, true], [480, 420], [620, 460], [110, 500, true], [270, 520], [410, 560],
];
const LINKS: readonly (readonly [number, number, boolean?])[] = [
  [0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [1, 5], [1, 6, true], [2, 6], [2, 7], [3, 7], [4, 7], [4, 8], [5, 6], [6, 7], [7, 8], [5, 9], [5, 10],
  [6, 10], [6, 11, true], [7, 11], [8, 12], [11, 12], [9, 10], [10, 11], [8, 13], [12, 13], [9, 14], [10, 14], [10, 15], [11, 15], [12, 16], [15, 16], [14, 15], [4, 6, true], [11, 14, true],
];
export function EntryNetwork() {
  return <svg className="auth-net" viewBox="0 0 680 620" preserveAspectRatio="xMidYMin slice" aria-hidden>
    {LINKS.map(([a, b, main]) => <line key={`${a}-${b}`} x1={NODES[a]![0]} y1={NODES[a]![1]} x2={NODES[b]![0]} y2={NODES[b]![1]} data-main={main || undefined} />)}
    {NODES.map(([x, y, main]) => <circle key={`${x}-${y}`} cx={x} cy={y} r={main ? 5 : 3.5} data-main={main || undefined} />)}
  </svg>;
}
