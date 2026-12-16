// Browser end-to-end workflows for the RegTech DRCI V3 Streamlit app (Playwright, Chromium).
// Usage: node tests/e2e/e2e.js [baseUrl=http://localhost:8501] [screenshotDir=docs/screenshots]
// Start the app first against an EMPTY workspace, e.g.
//   REGTECH_WORKSPACE_DB=/tmp/e2e/ws.db REGTECH_EVIDENCE_DIR=/tmp/e2e/ev python -m regtech.v3 app
// Exit code 0 only if every check passed. Screenshots are real captures of the running app.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = (process.argv[2] || 'http://localhost:8501').replace(/\/$/, '');
const OUT = process.argv[3] || 'docs/screenshots';
fs.mkdirSync(OUT, { recursive: true });
const results = [];
const timings = {};

function check(name, ok, detail = '') {
  results.push({ name, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? '  — ' + detail : ''}`);
}

async function settle(pg, extra = 1200) {
  await pg.waitForLoadState('networkidle').catch(() => {});
  for (let i = 0; i < 120; i++) {           // Streamlit shows a "running" status widget while scripts execute
    const running = await pg.locator('[data-testid="stStatusWidget"]').count();
    if (!running) break;
    await pg.waitForTimeout(250);
  }
  await pg.waitForTimeout(extra);
}

async function open(pg, slug) {
  const t0 = Date.now();
  await pg.goto(`${BASE}/${slug}`, { waitUntil: 'domcontentloaded' });
  // Navigation is at the top (no sidebar on desktop): wait for the page body and the context bar.
  await pg.waitForSelector('[data-testid="stMainBlockContainer"]', { timeout: 60000 });
  await pg.waitForSelector('.st-key-ctx_bar', { state: 'attached', timeout: 60000 });
  await settle(pg);
  timings[slug || 'overview'] = Date.now() - t0;
}

async function exceptions(pg) {
  return pg.locator('[data-testid="stException"]').count();
}

async function selectOption(pg, label, option) {
  const cb = pg.getByRole('combobox', { name: label }).first();
  await cb.click();
  await cb.fill(option);                                    // the combobox filters its options by typed text
  await pg.getByRole('option').filter({ hasText: option }).first().click();
  await settle(pg, 800);
}

async function multiSelect(pg, label, option) {
  const cb = pg.getByRole('combobox', { name: label }).first();
  await cb.click();
  await cb.fill(option);
  await pg.getByRole('option').filter({ hasText: new RegExp('^' + option + '$') }).first().click();
  await pg.keyboard.press('Escape');
  await settle(pg, 800);
}

async function shot(pg, name, fullPage = true) {
  // Streamlit scrolls inside its own container, so Playwright's fullPage option cannot see below the fold:
  // grow the viewport to the content height (capped), capture, then restore it.
  const vp = pg.viewportSize();
  if (fullPage) {
    const h = await pg.evaluate(() => {
      const m = document.querySelector('[data-testid="stMain"]');
      return m ? m.scrollHeight : document.body.scrollHeight;
    });
    await pg.setViewportSize({ width: vp.width, height: Math.min(Math.max(h, vp.height), 4200) });
    await settle(pg, 900);
  }
  await pg.screenshot({ path: path.join(OUT, name) });
  if (fullPage) await pg.setViewportSize(vp);
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
  const pg = await ctx.newPage();
  const consoleErrors = [];
  pg.on('pageerror', e => consoleErrors.push(String(e)));

  // ---- W0: landing page = Today, Executive Management (decision D-04); the five-minute test (automated part)
  await open(pg, '');
  let clicks = 0;
  const today = await pg.locator('[data-testid="stMain"]').innerText();
  check('W0 landing page states the position in one sentence', /key controls? (have|has) failed/i.test(today));
  const priorities = await pg.locator('[class*="st-key-wi_"]').count();
  check('W0 executive view shows at most five priorities (R-06)', priorities >= 1 && priorities <= 5, `${priorities} priorities`);
  check('W0 every priority names an owner and a next step (R-04)',
        (today.match(/Owner /g) || []).length >= priorities && (today.match(/Next: /g) || []).length >= priorities);
  check('W0 landing page says the data is synthetic', /synthetic/i.test(today));
  await shot(pg, '17_today_executive.png', false);
  await pg.getByRole('button', { name: /Privileged access management/ }).first().click();
  clicks += 1;
  await settle(pg, 1500);
  const panel = await pg.locator('[role="dialog"]').innerText();
  check('W0 one click opens the record with its evidence and the gate that explains it (R-01, R-02)',
        /EVD-016/.test(panel) && /CRITICAL_CONTROL/.test(panel) && /How the score was calculated/.test(panel));
  await pg.screenshot({ path: path.join(OUT, '18_record_panel.png') });
  check('W0 five-minute questions answered within 12 clicks (automated path only)', clicks <= 12, `${clicks} click(s)`);
  await pg.keyboard.press('Escape');
  await settle(pg, 600);

  // ---- W1: about page understandable in 90 seconds
  await open(pg, 'overview');
  const body = await pg.locator('section.main, [data-testid="stMain"]').innerText();
  check('W1 overview renders without exceptions', (await exceptions(pg)) === 0);
  check('W1 overview states synthetic data and independence', /synthetic/i.test(body) && /independent/i.test(body));
  check('W1 overview shows the guided demo', /guided demo/i.test(body));
  await shot(pg, '01_overview.png');
  const arch = pg.locator('[data-testid="stGraphVizChart"]').first();
  check('W1 architecture diagram renders', (await arch.count()) === 1);
  if (await arch.count()) { await arch.scrollIntoViewIfNeeded(); await settle(pg, 600); await arch.screenshot({ path: path.join(OUT, '00_architecture.png') }); }

  // ---- W2: dashboard KPI drill-down
  await open(pg, 'dashboard');
  check('W2 dashboard renders without exceptions', (await exceptions(pg)) === 0);
  const tiles = await pg.getByRole('button', { name: /View records/ }).count();
  check('W2 every KPI tile offers a drill-down', tiles >= 15, `${tiles} drill-down buttons`);
  await shot(pg, '02_dashboard.png');
  await pg.getByRole('button', { name: /View records/ }).first().click();
  await settle(pg);
  check('W2 drill-down navigates to the underlying records', !/\/dashboard$/.test(pg.url()), pg.url().replace(BASE, ''));
  await shot(pg, '03_drilldown_regulatory.png', false);

  // ---- W3: scenario simulator (hypothetical)
  await open(pg, 'risk');
  await pg.getByRole('tab', { name: 'Scenario simulator' }).click();
  await settle(pg);
  const simText = await pg.locator('[data-testid="stMain"]').innerText();
  check('W3 simulator labels results HYPOTHETICAL', /HYPOTHETICAL/.test(simText));
  check('W3 simulator compares inherent / demonstrated / prudent / asserted', ['Inherent', 'demonstrated', 'prudent', 'asserted'].every(w => simText.includes(w)));
  check('W3 simulator disclaims calibrated probabilities', /not calibrated probabilities/i.test(simText));
  await shot(pg, '04_scenario_simulator.png');

  // ---- W4: evidence upload is validated server-side
  await open(pg, 'evidence');
  const regTab = pg.getByRole('tab', { name: /Register/ });
  if (await regTab.count()) { await regTab.first().click(); await settle(pg); }
  const fake = path.join(require('os').tmpdir(), 'e2e_fake.pdf');
  fs.writeFileSync(fake, Buffer.from('89504e470d0a1a0a0000000d49484452', 'hex'));   // PNG bytes named .pdf
  await pg.getByLabel('Title', { exact: true }).fill('Privileged access review export (SYNTHETIC)');
  await pg.getByLabel('Evidence owner', { exact: true }).fill('CISO');
  await pg.locator('[data-testid="stFileUploader"]').filter({ hasText: 'File (if uploading)' }).locator('input[type=file]').setInputFiles(fake);
  await settle(pg, 600);
  await pg.getByText('I confirm this evidence is synthetic').click();
  await pg.getByRole('button', { name: 'Register evidence (Pending review)' }).click();
  await settle(pg);
  let evText = await pg.locator('[data-testid="stMain"]').innerText();
  check('W4 mismatched file content is rejected', /does not match its extension/i.test(evText));
  fs.unlinkSync(fake);
  await shot(pg, '05_evidence_rejection.png', false);
  await pg.getByLabel('Title', { exact: true }).fill('Privileged access review export (SYNTHETIC)');
  await pg.getByLabel('Evidence owner', { exact: true }).fill('CISO');
  await selectOption(pg, 'File source', 'SYNTHETIC_iam03');
  const cb = pg.getByRole('checkbox', { name: /I confirm this evidence is synthetic/ });
  if (!(await cb.isChecked())) await pg.getByText('I confirm this evidence is synthetic').click();
  await pg.getByRole('button', { name: 'Register evidence (Pending review)' }).click();
  await settle(pg);
  evText = await pg.locator('[data-testid="stMain"]').innerText();
  check('W4 synthetic sample registers as Pending review', /Pending review/.test(evText) && /EVD-1\d\d/.test(evText));

  // ---- W5: administrator loads the guided demo; remediation closes only via full workflow
  await open(pg, 'audit');
  await pg.getByRole('button', { name: /Settings/ }).first().click();   // demo identity lives in the Settings popover
  await settle(pg, 500);
  await selectOption(pg, 'Role (demo only)', 'Administrator');
  await pg.keyboard.press('Escape');
  await settle(pg, 500);
  const auditText0 = await pg.locator('[data-testid="stMain"]').innerText();
  check('W5 audit chain verifies before demo', /Chain integrity\s*Intact/.test(auditText0));
  const demoBtn = pg.getByRole('button', { name: 'Load demo workflow' });
  // the demo requires an empty workspace: reset first (W4 created evidence)
  await pg.getByLabel('Type RESET to confirm').fill('RESET');
  await pg.keyboard.press('Enter');
  await settle(pg, 600);
  await pg.getByRole('button', { name: 'Reset workspace' }).click();
  await settle(pg);
  await demoBtn.click();
  await settle(pg, 2500);
  const auditText = await pg.locator('[data-testid="stMain"]').innerText();
  check('W5 demo workflow loads through the service rules', /closed/i.test(auditText) && (await exceptions(pg)) === 0);
  check('W5 audit chain still intact after the workflow', /Chain integrity\s*Intact/.test(auditText));
  await shot(pg, '06_audit_trail.png');

  await open(pg, 'remediation');
  await shot(pg, '07_remediation.png');
  // table cells are drawn on a canvas: verify through the page's own Status filter and its record count
  await multiSelect(pg, 'Status', 'Closed');
  const remText = await pg.locator('[data-testid="stMain"]').innerText();
  check('W5 remediation tracker shows exactly one closed action (RA-008)', /\b1 of \d+ actions/.test(remText), (remText.match(/\d+ of \d+ actions/) || [''])[0]);
  await pg.getByRole('tab', { name: /What-if/ }).click();
  await settle(pg);
  const wi = await pg.locator('[data-testid="stMain"]').innerText();
  check('W5 what-if view is labelled hypothetical', /HYPOTHETICAL/.test(wi));
  await shot(pg, '08_whatif.png');

  // ---- W6: control workspace decision trace + review queue
  await open(pg, 'controls');
  await shot(pg, '09_controls.png');
  await pg.getByRole('combobox', { name: 'V3 state' }).first().click();
  await pg.waitForTimeout(500);
  const states = await pg.getByRole('option').allInnerTexts();
  await pg.keyboard.press('Escape');
  check('W6 control workspace offers the five explicit V3 states',
        ['Effective', 'Partially effective', 'Ineffective', 'Not tested', 'Insufficient evidence'].every(x => states.some(o => o.trim() === x)), states.join(', '));
  await multiSelect(pg, 'V3 state', 'Ineffective');
  const ctl = await pg.locator('[data-testid="stMain"]').innerText();
  check('W6 state filter narrows the control list', /\b\d+ of 47 controls/.test(ctl) && !/47 of 47 controls/.test(ctl), (ctl.match(/\d+ of 47 controls/) || [''])[0]);

  // ---- W7: domain pages
  for (const [slug, file, must] of [['dora', '10_dora.png', /not submit/i], ['third_parties', '11_third_parties.png', /disqualif/i],
                                    ['ai', '12_ai_governance.png', /not a legal/i], ['regulatory', '13_regulatory.png', /verification against official texts/i],
                                    ['reports', '14_reports.png', /download/i]]) {
    await open(pg, slug);
    const t = await pg.locator('[data-testid="stMain"]').innerText();
    check(`W7 ${slug} renders with its key disclosure`, (await exceptions(pg)) === 0 && must.test(t));
    await shot(pg, file);
  }

  // ---- W9: every KPI reaches its records in one click; selecting a record shows its evidence (R-01)
  const SUMMARY_PAGES = ['regulatory', 'controls', 'evidence', 'risk', 'remediation'];
  let drilled = 0, withEvidence = 0, summaryKpis = 0;
  const kpiCount = await (async () => { await open(pg, 'dashboard'); return pg.getByRole('button', { name: /View records/ }).count(); })();
  const pending = [];
  for (let i = 0; i < kpiCount; i++) {
    await open(pg, 'dashboard');
    await pg.getByRole('button', { name: /View records/ }).nth(i).click();          // click 1
    await settle(pg, 1500);
    const slug = pg.url().replace(BASE, '').replace(/^\//, '').split('?')[0];
    if (slug && slug !== 'dashboard' && (await exceptions(pg)) === 0) drilled++;
    if (!SUMMARY_PAGES.includes(slug)) { pending.push(slug); continue; }
    summaryKpis++;
    let txt = await pg.locator('[data-testid="stMain"]').innerText();
    if (!/Evidence behind this record/.test(txt)) {
      const grid = pg.locator('[data-testid="stDataFrame"]').first();
      const box = await grid.boundingBox();
      if (box) { await pg.mouse.click(box.x + 18, box.y + 52); await settle(pg, 1500); }   // click 2: select the first row
      txt = await pg.locator('[data-testid="stMain"]').innerText();
    }
    if (/Evidence behind this record/.test(txt)) withEvidence++;
  }
  check('W9 every KPI opens its filtered records in one click (R-01)', drilled === kpiCount, `${drilled} of ${kpiCount}`);
  check('W9 evidence visible within two clicks on the five record pages (R-01)', withEvidence === summaryKpis,
        `${withEvidence} of ${summaryKpis} KPIs; pending pages (phase 3): ${[...new Set(pending)].join(', ') || 'none'}`);

  // ---- W10: role homes keep the first screen short (R-05)
  const fold = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const pf = await fold.newPage();
  for (const per of ['Executive Management', 'Compliance Officer', 'Risk Analyst', 'Control Owner', 'Internal Auditor']) {
    await open(pf, '');
    if (per !== 'Executive Management') await selectOption(pf, 'Viewing as', per);
    await settle(pf, 1200);
    const above = await pf.locator('[class*="st-key-wi_"]').evaluateAll(els => els.filter(e => {
      const r = e.getBoundingClientRect(); return r.height > 0 && r.top < 900; }).length);
    check(`W10 ${per}: at most 7 work items above the fold`, above >= 1 && above <= 7, `${above} items`);
    if (per === 'Compliance Officer') await pf.screenshot({ path: path.join(OUT, '19_today_compliance.png') });
  }
  await fold.close();

  // ---- W8: dark theme (OS preference) and narrow viewport
  const dark = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2, colorScheme: 'dark' });
  const pd = await dark.newPage();
  await open(pd, 'dashboard');
  const bg = await pd.evaluate(() => getComputedStyle(document.querySelector('[data-testid="stApp"]')).backgroundColor);
  check('W8 dark theme applies', /rgb\((\d+), (\d+), (\d+)\)/.test(bg) && bg.match(/\d+/g).slice(0, 3).every(v => +v < 60), bg);
  await shot(pd, '15_dashboard_dark.png');
  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  const pm = await mobile.newPage();
  await open(pm, '');
  check('W8 narrow viewport renders', (await exceptions(pm)) === 0);
  const sb = pm.locator('[data-testid="stSidebar"]');
  check('W8 navigation menu starts collapsed on a phone', (await sb.count()) === 0 || !(await sb.isVisible()));
  await shot(pm, '16_overview_mobile.png', false);

  check('No uncaught browser errors', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '));
  const browserVersion = browser.version();
  await browser.close();
  const passed = results.filter(r => r.ok).length;
  const summary = { base: BASE, passed, failed: results.length - passed, results, page_load_ms: timings,
                    environment: { node: process.version, platform: process.platform, browser: 'Chromium ' + browserVersion + ' (Playwright, headless)', viewport: '1440x1000 @2x; 390x844 @2x' } };
  fs.writeFileSync(path.join(OUT, 'e2e_results.json'), JSON.stringify(summary, null, 2));
  console.log(`\n${passed}/${results.length} checks passed`);
  process.exit(passed === results.length ? 0 : 1);
})().catch(e => { console.error(e); process.exit(2); });
