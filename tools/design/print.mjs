// Prints the design briefs and the deck (docs/submission/src/*.html) to PDF with the installed Microsoft Edge.
// Each <section class="page"> is one fixed page (A4 for the briefs, 16:9 for the deck): the script fails if
// any page's content overflows or an image is missing, and saves a PNG of every page for review.
// <i data-icon="name"></i> becomes the inline Lucide icon; <aside class="notes"> holds a slide's speaker
// notes, written with each page's title to <name>.slides.json next to the PNGs (for slides_to_pptx.py).
//   node print.mjs [name ...]      PREVIEW_DIR=... for the PNGs
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const SRC = join(ROOT, "docs", "submission", "src");
const OUT = join(ROOT, "docs", "submission");
const ICONS = join(HERE, "node_modules", "lucide-static", "icons");
const PREVIEW = process.env.PREVIEW_DIR || join(tmpdir(), "brief-preview");
mkdirSync(PREVIEW, { recursive: true });

const icon = (name, cls) => {
  const svg = readFileSync(join(ICONS, `${name}.svg`), "utf8").replace(/<!--[\s\S]*?-->/g, "").trim();
  return svg.replace("<svg", `<svg aria-hidden="true" class="ic${cls ? ` ${cls}` : ""}"`).replace(/\s*\n\s*/g, " ");
};

const names = process.argv.length > 2
  ? process.argv.slice(2)
  : readdirSync(SRC).filter((f) => f.endsWith(".html")).map((f) => f.slice(0, -5));

const browser = await chromium.launch({ channel: "msedge" });
const page = await browser.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: 2 });
let failed = false;
for (const name of names) {
  const src = join(SRC, `${name}.html`);
  const html = readFileSync(src, "utf8").replace(
    /<i data-icon="([a-z0-9-]+)"(?: class="([^"]*)")?><\/i>/g,
    (_, n, cls) => icon(n, cls),
  );
  // open the file first, then replace its content: the document keeps the file's URL, so relative paths resolve
  await page.goto(pathToFileURL(src).href, { waitUntil: "networkidle" });
  await page.setContent(html, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  const over = await page.$$eval("section.page", (ps) =>
    ps.map((p, i) => ({ page: i + 1, px: p.scrollHeight - p.clientHeight })).filter((o) => o.px > 1),
  );
  const missing = await page.$$eval("img", (imgs) => imgs.filter((i) => !i.naturalWidth).map((i) => i.getAttribute("src")));
  if (over.length || missing.length) {
    failed = true;
    console.error(`${name}: overflow ${JSON.stringify(over)} missing images ${JSON.stringify(missing)}`);
  }
  await page.pdf({ path: join(OUT, `${name}.pdf`), preferCSSPageSize: true, printBackground: true });
  const pages = await page.$$("section.page");
  for (const [i, p] of pages.entries()) await p.screenshot({ path: join(PREVIEW, `${name}_p${i + 1}.png`) });
  const slides = await page.$$eval("section.page", (ps) =>
    ps.map((p) => ({
      title: (p.querySelector("h1")?.innerText || "").replace(/\s+/g, " ").trim(),
      notes: (p.querySelector("aside.notes")?.textContent || "").replace(/\s+/g, " ").trim(),
    })),
  );
  if (slides.some((s) => s.notes)) writeFileSync(join(PREVIEW, `${name}.slides.json`), JSON.stringify(slides, null, 1));
  console.log(`printed ${name}.pdf: ${pages.length} pages (previews in ${PREVIEW})`);
}
await browser.close();
process.exit(failed ? 1 : 0);
