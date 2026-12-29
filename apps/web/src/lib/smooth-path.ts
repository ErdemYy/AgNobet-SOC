/** A smooth line through every point of a run, for a picture only: monotone cubic (Fritsch–Carlson), so between two
 * measurements it never rises above the higher or falls below the lower one. No value is invented and no gap is closed. */
export function smoothPath(points: readonly (readonly [number, number])[]): string {
  const f = (v: number) => v.toFixed(1), n = points.length;
  if (!n) return "";
  const slope = points.slice(1).map(([x, y], i) => (y - points[i]![1]) / (x - points[i]![0] || 1));
  const tangent = points.map((_, i) => {
    const a = slope[i - 1], b = slope[i];
    return a === undefined ? b ?? 0 : b === undefined ? a : a * b <= 0 ? 0 : 2 * a * b / (a + b);
  });
  return points.map(([x, y], i) => {
    if (!i) return `M${f(x)},${f(y)}`;
    const [px, py] = points[i - 1]!, third = (x - px) / 3;
    return `C${f(px + third)},${f(py + tangent[i - 1]! * third)},${f(x - third)},${f(y - tangent[i]! * third)},${f(x)},${f(y)}`;
  }).join("");
}
