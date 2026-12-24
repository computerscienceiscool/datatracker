const {chromium} = require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs = require('node:fs');
const base = process.env.DATATRACKER_BROWSER_ORIGIN || 'http://127.0.0.1:8000';
const result = {scope:'Actual anonymous Chrome navigation through the main local instance', origin:base, checks:[], pages:[]};
const check=(ok,label)=>{if(!ok) throw new Error(label);result.checks.push(label);};
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome'});
 try {
  const context=await browser.newContext({serviceWorkers:'block'});
  await context.route('**/*', route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  const page=await context.newPage();
  for(const path of ['/','/doc/search/?name=mcp&type=slides','/meeting/mcp-503-cswg-workshop-status/session/cswg','/release/about']){
   const response=await page.goto(base+path,{waitUntil:'domcontentloaded'});
   check(response.status()===200,`${path}: page opens locally`);
   const links=await page.locator('nav a[href], footer a[href]').evaluateAll(nodes=>nodes.map(a=>({label:a.textContent.trim(),href:a.getAttribute('href')})));
   check(links.every(a=>a.href.startsWith('/')&&!a.href.startsWith('//')||a.href.startsWith('#')),`${path}: all header/footer anchor destinations are local`);
   const footer=page.locator('footer');
   const footerLinks=await footer.locator('a').evaluateAll(nodes=>nodes.map(a=>({label:a.textContent.trim(),href:a.getAttribute('href')})));
   check(footerLinks.length===2&&footerLinks[0].href==='/'&&footerLinks[1].href==='/release/about',`${path}: footer contains the real local Home and About destinations`);
   check(!/\b(IETF|IRTF|IAB|IANA|IPMC)\b/.test(await footer.innerText()),`${path}: inherited organization footer is absent`);
   check(!links.some(a=>/^(Registration|System status|Report a bug|IETF Lists|IRTF Lists)$/i.test(a.label)),`${path}: unconfigured service actions are absent`);
   result.pages.push({path,footer_links:footerLinks,header_footer_links:links});
  }
  check(!(await page.locator('#content').innerText()).includes('IETF'), 'About describes this installation without inherited IETF identity');
  check(await page.locator('#content').getByText('Installed software',{exact:true}).count()===1,'About shows actual installed version information');
  for(const path of ['/release/','/release/12.0.0/','/release/stats/']){
   const response=await context.request.get(base+path,{maxRedirects:0});
   check(response.status()===302&&response.headers().location==='/release/about',`${path}: old release URL redirects to local About`);
  }
  await page.goto(base+'/doc/search/?name=mcp&type=slides',{waitUntil:'domcontentloaded'});
  check(await page.locator('a[href="https://www.ietf.org/search"]').count()===0,'search has no inherited IETF website-search button');
  check(await page.getByText('Mailing list coming soon',{exact:true}).count()>=1,'accepted mailing-list informational text remains');
  await page.locator('footer').getByRole('link',{name:'About',exact:true}).click();
  check(new URL(page.url()).origin===base&&new URL(page.url()).pathname==='/release/about','real footer About click stays on this origin');
  await page.locator('footer').getByRole('link',{name:'Home',exact:true}).click();
  check(page.url()===base+'/','real footer Home click stays on this origin');
  result.successful=true;
  result.check_count=result.checks.length;
 } catch(error){result.successful=false;result.error=error.message.replace(/https?:\/\/\S+/g,'[URL omitted]');throw error;}
 finally {result.checked_at=new Date().toISOString();fs.writeFileSync('/tmp/t122-independent-navigation-browser.json',JSON.stringify(result,null,2)+'\n');await browser.close();}
 console.log(JSON.stringify({successful:result.successful,check_count:result.check_count,origin:base},null,2));
})().catch(error=>{console.error(error.message.replace(/https?:\/\/\S+/g,'[URL omitted]'));process.exitCode=1;});
