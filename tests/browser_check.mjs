import { spawn } from "node:child_process";
import { setMaxListeners } from "node:events";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const outDir = path.join(root, "tests");
const chrome = process.env.CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const profile = mkdtempSync(path.join(tmpdir(), "envtoldb-chrome-"));
const base = process.env.BASE_URL || "http://127.0.0.1:8765";
const debuggerPort = Number(process.env.CDP_PORT || 9223);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const child = spawn(chrome, [
  "--headless=new",
  "--disable-gpu",
  "--no-first-run",
  "--no-default-browser-check",
  `--remote-debugging-port=${debuggerPort}`,
  `--user-data-dir=${profile}`,
  "about:blank",
], { stdio: "ignore" });

let ws;
let nextId = 0;
const pending = new Map();
const exceptions = [];
const consoleErrors = [];

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function waitForDebugger() {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    try {
      const response = await fetch(`http://127.0.0.1:${debuggerPort}/json/list`);
      if (response.ok) {
        const targets = await response.json();
        const page = targets.find((target) => target.type === "page");
        if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
      }
    } catch (_) {}
    await sleep(100);
  }
  throw new Error("Chrome page debugger did not start");
}

async function navigate(url) {
  const loaded = new Promise((resolve) => {
    const handler = (event) => {
      if (event.method === "Page.loadEventFired") {
        ws.removeEventListener("message", handler);
        resolve();
      }
    };
    ws.addEventListener("message", handler);
  });
  await send("Page.navigate", { url });
  await Promise.race([loaded, sleep(15000)]);
  await sleep(350);
}

async function evaluate(expression) {
  const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
  return result.result.value;
}

async function viewport(width, height, mobile = false) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
}

async function screenshot(name, fullPage = true) {
  const metrics = await send("Page.getLayoutMetrics");
  const size = metrics.cssContentSize;
  const clip = fullPage
    ? { x: 0, y: 0, width: size.width, height: Math.min(size.height, 12000), scale: 1 }
    : { x: 0, y: 0, width: size.width, height: Math.min(size.height, 900), scale: 1 };
  const result = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: fullPage, clip });
  const target = path.join(outDir, name);
  writeFileSync(target, Buffer.from(result.data, "base64"));
  return target;
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

try {
  const debuggerUrl = await waitForDebugger();
  ws = new WebSocket(debuggerUrl);
  setMaxListeners(0, ws);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve, { once: true });
    ws.addEventListener("error", reject, { once: true });
  });
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    } else if (message.method === "Runtime.exceptionThrown") {
      const detail = message.params.exceptionDetails;
      exceptions.push(detail.exception?.description || detail.text || "unknown exception");
    } else if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") {
      consoleErrors.push(message.params.args.map((arg) => arg.value || arg.description).join(" "));
    }
  });
  await send("Page.enable");
  await send("Runtime.enable");

  await viewport(1440, 1000);
  await navigate(`${base}/`);
  const desktop = await evaluate(`(async () => ({
    title: document.title,
    lang: document.documentElement.lang,
    width: innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
    nav: [...document.querySelectorAll('.primary-nav a')].map(a => a.textContent.trim()),
    stats: [...document.querySelectorAll('.stat b')].map(e => e.textContent.trim()),
    releaseStats: await fetch('/assets/release-stats.json').then(r => r.json()),
    searchReady: performance.getEntriesByType('resource').some(r => r.name.endsWith('/assets/search-index.json'))
  }))()`);
  assert(desktop.scrollWidth <= desktop.width, `desktop horizontal overflow: ${desktop.scrollWidth} > ${desktop.width}`);
  assert(desktop.nav.length === 5, "primary navigation does not contain five sections");
  const expectedStats = ["species", "proteins", "experiments", "structures"].map(key => desktop.releaseStats.metrics[key].toLocaleString("en-US"));
  assert(desktop.stats.join("|") === expectedStats.join("|"), `unexpected homepage metrics: ${desktop.stats}`);
  assert(desktop.searchReady, "search index was not requested");
  await evaluate(`document.querySelector('[data-lang="zh"]').click()`);
  const zh = await evaluate(`({lang: document.documentElement.lang, heading: document.querySelector('.hero .lede').textContent, h1: document.querySelector('.hero h1').textContent, pressed: document.querySelector('[data-lang="zh"]').getAttribute('aria-pressed')})`);
  assert(zh.lang === "zh-CN" && zh.pressed === "true" && zh.heading.includes("EnvTolDB") && zh.h1.includes("极端环境"), "Chinese toggle did not activate");
  await evaluate(`document.querySelector('[data-lang="en"]').click()`);
  await evaluate(`(() => { const input = document.querySelector('[data-site-search] input'); input.value = 'AFP'; input.dispatchEvent(new Event('input', {bubbles:true})); })()`);
  await sleep(150);
  const search = await evaluate(`[...document.querySelectorAll('.search-results a')].slice(0,3).map(a => ({text:a.textContent, href:a.getAttribute('href')}))`);
  assert(search.length > 0 && search.some((item) => /AFP|Antifreeze/i.test(item.text)), "AFP search returned no relevant results");
  await evaluate(`(() => { const input = document.querySelector('[data-site-search] input'); input.value = 'P02732'; input.dispatchEvent(new Event('input', {bubbles:true})); })()`);
  await sleep(150);
  const accessionSearch = await evaluate(`[...document.querySelectorAll('.search-results a')].map(a => ({text:a.textContent, href:a.getAttribute('href')}))`);
  assert(accessionSearch.some((item) => item.text === "P02732" && item.href === "afp/protein/P02732.html"), "AFP accession search returned no record");
  const homeShot = await screenshot("home-desktop.png");

  await viewport(390, 844, true);
  await navigate(`${base}/`);
  const mobile = await evaluate(`({width: innerWidth, scrollWidth: document.documentElement.scrollWidth, navWidth: document.querySelector('.primary-nav').scrollWidth, navClient: document.querySelector('.primary-nav').clientWidth, headerHeight: document.querySelector('.site-header').getBoundingClientRect().height})`);
  assert(mobile.scrollWidth <= mobile.width, `mobile horizontal overflow: ${mobile.scrollWidth} > ${mobile.width}`);
  const mobileShot = await screenshot("home-mobile.png");
  const mobilePages = [];
  for (const route of ["/database/experiments/", "/collections/afp-ibp/", "/species/index.html"]) {
    await navigate(`${base}${route}`);
    const size = await evaluate(`({route: location.pathname, width: innerWidth, clientWidth: document.documentElement.clientWidth, visualWidth: visualViewport.width, scrollWidth: document.documentElement.scrollWidth})`);
    const offenders = await evaluate(`[...document.querySelectorAll('body *')].map(el => { const r = el.getBoundingClientRect(); return {tag:el.tagName, cls:el.className?.toString().slice(0,80), width:Math.round(r.width), left:Math.round(r.left), right:Math.round(r.right), text:el.textContent.trim().slice(0,50)}; }).filter(x => x.right > 391 || x.left < -1).sort((a,b) => b.right-a.right).slice(0,12)`);
    assert(size.clientWidth === 390 && size.visualWidth === 390 && size.scrollWidth <= 390, `mobile viewport overflowed on ${route}: ${JSON.stringify({size, offenders})}`);
    mobilePages.push(size);
    if (route === "/database/experiments/") await screenshot("experiments-mobile.png", false);
  }

  await viewport(1280, 900);
  await navigate(`${base}/database/experiments/`);
  const experiments = await evaluate(`(() => { const table = document.querySelector('table'); return {rows: table.tBodies[0].rows.length, cells: [...table.tBodies[0].rows].map(r=>r.cells.length), warning: document.querySelector('.warning').textContent.trim()}; })()`);
  assert(experiments.rows === desktop.releaseStats.experiment_sources.length && experiments.cells.every((count) => count === 4), "experiment table cardinality is incorrect");
  assert(experiments.warning.includes("No cross-endpoint mean"), "measurement warning is missing");
  const experimentsShot = await screenshot("experiments-desktop.png", false);
  await evaluate(`document.querySelector('[data-lang="zh"]').click()`);
  const zhPage = await evaluate(`({lang: document.documentElement.lang, h1: document.querySelector('h1').textContent.trim()})`);
  assert(zhPage.lang === "zh-CN" && zhPage.h1 === "实验测量", "content-page Chinese toggle failed");
  await evaluate(`document.querySelector('[data-lang="en"]').click()`);

  await navigate(`${base}/experiments.html`);
  await sleep(1200);
  const redirect = await evaluate(`({path: location.pathname, refresh: document.querySelector('meta[http-equiv="refresh"]')?.content || ''})`);
  assert(redirect.path.endsWith("/database/experiments/"), `old experiments URL did not redirect: ${redirect.path}`);

  await navigate(`${base}/analysis.html`);
  await sleep(1200);
  const analysisRedirect = await evaluate(`({path: location.pathname, heading: document.querySelector('h1').textContent.trim()})`);
  assert(analysisRedirect.path.endsWith("/research/evidence/") && analysisRedirect.heading === "Evidence & governance", `old analysis URL did not redirect: ${JSON.stringify(analysisRedirect)}`);

  await navigate(`${base}/species/index.html`);
  const species = await evaluate(`(() => ({heading: document.querySelector('main h2').textContent.trim(), note: document.querySelector('main .note').textContent.trim(), rows: document.querySelectorAll('[data-sp-row]').length, mainId: document.querySelector('main').id, nav: document.querySelectorAll('.primary-nav a').length, cardDisplay: getComputedStyle(document.querySelector('main .card')).display, headerPosition: getComputedStyle(document.querySelector('.site-header')).position}))()`);
  assert(!/All curated species \(\d+\)/.test(species.heading), "stale species count remains");
  assert(species.note.includes(String(desktop.releaseStats.metrics.species)) && species.note.includes(String(species.rows)) && /historical|release browser/i.test(species.note), "legacy species provenance note is missing");
  assert(species.mainId === "main" && species.nav === 5, "legacy species page chrome is incomplete");
  const speciesShot = await screenshot("species-desktop.png", false);

  await navigate(`${base}/afp/index.html`);
  const afp = await evaluate(`({title: document.title, mainId: document.querySelector('main')?.id, nav: document.querySelectorAll('.primary-nav a').length, text: document.body.innerText.slice(0,500)})`);
  assert(afp.mainId === "main" && afp.nav === 5, "AFP page chrome is incomplete");

  const proteinFixture = await evaluate(`(async () => { const response = await fetch('/species/data/Acetobacter_aceti.json'); if (!response.ok) return null; const data = await response.json(); const accession = Object.keys(data)[0]; return accession ? {accession, name:data[accession].n} : null; })()`);
  assert(proteinFixture?.accession, "species protein JSON is unavailable");
  await navigate(`${base}/protein/view.html?acc=${encodeURIComponent(proteinFixture.accession)}&sp=Acetobacter_aceti`);
  await sleep(500);
  const protein = await evaluate(`({title: document.title, text: document.querySelector('#app').innerText.slice(0,300), mainId: document.querySelector('main').id, nav: document.querySelectorAll('.primary-nav a').length})`);
  assert(protein.title.includes(proteinFixture.accession) && protein.text.includes("length"), "protein viewer did not render its JSON record");
  assert(protein.mainId === "main" && protein.nav === 5, "protein viewer chrome is incomplete");

  const expectedViewerError = "[EnvTolDB viewer] 3D structure unavailable";
  const unexpectedConsoleErrors = consoleErrors.filter((message) => !message.startsWith(expectedViewerError));
  if (consoleErrors.some((message) => message.startsWith(expectedViewerError))) {
    const viewer = await evaluate(`(() => {
      const doc = document.querySelector('iframe')?.contentDocument || document;
      return {
        state: doc.querySelector('#viewer')?.dataset.state,
        source: doc.querySelector('#source')?.textContent,
        count: doc.querySelector('#count')?.textContent,
        message: doc.querySelector('#message')?.innerText,
        hidden: doc.querySelector('#message')?.hidden
      };
    })()`);
    assert(viewer.state === "error" && viewer.source === "Structure unavailable" && viewer.count === "", "3D viewer did not render its handled unavailable state");
    assert(!viewer.hidden && viewer.message.includes("3D structure unavailable"), "3D viewer unavailable message is not visible");
  }

  assert(exceptions.length === 0, `runtime exceptions: ${exceptions.join(" | ")}`);
  assert(unexpectedConsoleErrors.length === 0, `console errors: ${unexpectedConsoleErrors.join(" | ")}`);

  console.log(JSON.stringify({ status: "PASS", desktop, mobile, mobilePages, search, accessionSearch, experiments, redirect, analysisRedirect, species, afpTitle: afp.title, protein: {accession: proteinFixture.accession, title: protein.title}, screenshots: [homeShot, mobileShot, experimentsShot, speciesShot], exceptions, consoleErrors }, null, 2));
} finally {
  if (ws) ws.close();
  child.kill();
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch (_) {}
}
