// Drives the operator console in the installed Microsoft Edge and saves full-resolution screenshots
// for the demo evidence. Needs the stack running (docker compose up) and the edge service (for the
// drone and uploads).
//
//   node capture.mjs journey              the brief's example, end to end, decided in the console
//   node capture.mjs view <INC-id> <dir>  a finished incident: assessment, evidence, plan, trace
//   node capture.mjs upload               a video upload through the edge detector
//   node capture.mjs video                the brief's example recorded as video, with captions
//
// Screenshots go to docs/evidence/<dir>/, the video to docs/demo/. Every step waits for what the
// operator would wait for; the video is real time, not sped up.

import { spawnSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const BASE = process.env.CONSOLE_URL ?? "http://localhost:8000/";
const OPERATOR = "Duty officer (demo)";
const [mode, ...args] = process.argv.slice(2);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...m) => console.log(new Date().toISOString().slice(11, 19), ...m);

async function open(scale = 1.25) {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: scale });
  await page.addInitScript((op) => localStorage.setItem("operator", op), OPERATOR);
  await page.goto(BASE);
  await page.getByText("● live", { exact: true }).waitFor({ timeout: 30_000 });
  await sleep(2500); // map tiles
  return { browser, page };
}

function shooter(page, dir) {
  const out = join(ROOT, "docs", "evidence", dir);
  mkdirSync(out, { recursive: true });
  return async (name, locator) => {
    const path = join(out, `${name}.png`);
    if (locator) await locator.screenshot({ path });
    else await page.screenshot({ path });
    log("saved", `docs/evidence/${dir}/${name}.png`);
  };
}

const button = (page, name) => page.getByRole("button", { name, exact: true });
const rightPanel = (page) => page.locator("div.panel").filter({ hasText: "Audit trace" }).last();

async function tabs(page, shot, prefix) {
  for (const [label, name] of [
    ["Assessment", "assessment"],
    ["Evidence", "evidence"],
    ["Plan", "plan"],
    ["Audit trace", "trace"],
  ]) {
    await page.getByRole("button", { name: new RegExp(`^${label}`) }).click();
    await sleep(800);
    await shot(`${prefix}${name}`);
    await shot(`${prefix}${name}_panel`, rightPanel(page));
  }
  await page.getByRole("button", { name: /^Assessment/ }).click();
}

async function journey() {
  const api = (p, init) => fetch(new URL(p, BASE), init).then((r) => r.json());
  await api("/api/demo/reset", { method: "POST" });
  const { browser, page } = await open();
  const shot = shooter(page, "assignment_example");
  await shot("01_start");

  await button(page, "Scenarios").click();
  await sleep(500);
  await shot("02_scenarios");
  const t0 = Date.now();
  await page.getByRole("button", { name: "Run", exact: true }).first().click();
  log("assignment example started");

  await page.getByText("✓ Perception").waitFor({ timeout: 90_000 });
  await sleep(1500);
  await shot("03_agents_working");

  const card = page.getByText("Your decision is needed");
  await card.waitFor({ timeout: 180_000 });
  const tApproval = (Date.now() - t0) / 1000;
  log(`approval requested after ${tApproval.toFixed(0)} s`);
  await sleep(1500);
  await shot("04_approval");
  await shot("04_approval_panel", rightPanel(page));

  await button(page, "Approve all").click();
  log("approved all as", OPERATOR);
  await page.getByText("in flight").first().waitFor({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Drone/ }).first().click();
  await sleep(9000); // live feed frames and the map marker
  await shot("05_drone_flight");

  // run 2 starts when the drone's verdict arrives; done when the earlier approvals are carried over
  await page.getByText("Approved in an earlier run").waitFor({ timeout: 240_000 });
  const tDone = (Date.now() - t0) / 1000;
  log(`run 2 finished after ${tDone.toFixed(0)} s`);
  await sleep(1500);
  await shot("06_final");
  await tabs(page, shot, "07_");

  await page.getByRole("button", { name: /^Alerts/ }).click();
  await sleep(800);
  await shot("08_alerts");
  await page.getByRole("button", { name: /^Open/ }).click();

  await button(page, "Assistant").click();
  await page.getByRole("button", { name: "What needs duty-officer approval, and what happens on timeout?" }).click();
  await page.getByText(/calls · [\d.]+ s/).first().waitFor({ timeout: 90_000 });
  await sleep(1200);
  await shot("09_assistant");

  writeFileSync(
    join(ROOT, "docs", "evidence", "assignment_example", "timings.json"),
    JSON.stringify({ approval_requested_s: Math.round(tApproval), run2_finished_s: Math.round(tDone) }, null, 2),
  );
  await browser.close();
}

async function view(incident, dir) {
  const { browser, page } = await open();
  const shot = shooter(page, dir);
  await page.getByRole("button", { name: /^All/ }).click();
  await page.getByText(incident, { exact: true }).first().click();
  await sleep(2000);
  await tabs(page, shot, "");
  await browser.close();
}

async function upload() {
  const { browser, page } = await open();
  const shot = shooter(page, "upload");
  await button(page, "Video upload").click();
  await page.locator('input[type="file"]').setInputFiles(join(ROOT, "data", "videos", "hwy_fixed_cam.mp4"));
  await page.locator("select").last().selectOption({ index: 0 }).catch(() => {});
  await button(page, "Upload").click();
  log("uploaded");
  await sleep(6000);
  await shot("01_processing");
  await page.getByText("annotated by the edge detector").waitFor({ timeout: 300_000 });
  await sleep(1500);
  await shot("02_result");
  await browser.close();
}

// Records the page at a steady 10 frames per second from the browser's screencast (the latest
// frame is repeated while nothing changes), so the video runs in real time.
async function recorder(page, dir) {
  mkdirSync(dir, { recursive: true });
  const cdp = await page.context().newCDPSession(page);
  let latest = null;
  let n = 0;
  cdp.on("Page.screencastFrame", (f) => {
    latest = f.data;
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: 1600, maxHeight: 1000 });
  const timer = setInterval(() => {
    if (latest) writeFileSync(join(dir, `f${String(n++).padStart(5, "0")}.jpg`), Buffer.from(latest, "base64"));
  }, 100);
  return async () => {
    clearInterval(timer);
    await cdp.send("Page.stopScreencast").catch(() => {});
    return n;
  };
}

// A caption bar over the console, so the recording explains itself without a voice-over.
async function caption(page, text, { title = false } = {}) {
  await page.evaluate(
    ([text, title]) => {
      let el = document.getElementById("demo-caption");
      if (!el) {
        el = document.createElement("div");
        el.id = "demo-caption";
        document.body.appendChild(el);
      }
      el.style.cssText = title
        ? "position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;" +
          "background:rgba(20,21,24,.94);color:#ecebe7;font:600 34px/1.35 'Segoe UI',sans-serif;" +
          "text-align:center;padding:0 160px;white-space:pre-line"
        : // over the top of the map, which is empty streets; the panels and the drone feed stay visible
          "position:fixed;left:690px;top:84px;transform:translateX(-50%);z-index:99999;width:700px;" +
          "background:rgba(20,21,24,.93);color:#ecebe7;font:500 20px/1.4 'Segoe UI',sans-serif;" +
          "padding:12px 22px;border-radius:10px;border:1px solid #e6c08a;box-shadow:0 6px 24px rgba(0,0,0,.4)";
      el.textContent = text;
      el.hidden = !text;
    },
    [text, title],
  );
}

async function video() {
  const api = (p, init) => fetch(new URL(p, BASE), init).then((r) => r.json());
  await api("/api/demo/reset", { method: "POST" });
  const out = join(ROOT, "docs", "demo");
  mkdirSync(out, { recursive: true });
  const frames = process.env.FRAMES_DIR ?? join(tmpdir(), `cognicity-demo-${Date.now()}`);
  const { browser, page } = await open(1);
  const stop = await recorder(page, frames);
  const say = (text, opts) => caption(page, text, opts);

  await say("CogniCity\nThe brief's example, recorded live in the duty officer's console\n(real time, not sped up)", { title: true });
  await sleep(5000);
  await say("Three alerts at Intersection A: camera congestion, a smoke reading and a citizen's crash report");
  await button(page, "Scenarios").click();
  await sleep(3500);
  await page.getByRole("button", { name: "Run", exact: true }).first().click();
  log("video: assignment example started");
  await sleep(4000);
  await say("The events join one incident; the four agents start: Perception reads each report");
  await page.getByText("✓ Perception").waitFor({ timeout: 90_000 });
  await say("Investigation calls its tools: nearby events, sensor history, traffic flow, weather");
  await page.getByText("✓ Investigation").waitFor({ timeout: 120_000 }).catch(() => {});
  await say("Planning decides type, severity and actions, each citing a policy clause; code then checks the plan");
  await page.getByText("Your decision is needed").waitFor({ timeout: 180_000 });
  await sleep(1500);
  await say("Emergency services were dispatched at once: life-saving dispatch never waits (KB-02 §5.1)");
  await sleep(7000);
  await say("Diversions, escalation and drone flights wait for a named duty officer: approved here");
  await sleep(4000);
  await button(page, "Approve all").click();
  log("video: approved");
  await page.getByText("in flight").first().waitFor({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Drone/ }).first().click();
  await say("The drone flies (here a recorded aerial clip, labelled replay); the edge detector runs on its video");
  await page.getByText(/its verdict is in the evidence/).waitFor({ timeout: 120_000 });
  await say("The drone has landed; its verdict joins the incident as new evidence, and run 2 re-assesses it");
  await page.getByText("Approved in an earlier run").waitFor({ timeout: 240_000 });
  log("video: run 2 finished");
  await say("Run 2 is done: the assessment is updated and the officer's earlier approvals carry over");
  await sleep(6000);
  for (const [label, text] of [
    ["Evidence", "Confidence is computed from the evidence and each source's reliability, not the model's opinion"],
    ["Plan", "Every action names its responder and the clause that requires it"],
    ["Audit trace", "Every step, model call, tool call, message and decision is recorded"],
  ]) {
    await page.getByRole("button", { name: new RegExp(`^${label}`) }).click();
    await say(text);
    await sleep(6000);
  }
  await page.getByRole("button", { name: /^Assessment/ }).click();
  await button(page, "Assistant").click();
  await say("The operator assistant answers from the policy documents, with citations");
  await page.getByRole("button", { name: "What needs duty-officer approval, and what happens on timeout?" }).click();
  await page.getByText(/calls · [\d.]+ s/).first().waitFor({ timeout: 90_000 });
  await sleep(7000);
  await say("Edge detection on the NPU · four agents in LangGraph · policy RAG with citations · a person decides", {
    title: true,
  });
  await sleep(5000);
  const count = await stop();
  await browser.close();
  log(`${count} frames in ${frames}`);
  // FFMPEG: any ffmpeg with libx264, e.g. the one the edge pipeline uses:
  //   uv run --package edge-node python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
  const mp4 = join(out, "cognicity_demo.mp4");
  const args = ["-y", "-loglevel", "error", "-framerate", "10", "-i", join(frames, "f%05d.jpg")];
  args.push("-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart", mp4);
  if (!process.env.FFMPEG) return log("set FFMPEG to encode:", "ffmpeg", args.join(" "));
  const r = spawnSync(process.env.FFMPEG, args, { stdio: "inherit" });
  if (r.status !== 0) throw new Error(`ffmpeg failed (${r.status})`);
  log("saved docs/demo/cognicity_demo.mp4");
}

const modes = { journey, view, upload, video };
if (!modes[mode]) {
  console.error("usage: node capture.mjs journey | view <INC-id> <dir> | upload | video");
  process.exit(2);
}
await modes[mode](...args);
