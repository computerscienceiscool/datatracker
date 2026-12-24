// Real anonymous browser proof of the approved MCP 503 navigation changes.
const {chromium} = require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const base = 'http://127.0.0.1:8000';
const meeting = 'mcp-503-cswg-workshop-status';
const sessionPath = '/meeting/' + meeting + '/session/cswg';
const minutes = 'minutes-' + meeting + '-202612032300';
const decks = [
  {suffix: 'datatracker', source: '/home/jj/lab/cswg/workshop-2026-12-03-datatracker'},
  {suffix: 'ietf-trip-report', source: '/home/jj/lab/cswg/workshop-2026-12-03-ietf-trip-report-stevegt'},
].map(d => ({...d, name: 'slides-' + meeting + '-sessa-' + d.suffix,
  manifest: JSON.parse(fs.readFileSync(path.join(d.source, 'presentation.json'), 'utf8'))}));
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 't122-navigation-browser-'));
const result = {origin: base, scope: 'Actual anonymous Chrome clicks; GET-only; external requests blocked',
  checks: [], decks: [], vesta_external_check: 'Connection refused; not browser-tested through Vesta in this run'};
function check(value, label) {
  if (!value) throw new Error(label);
  result.checks.push(label);
}
const normal = s => s.replace(/\s+/g, ' ').trim();
(async () => {
  let browser;
  try {
    browser = await chromium.launch({headless: true, executablePath: '/usr/bin/google-chrome'});
    const context = await browser.newContext({acceptDownloads: true, serviceWorkers: 'block'});
    await context.route('**/*', route => {
      const request = route.request();
      return request.method() === 'GET' && new URL(request.url()).origin === base ? route.continue() : route.abort();
    });
    const snapshot = async () => {
      const documents = [];
      for (const d of decks) {
        const response = await context.request.get(base + '/doc/' + d.name + '/doc.json');
        check(response.status() === 200, d.name + ': metadata snapshot HTTP 200');
        documents.push(await response.json());
      }
      const response = await context.request.get(base + '/api/v1/meeting/sessionpresentation/?session=36233&limit=100');
      check(response.status() === 200, 'session associations HTTP 200');
      return {documents, associations: await response.json()};
    };
    const before = await snapshot();
    const page = await context.newPage();
    for (const d of decks) {
      const canonical = '/doc/' + d.name + '/';
      let response = await page.goto(base + '/doc/search/?' + new URLSearchParams({name: d.name, doctypes: 'slides'}), {waitUntil: 'domcontentloaded'});
      check(response.status() === 200, d.name + ': slide search page HTTP 200');
      const link = page.locator('td.doc[data-sort-number="' + d.name + '"] a').first();
      check(await link.getAttribute('href') === canonical, d.name + ': search href is canonical root-relative route');
      await Promise.all([page.waitForURL(base + canonical), link.click()]);
      // The existing summary is intentionally collapsed; exercise its actual Expand control.
      if (!normal(await page.locator('body').innerText()).includes(normal(d.manifest.summary))) {
        for (const expand of await page.getByRole('button', {name: 'Expand', exact: true}).all()) {
          if (await expand.isVisible()) await expand.click();
        }
      }
      check(normal(await page.locator('body').innerText()).includes(normal(d.manifest.summary)), d.name + ': approved summary visible after search click and expansion');
      response = await page.goto(base + sessionPath, {waitUntil: 'domcontentloaded'});
      check(response.status() === 200, d.name + ': session page HTTP 200');
      const title = page.getByRole('link', {name: d.manifest.title, exact: true});
      check(await title.getAttribute('href') === canonical, d.name + ': session title href is canonical root-relative route');
      await Promise.all([page.waitForURL(base + canonical), title.click()]);
      const button = page.getByRole('link', {name: 'Download as PDF', exact: true});
      const href = await button.getAttribute('href');
      check(href.startsWith('/meeting/') && href.endsWith('-00.pdf'), d.name + ': explicit PDF download retains existing local file route');
      const pending = page.waitForEvent('download');
      await button.click();
      const download = await pending;
      check(await download.failure() === null, d.name + ': actual browser download succeeds');
      const file = path.join(temp, path.basename(download.suggestedFilename()));
      await download.saveAs(file);
      const digest = crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
      check(digest === d.manifest.artifact_sha256.pdf, d.name + ': downloaded PDF equals source manifest hash');
      const revision = await context.request.get(base + '/doc/' + d.name + '/00/');
      check(revision.status() === 200, d.name + ': existing revision 00 URL remains accessible');
      const history = await context.request.get(base + '/doc/' + d.name + '/history/');
      check(history.status() === 200, d.name + ': existing history URL remains accessible');
      result.decks.push({document: d.name, search_href: canonical, session_title_href: canonical,
        pdf_href: href, sha256: digest, filename: download.suggestedFilename()});
    }
    await page.goto(base + sessionPath, {waitUntil: 'domcontentloaded'});
    const title = page.getByRole('link', {name: 'MCP 503 CSWG Workshop Status', exact: true});
    check(await title.getAttribute('href') === '/doc/' + minutes + '/', 'minutes title uses canonical root-relative route');
    await Promise.all([page.waitForURL(base + '/doc/' + minutes + '/'), title.click()]);
    const markdownHref = await page.getByRole('link', {name: 'markdown', exact: true}).getAttribute('href');
    check(markdownHref.startsWith('/meeting/'), 'minutes Markdown link remains root-relative');
    const markdown = await context.request.get(base + markdownHref);
    check(markdown.status() === 200, 'minutes Markdown remains accessible');
    const digest = crypto.createHash('sha256').update(await markdown.body()).digest('hex');
    check(digest === '86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b', 'minutes Markdown bytes unchanged');
    const after = await snapshot();
    check(JSON.stringify(before) === JSON.stringify(after), 'document identities, metadata, revisions, history metadata, and session associations unchanged during browser run');
    result.minutes = {document: minutes, markdown_href: markdownHref, sha256: digest};
    result.before = before;
    result.after = after;
    result.successful = true;
    result.check_count = result.checks.length;
    await context.close();
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, {recursive: true, force: true});
    result.temporary_downloads_removed = !fs.existsSync(temp);
    fs.writeFileSync('/tmp/t122-navigation-browser-results.json', JSON.stringify(result, null, 2) + '\n');
  }
  console.log(JSON.stringify({successful: result.successful, check_count: result.check_count, evidence: '/tmp/t122-navigation-browser-results.json'}));
})().catch(error => { console.error(error); process.exitCode = 1; });
