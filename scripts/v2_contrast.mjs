#!/usr/bin/env node
/**
 * AğNöbet 2.0 (V2-01B) palette contrast check (WCAG 2.2 relative luminance). Prints a Markdown table and exits 1 when a pair
 * meant for text falls below its required ratio. Values mirror apps/web/src/app/v2.css and akis.css (MASTER-08 palette).
 *   node scripts/v2_contrast.mjs
 */
const palette = {
  bg: "#090e1a", surface: "#0f1628", surface2: "#121b2e", inset: "#070b15", fg: "#eef3fb", muted: "#94a4be", text2: "#adbbd1",
  primary: "#4fe8d8", success: "#5fe3b2", warning: "#ffc473", danger: "#ff6b7a", sevHigh: "#ff9a62", sevLow: "#74b6ff",
  link: "#8df0e6", out: "#74b6ff", onPrimary: "#031518", tabOn: "#0f2c3b", tabOnText: "#dffaf8", fieldLine: "#53698c",
  critValue: "#ff8d86", node: "#697c98", tip: "#121e33", code: "#e7ecf4",
};

const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const lum = (hex) => { const n = parseInt(hex.slice(1), 16); return 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255); };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// [foreground, background, required ratio, use]
const pairs = [
  ["fg", "bg", 4.5, "body text"], ["fg", "surface", 4.5, "panel text"], ["muted", "bg", 4.5, "secondary text"],
  ["muted", "surface", 4.5, "secondary text on panels"], ["muted", "surface2", 4.5, "secondary text on raised rows"],
  ["text2", "surface", 4.5, "column titles, notes"], ["text2", "tip", 4.5, "chart tooltip"], ["code", "tip", 4.5, "chart tooltip values"],
  ["primary", "bg", 4.5, "status text, incoming traffic"], ["primary", "surface", 4.5, "status values on panels"], ["link", "surface", 4.5, "links"],
  ["out", "bg", 4.5, "outgoing traffic"], ["warning", "bg", 4.5, "warning text"], ["warning", "surface", 4.5, "medium severity"],
  ["danger", "bg", 4.5, "serious risk"], ["danger", "surface", 4.5, "critical severity"], ["critValue", "surface2", 4.5, "alert count"],
  ["sevHigh", "surface", 4.5, "high severity"], ["sevLow", "surface", 4.5, "low severity"], ["success", "surface", 4.5, "accepted state"],
  ["onPrimary", "primary", 4.5, "main button"], ["tabOnText", "tabOn", 4.5, "chosen tab"], ["muted", "inset", 4.5, "field hint"],
  ["node", "surface", 3, "points without a rating"], ["fieldLine", "inset", 3, "border of a field"],
];

let failed = 0;
console.log("| Foreground | Background | Ratio | Required | Use | Result |\n|---|---|---|---|---|---|");
for (const [f, b, need, use] of pairs) {
  const r = ratio(palette[f], palette[b]);
  const ok = r >= need;
  if (!ok) failed += 1;
  console.log(`| ${f} ${palette[f]} | ${b} ${palette[b]} | ${r.toFixed(2)}:1 | ${need}:1 | ${use} | ${ok ? "PASS" : "FAIL"} |`);
}
process.exit(failed ? 1 : 0);
