/* Real-browser walkthrough against the disposable T158 server only. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { chromium } = require(process.env.T158_PLAYWRIGHT_CORE || 'playwright-core');

const manifestPath = process.argv[2];
const output = path.resolve(process.argv[3] || '/tmp/t158-browser-evidence');
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const origin = new URL(manifest.base_url).origin;
assert.match(new URL(origin).hostname, /^(127\.0\.0\.1|localhost|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|10\.\d+\.\d+\.\d+)$/);
fs.mkdirSync(output, { recursive: true });
const fixtureDir = path.dirname(manifestPath);
const fixture = name => path.join(fixtureDir, name);
const hash = data => createHash('sha256').update(data).digest('hex');
const report = { scope: 'Headless Chrome with JavaScript; fictional disposable instance only', base_url: origin, steps: [], javascript_errors: [], local_http_errors: [], intentionally_blocked_external_origins: [], assets: {}, screenshots: [] };
let browser;
let pages = [];

async function step(name, fn) {
  try {
    const details = await fn();
    report.steps.push({ name, passed: true, ...details });
    console.log('PASS ' + name);
  } catch (error) {
    report.steps.push({ name, passed: false, error: String(error) });
    throw error;
  }
}

async function context() {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1100 }, acceptDownloads: true });
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin && !['data:', 'blob:', 'chrome-extension:'].includes(url.protocol)) {
      report.intentionally_blocked_external_origins.push(url.origin);
      return route.abort();
    }
    return route.continue();
  });
  ctx.on('page', page => {
    pages.push(page);
    page.on('pageerror', error => report.javascript_errors.push(String(error)));
    page.on('response', response => {
      const url = new URL(response.url());
      if (url.origin !== origin) return;
      if (response.status() >= 400) report.local_http_errors.push({ path: url.pathname, status: response.status() });
      if (/\.(js|css)$/.test(url.pathname)) report.assets[url.pathname] = response.status();
    });
  });
  return ctx;
}

async function signIn(page, account, destination) {
  await page.goto(origin + destination);
  await page.locator('#dt-login-form').waitFor();
  await page.locator('input[name=username]').fill(account.username);
  await page.locator('input[name=password]').fill(account.password);
  await Promise.all([
    page.waitForURL(url => !url.pathname.includes('/accounts/login/')),
    page.locator('#dt-login-form button[type=submit]').click(),
  ]);
  assert.equal(new URL(page.url()).pathname, destination);
}

async function upload(page, destination, title, file) {
  await page.goto(origin + destination);
  await page.locator('#id_title').fill(title);
  await page.locator('input[type=file]').setInputFiles(fixture(file));
  await page.locator('#id_approved').check();
  await Promise.all([
    page.waitForURL(url => url.pathname !== destination),
    page.locator('form:has(input[type=file]) button[type=submit]').click(),
  ]);
  const text = await page.locator('#content').innerText();
  const found = text.match(/Successfully uploaded slides as revision (\d+) of ([a-z0-9-]+)/i);
  assert.ok(found, 'Upload did not show a success message: ' + text.slice(0, 800));
  return { rev: found[1], name: found[2].replace(/\.$/, '') };
}

async function reference(page, destination) {
  await page.goto(origin + destination);
  await page.locator('#add_materials .select2-selection').waitFor();
  await page.locator('#add_materials .select2-selection').click();
  await page.locator('.select2-container--open .select2-search__field').fill('JJ Shared');
  const option = page.locator('.select2-results__option--selectable').filter({ hasText: /JJ (Revised )?Shared Presentation/ });
  await option.waitFor();
  assert.match(await option.innerText(), /JJ Demo Owner/);
  await option.click();
  await Promise.all([
    page.waitForEvent('load'),
    page.locator('#add_materials button[type=submit]').click(),
  ]);
  assert.match(await page.locator('#content').innerText(), /JJ (Revised )?Shared Presentation/);
}

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(output, name), fullPage: true });
  report.screenshots.push(name);
}

async function recipient(page, destination, title, revision) {
  await page.goto(origin + destination);
  const table = page.locator('#related-materials-table');
  await table.waitFor();
  assert.match(await table.innerText(), new RegExp(title));
  assert.match(await table.innerText(), new RegExp('\\b' + revision + '\\b'));
  assert.match(await table.innerText(), /JJ Demo Owner/);
  assert.ok(!(await page.locator('#content').innerText()).includes('JJ Owner Only'));
  assert.equal(await table.locator('tbody tr').count(), 1);
  return table.locator('tbody tr a').first().getAttribute('href');
}

async function openCriteria(page) {
  if (!(await page.locator('#search-collapse').evaluate(el => el.classList.contains('show')))) {
    await page.locator('[data-bs-target="#search-collapse"]').click();
    await page.locator('#search-collapse.show').waitFor();
  }
}

async function searchSubmit(page) {
  assert.equal(await page.locator('#search_form button[type=submit]').first().isEnabled(), true, 'Top Search button must be enabled for a nonempty group filter even with a blank title');
  await Promise.all([page.waitForEvent('load'), page.locator('#search_form button[type=submit]').first().click()]);
}

async function pdfThroughLink(page, detailPath, expectedFile) {
  await page.goto(origin + detailPath);
  const link = page.locator('#materials-content a').filter({ hasText: 'Download as PDF' });
  await link.waitFor();
  const href = new URL(await link.getAttribute('href'), origin).href;
  const responseWait = page.waitForResponse(r => r.url() === href && r.status() === 200);
  const downloadWait = page.waitForEvent('download', { timeout: 5000 }).catch(() => null);
  await link.click({ noWaitAfter: true });
  const response = await responseWait;
  assert.match(response.headers()['content-type'], /^application\/pdf/);
  let bytes;
  let payloadVerification = 'clicked response or browser download';
  let inlineViewerObserved = false;
  try { bytes = await response.body(); }
  catch {
    const download = await downloadWait;
    assert.ok(download, 'PDF response body unavailable without a download');
    const saved = path.join(output, 'download-' + path.basename(expectedFile));
    await download.saveAs(saved);
    bytes = fs.readFileSync(saved);
  }
  if (!bytes.subarray(0, 5).equals(Buffer.from('%PDF-'))) {
    // Chrome may expose the inline viewer's HTML as the navigation body.
    // The click/status above is a browser check; fetch payload bytes separately.
    inlineViewerObserved = bytes.toString('utf8').includes('application/pdf');
    assert.equal(inlineViewerObserved, true, 'Unexpected non-PDF navigation body');
    const payload = await page.context().request.get(href);
    assert.equal(payload.status(), 200);
    assert.match(payload.headers()['content-type'], /^application\/pdf/);
    bytes = await payload.body();
    payloadVerification = 'browser-context HTTP client after inline-viewer click';
  }
  assert.ok(bytes.equals(fs.readFileSync(fixture(expectedFile))), 'PDF payload differs from uploaded fixture');
  return { detail_path: detailPath, pdf_path: new URL(href).pathname, browser_link_clicked: true, status: response.status(), payload_verification: payloadVerification, inline_viewer_observed: inlineViewerObserved, sha256: hash(bytes) };
}

(async () => {
  try {
    browser = await chromium.launch({ executablePath: process.env.T158_CHROME || '/usr/bin/google-chrome', headless: true, args: ['--disable-dev-shm-usage'] });
    report.browser_version = browser.version();
    const owner = await (await context()).newPage();
    const manager = await (await context()).newPage();
    const reader = await (await context()).newPage();
    for (const page of [owner, manager, reader]) page.setDefaultTimeout(15000);
    await step('Owner signs in through the real login form', async () => { await signIn(owner, manifest.accounts.owner, manifest.upload_path); });
    let shared;
    await step('Owner uploads shared and control PDFs through the visible forms', async () => {
      shared = await upload(owner, manifest.upload_path, 'JJ Shared Presentation', 'shared-00.pdf');
      const control = await upload(owner, manifest.upload_path, 'JJ Owner Only', 'control.pdf');
      assert.equal(shared.rev, '00'); assert.equal(control.rev, '00');
      return { shared_name: shared.name, control_name: control.name };
    });
    await step('Recipient manager signs in through the real login form', async () => { await signIn(manager, manifest.accounts.manager, manifest.recipient_manage_paths[0]); });
    if (manifest.typed_recipients) await step('Area Team and WG navigation and empty-state pages work before references', async () => {
      for (let i = 0; i < manifest.recipient_document_paths.length; i++) {
        await reader.goto(origin + manifest.recipient_document_paths[i]);
        assert.match(await reader.locator('#content').innerText(), /No materials have been referenced/);
        assert.equal(await reader.getByRole('link', { name: 'Manage material references', exact: true }).count(), 0);
        const about = '/group/' + manifest.recipient_groups[i] + '/about/';
        await manager.goto(origin + about);
        await Promise.all([manager.waitForURL(url => url.pathname === manifest.recipient_document_paths[i]), manager.getByRole('link', { name: 'Related materials', exact: true }).click()]);
        assert.equal(new URL(manager.url()).pathname, manifest.recipient_document_paths[i]);
        await manager.getByRole('link', { name: 'Manage material references', exact: true }).waitFor();
      }
      return { recipient_types: manifest.recipient_types };
    });
    await step('Select2 autocomplete and reference forms work for recipient groups', async () => {
      for (const destination of manifest.recipient_manage_paths) await reference(manager, destination);
      await screenshot(manager, '01-reference-management.png');
    });
    const detail = '/doc/' + shared.name + '/';
    await step('Anonymous recipient pages show only the shared deck at revision 00', async () => {
      for (const destination of manifest.recipient_document_paths) assert.equal(await recipient(reader, destination, 'JJ Shared Presentation', '00'), detail);
      await screenshot(reader, '02-recipient-original.png');
    });
    await step('Search link, Bootstrap criteria, and optional recipient scope work with JavaScript', async () => {
      await reader.getByRole('link', { name: "Search this group's owned and referenced slides and minutes" }).click();
      await reader.waitForLoadState('load');
      const servedSearch = await reader.request.get(origin + '/static/ietf/js/doc-search.js');
      report.search_asset_sha256 = hash(await servedSearch.body());
      assert.equal(report.search_asset_sha256, hash(fs.readFileSync(path.join(__dirname, '../ietf/static/js/doc-search.js'))), 'Browser server must serve the corrected search source');
      assert.ok((await reader.locator('#content').innerText()).includes('JJ Shared Presentation'));
      assert.ok(!(await reader.locator('#content').innerText()).includes('JJ Owner Only'));
      await openCriteria(reader);
      assert.equal(await reader.locator('#id_include_material_references').isChecked(), true);
      await reader.locator('#id_include_material_references').uncheck();
      await searchSubmit(reader);
      assert.match(await reader.locator('#content').innerText(), /No documents match/);
      await openCriteria(reader);
      await reader.locator('#id_include_material_references').check();
      await searchSubmit(reader);
      assert.ok((await reader.locator('#content').innerText()).includes('JJ Shared Presentation'));
      await reader.locator('#id_name').fill('JJ Does Not Exist');
      await searchSubmit(reader);
      assert.match(await reader.locator('#content').innerText(), /No documents match/);
      await reader.locator('#id_name').fill('JJ Shared');
      await searchSubmit(reader);
      assert.ok((await reader.locator('#content').innerText()).includes('JJ Shared Presentation'));
      await screenshot(reader, '03-recipient-search.png');
    });
    if (manifest.typed_recipients) await step('All three recipient types find the record through their own search links', async () => {
      for (const destination of manifest.recipient_document_paths) {
        await reader.goto(origin + destination);
        await reader.getByRole('link', { name: "Search this group's owned and referenced slides and minutes" }).click();
        await reader.waitForLoadState('load');
        assert.match(await reader.locator('#content').innerText(), /JJ Shared Presentation/);
        assert.ok(!(await reader.locator('#content').innerText()).includes('JJ Owner Only'));
      }
    });
    await step('Owner submits revision 01 through the visible revision form', async () => {
      const result = await upload(owner, manifest.revision_path_template.replace('T158_DOCUMENT_NAME', shared.name), 'JJ Revised Shared Presentation', 'shared-01.pdf');
      assert.equal(result.name, shared.name); assert.equal(result.rev, '01');
    });
    await step('All recipient groups retain their links and display revision 01', async () => {
      for (const destination of manifest.recipient_document_paths) assert.equal(await recipient(reader, destination, 'JJ Revised Shared Presentation', '01'), detail);
      await screenshot(reader, '04-recipient-revised.png');
    });
    await step('Reader clicks the current and historical PDF links and receives exact bytes', async () => {
      const current = await pdfThroughLink(reader, detail, 'shared-01.pdf');
      await reader.goto(origin + detail);
      await reader.locator(`a[href="${detail}00/"]`).click();
      await reader.waitForLoadState('load');
      assert.match(await reader.locator('#content').innerText(), /old version/);
      await screenshot(reader, '05-old-revision-detail.png');
      const old = await pdfThroughLink(reader, new URL(reader.url()).pathname, 'shared-00.pdf');
      return { current, old };
    });
    if (manifest.typed_recipients) await step('Curators remove references without removing other recipients or the PDF', async () => {
      for (let i = 0; i < manifest.recipient_manage_paths.length; i++) {
        await manager.goto(origin + manifest.recipient_manage_paths[i]);
        await Promise.all([manager.waitForEvent('load'), manager.getByRole('button', { name: 'Remove reference to JJ Revised Shared Presentation', exact: true }).click()]);
        await reader.goto(origin + manifest.recipient_document_paths[i]);
        assert.match(await reader.locator('#content').innerText(), /No materials have been referenced/);
        if (i + 1 < manifest.recipient_document_paths.length) await recipient(reader, manifest.recipient_document_paths[i + 1], 'JJ Revised Shared Presentation', '01');
      }
      return { current_pdf_after_removals: await pdfThroughLink(reader, detail, 'shared-01.pdf') };
    });
    assert.deepEqual(report.javascript_errors, [], 'Browser JavaScript errors occurred');
    assert.deepEqual(report.local_http_errors, [], 'Local HTTP errors occurred');
    assert.ok(Object.keys(report.assets).some(url => url.endsWith('/select2.js')));
    assert.ok(Object.keys(report.assets).some(url => url.endsWith('/doc-search.js')));
    report.successful = true;
  } catch (error) {
    report.successful = false;
    report.error = String(error.stack || error);
    for (let i = 0; i < pages.length; i++) {
      if (!pages[i].isClosed()) {
        try { await screenshot(pages[i], `failure-${i}.png`); } catch {}
      }
    }
    process.exitCode = 1;
  } finally {
    report.intentionally_blocked_external_origins = [...new Set(report.intentionally_blocked_external_origins)];
    if (browser) await browser.close();
    fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(report, null, 2) + '\n');
    console.log('T158_BROWSER_RESULTS ' + path.join(output, 'results.json'));
  }
})();
