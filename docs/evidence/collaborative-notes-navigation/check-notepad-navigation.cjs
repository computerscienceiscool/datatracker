const {chromium} = require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs = require('node:fs');
const crypto = require('node:crypto');
const base = 'http://127.0.0.1:8000';
const minutes = 'minutes-mcp-503-cswg-workshop-status-202612032300';
(async () => {
  const browser = await chromium.launch({headless: true, executablePath: '/usr/bin/google-chrome'});
  const checks = [];
  const check = (ok, label) => {if (!ok) throw new Error(label); checks.push(label);};
  try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    await context.route('**/*', route => route.request().method() === 'GET' && new URL(route.request().url()).origin === base ? route.continue() : route.abort());
    const page = await context.newPage();
    const response = await page.goto(base + '/meeting/mcp-503-cswg-workshop-status/session/cswg', {waitUntil: 'domcontentloaded'});
    check(response.status() === 200, 'main MCP 503 session responds');
    check(await page.locator('a[href^="https://notes.ietf.org/"]').count() === 0, 'session has no inherited IETF notepad anchor');
    check(await page.locator('a.collaborative-notes-link').count() === 0, 'anonymous visitor has no editor action link');
    const link = page.getByRole('link', {name: 'MCP 503 CSWG Workshop Status', exact: true});
    check(await link.getAttribute('href') === '/doc/' + minutes + '/', 'public minutes record link remains root-relative');
    await Promise.all([page.waitForURL(base + '/doc/' + minutes + '/'), link.click()]);
    const rawHref = await page.getByRole('link', {name: 'markdown', exact: true}).getAttribute('href');
    const raw = await context.request.get(base + rawHref);
    check(raw.status() === 200, 'published minutes Markdown remains available');
    const digest = crypto.createHash('sha256').update(await raw.body()).digest('hex');
    check(digest === '86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b', 'published minutes bytes unchanged');
    const workspacePath = '/meeting/meeting-minutes/164737/collaboration/workspace';
    const workspace = await context.request.get(base + workspacePath, {maxRedirects: 0});
    check(workspace.status() === 302 && workspace.headers().location.startsWith('/accounts/login/'), 'anonymous workspace request requires local login');
    const result = {checked_at: new Date().toISOString(), successful: true, check_count: checks.length, checks,
      origin: base, minutes_id: 164737, workspace_path: workspacePath,
      scope: 'Anonymous browser/read-only requests against main instance; editor disabled there; no signed-in or live-editor claim',
      main_editor_enabled: false, demo_instance_changed: false};
    fs.writeFileSync('/tmp/t122-notepad-browser-results.json', JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify(result, null, 2));
    await context.close();
  } finally {await browser.close();}
})().catch(error => {console.error(error); process.exitCode = 1;});
