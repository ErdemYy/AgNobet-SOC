"use client";

import { useEffect, useRef } from "react";

/**
 * The ring of light behind the main button. It only repeats what the text says: calm and dim while monitoring is off,
 * flowing while it is on, a turning arc while a request is under way. While it is on, `flow` (0 to 1, from the measured
 * rate) lets it swell and run a little quicker. That is a feeling, not a reading: the rate itself stands beside it in words.
 *
 * Drawing stops in a hidden tab, outside the window, and whenever nothing moves (off, or animation paused).
 */
export type RingMode = "off" | "busy" | "on" | "unknown";

const LINES = 43, STEPS = 168, TICKS = 96, DOTS = 74, TAU = Math.PI * 2;
const FRAME_MS = 1000 / 30, FADE_MS = 900;

/** Sines and cosines of fixed angles, made once: a frame then needs a handful of new ones per line instead of tens of thousands. */
const table = (n: number, angle: (i: number) => number) => {
  const sin = new Float32Array(n), cos = new Float32Array(n);
  for (let i = 0; i < n; i += 1) { sin[i] = Math.sin(angle(i)); cos[i] = Math.cos(angle(i)); }
  return { sin, cos };
};
const WAVE = 57;
const turn = (k: number) => table(STEPS + 1, i => k * i / STEPS * TAU), RING = { a1: turn(1), a3: turn(3), a4: turn(4), a8: turn(8), a11: turn(11) };
const SIDE = { s7: table(WAVE, i => 7 * i / (WAVE - 1)), s15: table(WAVE, i => 15 * i / (WAVE - 1)) };

interface Look { energy: number; arc: number; flow: number }
const lookOf = (mode: RingMode): Look => ({ energy: mode === "on" ? 1 : mode === "busy" ? 0.55 : 0, arc: mode === "busy" ? 1 : 0, flow: 0 });

function draw(ctx: CanvasRenderingContext2D, w: number, h: number, cy: number, r: number, time: number, { energy, arc, flow }: Look) {
  ctx.clearRect(0, 0, w, h);
  const cx = w / 2, k = r / 142;
  ctx.globalCompositeOperation = "lighter";

  // Side waves: wide windows only, and only while something flows.
  const side = Math.max(0, cx - r * 1.75);
  if (side > 140 && energy > 0.02) {
    for (const dir of [-1, 1]) {
      const fade = ctx.createLinearGradient(cx + dir * r * 1.32, 0, cx + dir * cx, 0);
      fade.addColorStop(0, "rgba(79,232,216,0)");
      fade.addColorStop(0.35, "rgba(79,232,216,1)");
      fade.addColorStop(1, "rgba(116,182,255,0)");
      ctx.strokeStyle = fade;
      ctx.lineWidth = 1;
      for (let i = 0; i < 15; i += 1) {
        const f = i / 14, p = f * 4 - time * 0.9, q = time * 0.5 - f * 6;
        const ps = Math.sin(p), pc = Math.cos(p), qs = Math.sin(q), qc = Math.cos(q);
        ctx.beginPath();
        for (let s = 0; s < WAVE; s += 1) {
          const u = s / (WAVE - 1), x = cx + dir * (r * 1.32 + u * (cx - r * 1.32));
          const y = cy + (f - 0.5) * 92 * k * (0.35 + u) + (SIDE.s7.sin[s]! * pc + SIDE.s7.cos[s]! * ps) * 15 * k * u + (SIDE.s15.sin[s]! * qc + SIDE.s15.cos[s]! * qs) * 4 * k * u;
          if (s === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.globalAlpha = 0.17 * energy * Math.sin((f * 0.86 + 0.07) * Math.PI);
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
  }

  // The ring itself: thin wavy lines, brightest in the middle of the band.
  for (let i = 0; i < LINES; i += 1) {
    const f = i / (LINES - 1), wave = 0.42 + 0.5 * energy + 0.62 * flow * energy;
    // sin(n·a + p) = sin(n·a)·cos(p) + cos(n·a)·sin(p): only the four phases change with time.
    const p4 = time * 0.76 - 3.7 * f, p8 = time * 0.86 + 2 * f, p11 = 3 * f - time * 1.38;
    const s4 = 10 * Math.sin(p4), c4 = 10 * Math.cos(p4), s8 = 4.2 * Math.sin(p8), c8 = 4.2 * Math.cos(p8), s11 = 2.4 * Math.sin(p11), c11 = 2.4 * Math.cos(p11), s3 = 4 * Math.sin(time), c3 = 4 * Math.cos(time);
    ctx.beginPath();
    for (let s = 0; s <= STEPS; s += 1) {
      const rr = (126 + f * 22 + wave * (RING.a4.sin[s]! * c4 + RING.a4.cos[s]! * s4 + RING.a8.cos[s]! * c8 - RING.a8.sin[s]! * s8
        + RING.a11.sin[s]! * c11 + RING.a11.cos[s]! * s11 + RING.a3.cos[s]! * c3 - RING.a3.sin[s]! * s3)) * k;
      const x = cx + RING.a1.cos[s]! * rr, y = cy + RING.a1.sin[s]! * rr;
      if (s === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    const alpha = (0.09 + 0.23 * Math.sin(f * Math.PI) ** 6) * (0.34 + 0.66 * energy);
    ctx.strokeStyle = `rgba(${Math.round(28 + 70 * f)},${Math.round(225 - 78 * f)},${Math.round(157 + 53 * f)},${alpha.toFixed(3)})`;
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  // A fine dial around it: ticks and a few dots.
  for (let i = 0; i < TICKS; i += 1) {
    const a = i / TICKS * TAU, major = i % 8 === 0;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * 171 * k, cy + Math.sin(a) * 171 * k);
    ctx.lineTo(cx + Math.cos(a) * (major ? 178 : 174.5) * k, cy + Math.sin(a) * (major ? 178 : 174.5) * k);
    ctx.strokeStyle = `rgba(154,177,211,${((major ? 0.34 : 0.16) * (0.5 + 0.5 * energy)).toFixed(3)})`;
    ctx.stroke();
  }
  for (let i = 0; i < DOTS; i += 1) {
    const a = i * 2.399 + time * 0.05 * (i % 2 ? 1 : -1), d = (158 + (i * 37 % 29)) * k;
    ctx.fillStyle = `rgba(130,240,229,${((0.08 + (i * 13 % 10) / 42) * (0.3 + 0.7 * energy)).toFixed(3)})`;
    ctx.fillRect(cx + Math.cos(a) * d, cy + Math.sin(a) * d, 1.3, 1.3);
  }

  if (arc > 0.01) {
    ctx.beginPath();
    ctx.arc(cx, cy, 187 * k, time * 2.1, time * 2.1 + 1.15);
    ctx.strokeStyle = `rgba(79,232,216,${(0.85 * arc).toFixed(3)})`;
    ctx.lineWidth = 2;
    ctx.stroke();
  }
  ctx.globalCompositeOperation = "source-over";
}

/** `radius` and `centre` are read from the CSS variables `--ring` and `--ring-y` of the stage, so the layout decides them. */
export function FlowRing({ mode, moving, flow = 0 }: { mode: RingMode; moving: boolean; flow?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const look = useRef<Look>(lookOf(mode));
  const clock = useRef(4), wanted = useRef(flow);
  useEffect(() => { wanted.current = flow; }, [flow]);

  useEffect(() => {
    const el = canvas.current, ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    const from = { ...look.current }, to = lookOf(mode), began = performance.now();
    let frame = 0, last = 0, visible = true, w = 0, h = 0, cy = 0, r = 0;

    const measure = () => {
      const box = el.getBoundingClientRect(), css = getComputedStyle(el), ratio = Math.min(2, window.devicePixelRatio || 1);
      w = box.width; h = box.height;
      r = parseFloat(css.getPropertyValue("--ring")) || 120;
      cy = parseFloat(css.getPropertyValue("--ring-y")) || h / 2;
      el.width = Math.max(1, Math.round(w * ratio)); el.height = Math.max(1, Math.round(h * ratio));
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    const paint = () => draw(ctx, w, h, cy, r, clock.current, look.current);
    const settle = (now: number) => {
      const p = moving ? Math.min(1, (now - began) / FADE_MS) : 1, e = 1 - (1 - p) ** 3;
      look.current = { energy: from.energy + (to.energy - from.energy) * e, arc: from.arc + (to.arc - from.arc) * e, flow: look.current.flow + (wanted.current - look.current.flow) * 0.06 };
      return p >= 1;
    };
    const alive = () => moving && visible && !document.hidden;
    const tick = (now: number) => {
      frame = 0;
      if (now - last >= FRAME_MS - 2) {
        clock.current += last ? Math.min(0.1, (now - last) / 1000) * (0.75 + 0.85 * look.current.flow) : 0;
        last = now;
        const settled = settle(now);
        paint();
        if (settled && mode !== "on" && mode !== "busy") return;   // nothing moves any more
      }
      queue();
    };
    const queue = () => { if (!frame && alive()) frame = requestAnimationFrame(tick); };
    const wake = () => { if (document.hidden) { cancelAnimationFrame(frame); frame = 0; } else { last = 0; queue(); } };

    measure();
    if (alive()) queue(); else { settle(began + FADE_MS); paint(); }
    const size = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => { measure(); paint(); });
    size?.observe(el);
    const view = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; wake(); });
    view?.observe(el);
    document.addEventListener("visibilitychange", wake);
    return () => { cancelAnimationFrame(frame); size?.disconnect(); view?.disconnect(); document.removeEventListener("visibilitychange", wake); };
  }, [mode, moving]);

  return <canvas ref={canvas} className="ak-ring" aria-hidden data-testid="flow-ring" data-mode={mode} data-moving={moving && (mode === "on" || mode === "busy")} />;
}
