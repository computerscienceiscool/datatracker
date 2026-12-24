const {chromium} = require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({headless: true, executablePath: '/usr/bin/google-chrome'});
  const checks = [];
  const check = (ok, label) => { if (!ok) throw new Error(label); checks.push(label); };
  try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    await context.route('**/*', route => route.request().method() === 'GET' && new URL(route.request().url()).origin === 'http://127.0.0.1:8000' ? route.continue() : route.abort());
    const page = await context.newPage();
    const response = await page.goto('http://127.0.0.1:8000/doc/search/', {waitUntil: 'domcontentloaded'});
    check(response.status() === 200, 'local search page returns HTTP 200');
    const placeholder = page.getByText('Mailing list coming soon', {exact: true});
    check(await placeholder.isVisible(), 'mailing-list placeholder is visible');
    check(await placeholder.evaluate(el => el.tagName === 'SPAN' && el.closest('a, button, form') === null), 'placeholder is informational text outside interactive controls and forms');
    check(await page.locator('a[href="https://mailarchive.ietf.org/arch/"]').count() === 0, 'inherited mail-archive search button removed');
    check(await page.locator('input[type="email"]').count() === 0, 'search page has no email-collection field');
    check(await page.locator('form#search_form').getAttribute('action') === '/doc/search', 'existing local document search remains available');
    check(await page.locator('a[href="https://www.ietf.org/search"]').count() === 1, 'separate IETF website-search button remains unchanged pending discussion');
    const result = {checked_at: new Date().toISOString(), origin: 'http://127.0.0.1:8000', successful: true, check_count: checks.length, checks, scope: 'Isolated anonymous Chrome; GET only; no signup or email collection', vesta: 'Not checked in this placeholder run'};
    fs.writeFileSync('/tmp/t122-placeholder-browser-result.json', JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify(result, null, 2));
    await context.close();
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
