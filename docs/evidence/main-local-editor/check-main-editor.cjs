const {chromium} = require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs = require('node:fs');
const crypto = require('node:crypto');
const base = process.env.DATATRACKER_BROWSER_ORIGIN || 'http://127.0.0.1:8000';
const editorOrigin = 'http://127.0.0.1:3000';
const privateRoot = '/home/jj/lab/cswg/datatracker/.local-grid-editor';
const result = {scope: 'Assistant-run real browser using a temporary session for the existing JJ account; no password/role change',
  main_origin: base, editor_origin: editorOrigin, checks: [], existing_minutes_imported: false};
const check = (ok, label) => {if (!ok) throw new Error(label); result.checks.push(label);};
(async () => {
  const browser = await chromium.launch({headless: true, executablePath: '/usr/bin/google-chrome'});
  try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    const cookie = JSON.parse(fs.readFileSync(privateRoot + '/browser-session.json', 'utf8'));
    cookie.domain = new URL(base).hostname;
    await context.addCookies([cookie]);
    await context.route('**/*', route => [base, editorOrigin].includes(new URL(route.request().url()).origin) ? route.continue() : route.abort());
    const page = await context.newPage();
    const response = await page.goto(base + '/meeting/mcp-503-cswg-workshop-status/session/cswg', {waitUntil: 'domcontentloaded'});
    check(response.status() === 200, 'main session is available on port 8000');
    const notepad = page.locator('a.collaborative-notes-link');
    check(await notepad.count() === 1, 'existing JJ material-manager account sees one notepad link');
    const workspace = await notepad.getAttribute('href');
    check(workspace === '/meeting/meeting-minutes/164737/collaboration/workspace', 'notepad maps to the exact existing MCP 503 minutes record');
    await Promise.all([page.waitForURL(base + workspace), notepad.click()]);
    check(await page.locator('#grid-editor-workspace').count() === 1, 'notepad click opens the main-site collaborative workspace');
    const start = page.getByRole('button', {name: 'Start collaboration', exact: true});
    if (await start.count()) {
      const imported = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/collaboration/import'));
      await start.click();
      const response = await imported;
      check([200, 201].includes(response.status()), 'explicit Start collaboration imports through the existing authorized endpoint');
      result.existing_minutes_imported = true;
    }
    await page.locator('#grid-editor-frame').waitFor({state: 'visible', timeout: 30000});
    const iframe = page.frameLocator('#grid-editor-frame');
    await iframe.locator('.cm-content[contenteditable="true"]').waitFor({state: 'visible', timeout: 30000});
    check(true, 'existing editor is visibly editable inside the main Datatracker workspace');
    const status = iframe.locator('#status');
    await status.waitFor({state: 'visible', timeout: 15000});
    result.editor_status = (await status.innerText()).trim();
    check(!/denied|error|expired/i.test(result.editor_status), 'editor does not report an authorization/error/expiry state');
    const displayed = await iframe.locator('.cm-content').innerText();
    check(displayed.includes('503'), 'live editor displays the actual MCP 503 notes rather than a new empty document');
    const editorFrame = page.frames().find(f => f.url().startsWith(editorOrigin + '/embed'));
    check(Boolean(editorFrame), 'editor iframe reaches the dedicated local helper on port 3000');
    check(!/[?&](handoff|access_token)=/.test(editorFrame.url()), 'handoff is consumed without leaving a bootstrap token in the displayed editor URL');
    result.workspace_path = workspace;
    result.editor_frame_origin_and_path = editorOrigin + '/embed';
    const source = await context.request.get(base + '/meeting/mcp-503-cswg-workshop-status/materials/minutes-mcp-503-cswg-workshop-status-202612032300-00.md');
    check(source.status() === 200, 'published source minutes remain available');
    const digest = crypto.createHash('sha256').update(await source.body()).digest('hex');
    check(digest === '86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b', 'published minutes bytes remain unchanged after creating the live editor copy');
    result.published_minutes_sha256 = digest;
    await page.reload({waitUntil: 'domcontentloaded'});
    await page.frameLocator('#grid-editor-frame').locator('.cm-content[contenteditable="true"]').waitFor({state: 'visible', timeout: 30000});
    check(true, 'editor reopens after a real workspace reload');
    const anonymous = await browser.newContext({serviceWorkers: 'block'});
    const denied = await anonymous.request.get(base + workspace, {maxRedirects: 0});
    check(denied.status() === 302 && denied.headers().location.startsWith('/accounts/login/'), 'anonymous visitor still requires login');
    await anonymous.close();
    await context.close();
    result.successful = true;
    result.check_count = result.checks.length;
  } catch(error) {
    result.successful = false;
    result.error = error.message.replace(/https?:\/\/\S+/g, '[URL omitted]');
    throw error;
  } finally {
    result.checked_at = new Date().toISOString();
    fs.writeFileSync('/tmp/t122-main-editor-browser-results.json', JSON.stringify(result, null, 2) + '\n');
    await browser.close();
  }
  console.log(JSON.stringify(result, null, 2));
})().catch(error => {console.error(error.message.replace(/https?:\/\/\S+/g, '[URL omitted]')); process.exitCode = 1;});
