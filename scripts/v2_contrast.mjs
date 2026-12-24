#!/usr/bin/env node
/**
 * AğNöbet 2.0 (V2-01B) palette contrast check (WCAG 2.2 relative luminance). Prints a Markdown table and exits 1 when a pair
 * meant for text falls below its required ratio. Values mirror apps/web/src/app/v2.css (.cc-app tokens).
 *   node scripts/v2_contrast.mjs
 */
const palette = {
  bg: "#070c14", surface: "#0c1520", surface2: "#111c2a", fg: "#eef3f8", muted: "#93a1b5", mutedPrompt: "#8493a8",
  primary: "#37c6df", success: "#36ba88", warning: "#e8ad53", danger: "#e75665", sevHigh: "#ee8a4f", sevLow: "#6aa7e8",
  link: "#7fd8e8", navText: "#c2ccd9", subnav: "#aab7c8", axis: "#8191a7", critValue: "#f07a87", demoText: "#f5cd8f",
  pillCrit: "#ffb3bb", pillHigh: "#f8d49c", onPrimary: "#04141a", sidebar: "#09111b", node: "#0e1825",
  text2: "#a9b6c8", topoLink: "#5f7896", code: "#dfe7f0", tip: "#182333", lost: "#f6c1c7", lostNote: "#f3a2ab", series2: "#5d8fe6",
};

const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const lum = (hex) => { const n = parseInt(hex.slice(1), 16); return 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255); };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// [foreground, background, required ratio, use]
const pairs = [
  ["fg", "bg", 4.5, "body text"], ["fg", "surface", 4.5, "panel text"], ["muted", "bg", 4.5, "secondary text"],
  ["muted", "surface", 4.5, "secondary text on panels"], ["mutedPrompt", "surface2", 4.5, "prompt's proposed muted (rejected if < 4.5)"],
  ["primary", "bg", 4.5, "accent text"], ["primary", "surface", 4.5, "status values on panels"], ["link", "surface", 4.5, "links"],
  ["navText", "sidebar", 4.5, "sidebar items"], ["subnav", "sidebar", 4.5, "sidebar sub-items"], ["muted", "sidebar", 4.5, "sidebar status"],
  ["axis", "surface", 4.5, "chart axis labels"], ["muted", "node", 4.5, "topology node text"], ["critValue", "surface", 4.5, "critical status value"],
  ["warning", "surface", 4.5, "high status value"], ["demoText", "surface", 4.5, "DEMO label"],
  ["pillCrit", "surface", 4.5, "critical pill text"], ["pillHigh", "surface", 4.5, "high pill text"],
  ["success", "surface", 3, "status glyphs / large"], ["danger", "surface", 3, "status glyphs / large"], ["sevHigh", "surface", 3, "severity marks"],
  ["text2", "surface", 4.5, "metric labels, topology and chart notes"], ["text2", "tip", 4.5, "chart tooltip"], ["code", "surface2", 4.5, "masked endpoint names"],
  ["topoLink", "surface", 3, "topology links"], ["series2", "surface", 3, "data rate line"], ["critValue", "surface2", 4.5, "alert count on an endpoint"],
  ["lost", "surface", 4.5, "lost connection banner"], ["lostNote", "surface", 4.5, "lost connection note"], ["axis", "tip", 3, "tooltip border text"],
  ["sevLow", "surface", 3, "severity marks"], ["onPrimary", "primary", 4.5, "primary button / pressed language"],
];

let failed = 0;
console.log("| Foreground | Background | Ratio | Required | Use | Result |\n|---|---|---|---|---|---|");
for (const [f, b, need, use] of pairs) {
  const r = ratio(palette[f], palette[b]);
  const ok = r >= need;
  // The prompt's original muted (#8493a8) is measured for the record; it is not used in v2.css.
  if (!ok && f !== "mutedPrompt") failed += 1;
  console.log(`| ${f} ${palette[f]} | ${b} ${palette[b]} | ${r.toFixed(2)}:1 | ${need}:1 | ${use} | ${ok ? "PASS" : "FAIL"} |`);
}
process.exit(failed ? 1 : 0);
