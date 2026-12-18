// Drawing primitives for the design package's diagrams: one look for every figure.
// Coordinates are in pixels of a fixed canvas; text widths are estimated, so labels are kept short.

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const ICONS = join(dirname(require.resolve("lucide-static/package.json")), "icons");

export const FONT = `"Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif`;
export const MONO = `"Cascadia Mono",Consolas,"SFMono-Regular",monospace`;

// tone = what layer a thing belongs to; the same colour means the same layer in every figure
const TONES = {
  // no blues: warm graphite and neutral greys, one distinct hue per layer
  light: {
    page: "#FFFFFF", ink: "#1C1917", muted: "#57534E", faint: "#A8A29E", rule: "#D6D3D1", panel: "#FAFAF9",
    source: ["#C2410C", "#FFF7ED"], edge: ["#0F766E", "#F0FDFA"], agent: ["#A21CAF", "#FDF4FF"],
    data: ["#57534E", "#F5F5F4"], human: ["#B45309", "#FFFBEB"], physical: ["#4D7C0F", "#F7FEE7"],
    policy: ["#15803D", "#F0FDF4"], out: ["#BE123C", "#FFF1F2"], neutral: ["#78716C", "#FFFFFF"],
  },
  dark: {
    page: "#141518", ink: "#ECEBE7", muted: "#AEAAA2", faint: "#7D7A73", rule: "#3A3D42", panel: "#1B1D21",
    source: ["#F2A66E", "#312823"], edge: ["#4FD1B2", "#1C2D2C"], agent: ["#E0A4EE", "#2F2834"],
    data: ["#AEAAA2", "#28282A"], human: ["#F4C55A", "#312C21"], physical: ["#C6E070", "#2B2F23"],
    policy: ["#74D493", "#202E28"], out: ["#F5878F", "#312427"], neutral: ["#AEAAA2", "#1B1D21"],
  },
};

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export class Canvas {
  constructor(w, h, theme = "light") {
    this.w = w;
    this.h = h;
    this.t = TONES[theme];
    this.theme = theme;
    this.parts = [];
    this.top = []; // labels drawn above arrows
  }

  tone(name) {
    const [line, fill] = this.t[name] ?? this.t.neutral;
    return { line, fill };
  }

  icon(name, x, y, size, color) {
    const raw = readFileSync(join(ICONS, `${name}.svg`), "utf8");
    const inner = raw.replace(/^[\s\S]*?<svg[^>]*>/, "").replace(/<\/svg>\s*$/, "");
    const k = size / 24;
    this.parts.push(
      `<g transform="translate(${x},${y}) scale(${k})" fill="none" stroke="${color}" stroke-width="2" ` +
        `stroke-linecap="round" stroke-linejoin="round">${inner}</g>`,
    );
  }

  text(x, y, s, { size = 13, weight = 400, color, anchor = "start", mono = false, italic = false, layer } = {}) {
    const el =
      `<text x="${x}" y="${y}" font-family='${mono ? MONO : FONT}' font-size="${size}" font-weight="${weight}" ` +
      `fill="${color ?? this.t.ink}" text-anchor="${anchor}"${italic ? ' font-style="italic"' : ""}>${esc(s)}</text>`;
    (layer === "top" ? this.top : this.parts).push(el);
  }

  rect(x, y, w, h, { fill, stroke, r = 8, dash, width = 1.25, opacity = 1 } = {}) {
    this.parts.push(
      `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill ?? "none"}" ` +
        `stroke="${stroke ?? "none"}" stroke-width="${width}"${dash ? ` stroke-dasharray="${dash}"` : ""}` +
        `${opacity !== 1 ? ` opacity="${opacity}"` : ""}/>`,
    );
  }

  // a group: tinted panel with a label tab
  frame(x, y, w, h, label, tone = "neutral", { dash } = {}) {
    const c = this.tone(tone);
    this.rect(x, y, w, h, { fill: this.theme === "light" ? c.fill : c.fill, stroke: c.line, r: 12, dash, opacity: 1 });
    if (label) this.text(x + 12, y + 19, label.toUpperCase(), { size: 10.5, weight: 700, color: c.line });
    return { x, y, w, h };
  }

  // a component: icon, title, up to two lines of detail
  box(x, y, w, h, { icon, title, sub = [], tone = "neutral", center = false, solid = false } = {}) {
    const c = this.tone(tone);
    this.rect(x, y, w, h, { fill: solid ? c.fill : this.t.page, stroke: c.line, r: 8, width: 1.4 });
    const lines = Array.isArray(sub) ? sub : [sub];
    if (center) {
      if (icon) this.icon(icon, x + w / 2 - 10, y + 10, 20, c.line);
      const ty = y + (icon ? 46 : 22);
      this.text(x + w / 2, ty, title, { size: 13.5, weight: 650, anchor: "middle" });
      lines.forEach((l, i) => this.text(x + w / 2, ty + 16 + i * 14, l, { size: 11, color: this.t.muted, anchor: "middle" }));
    } else {
      const tx = x + (icon ? 38 : 12);
      if (icon) this.icon(icon, x + 11, y + h / 2 - 10 - (lines.length ? 0 : 0), 20, c.line);
      const block = 16 + lines.length * 14;
      const ty = y + h / 2 - block / 2 + 12;
      this.text(tx, ty, title, { size: 13.5, weight: 650 });
      lines.forEach((l, i) => this.text(tx, ty + 16 + i * 14, l, { size: 11, color: this.t.muted }));
    }
    return { x, y, w, h };
  }

  // a polyline with an arrowhead at the end (and optionally the start)
  arrow(pts, { tone = "neutral", dash, label, at = 0.5, both = false, head = true, side = "above", width = 1.6, lx = 0, ly = 0 } = {}) {
    const color = tone === "neutral" ? this.t.muted : this.tone(tone).line;
    const id = `m${Math.abs(hash(color))}`;
    if (!this.markers) this.markers = new Map();
    this.markers.set(id, color);
    const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0]},${p[1]}`).join(" ");
    this.parts.push(
      `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linejoin="round"` +
        `${dash ? ` stroke-dasharray="${dash}"` : ""}${head ? ` marker-end="url(#${id})"` : ""}${both ? ` marker-start="url(#${id}s)"` : ""}/>`,
    );
    if (label) {
      const [px, py] = pointAt(pts, at);
      const s = 10.5;
      const tw = label.length * s * 0.6 + 12;
      const oy = side === "above" ? -9 : side === "below" ? 15 : 4;
      const ax = side === "right" ? px + 8 + tw / 2 : side === "left" ? px - 8 - tw / 2 : px;
      this.top.push(
        `<rect x="${ax - tw / 2 + lx}" y="${py + oy - 11 + ly}" width="${tw}" height="15" rx="7.5" fill="${this.t.page}" opacity="0.92"/>`,
      );
      this.text(ax + lx, py + oy + ly, label, { size: s, color, anchor: "middle", weight: 600, layer: "top" });
    }
  }

  // a small pill, e.g. who decides a step: "model", "code", "person"
  badge(x, y, label, tone = "neutral") {
    const c = this.tone(tone);
    const w = label.length * 9.5 * 0.62 + 12;
    this.top.push(`<rect x="${x - w}" y="${y}" width="${w}" height="16" rx="8" fill="${c.line}"/>`);
    this.text(x - w / 2, y + 11.5, label, { size: 9.5, weight: 700, color: this.t.page, anchor: "middle", layer: "top" });
  }

  // small numbered marker (for "step n" in flows)
  step(n, x, y, tone = "agent") {
    const c = this.tone(tone);
    this.top.push(`<circle cx="${x}" cy="${y}" r="9" fill="${c.line}"/>`);
    this.text(x, y + 4, String(n), { size: 10.5, weight: 700, color: this.t.page, anchor: "middle", layer: "top" });
  }

  legend(x, y, items) {
    let cx = x;
    for (const [tone, label] of items) {
      const c = this.tone(tone);
      this.rect(cx, y - 10, 12, 12, { fill: c.fill, stroke: c.line, r: 3 });
      this.text(cx + 18, y, label, { size: 11, color: this.t.muted });
      cx += 18 + label.length * 11 * 0.55 + 22;
    }
  }

  svg() {
    const defs = [...(this.markers ?? new Map())]
      .map(
        ([id, color]) =>
          `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">` +
          `<path d="M0,0 L10,5 L0,10 z" fill="${color}"/></marker>` +
          `<marker id="${id}s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">` +
          `<path d="M0,0 L10,5 L0,10 z" fill="${color}"/></marker>`,
      )
      .join("");
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${this.w} ${this.h}" width="${this.w}" height="${this.h}">` +
      `<defs>${defs}</defs><rect width="100%" height="100%" fill="${this.t.page}"/>` +
      this.parts.join("\n") +
      this.top.join("\n") +
      `</svg>`
    );
  }
}

// anchors on a box's sides
export const L = (b, dy = 0) => [b.x, b.y + b.h / 2 + dy];
export const R = (b, dy = 0) => [b.x + b.w, b.y + b.h / 2 + dy];
export const T = (b, dx = 0) => [b.x + b.w / 2 + dx, b.y];
export const B = (b, dx = 0) => [b.x + b.w / 2 + dx, b.y + b.h];

function hash(s) {
  let h = 0;
  for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) | 0;
  return h;
}

function pointAt(pts, t) {
  const segs = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    segs.push(l);
    total += l;
  }
  let d = total * t;
  for (let i = 0; i < segs.length; i++) {
    if (d <= segs[i]) {
      const k = segs[i] ? d / segs[i] : 0;
      return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k];
    }
    d -= segs[i];
  }
  return pts.at(-1);
}
