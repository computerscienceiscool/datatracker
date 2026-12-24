const {chromium}=require('/tmp/dtmap-download-browser/node_modules/playwright');
const fs=require('node:fs');
const base=process.env.DATATRACKER_BROWSER_ORIGIN||'http://127.0.0.1:8000';
const result={scope:'Actual local group/session and compiled interactive-agenda chat UI; no record edits',origin:base,checks:[]};
const check=(ok,label)=>{if(!ok)throw new Error(label);result.checks.push(label);};
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome'});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
  await context.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
  const page=await context.newPage();
  for(const path of ['/group/cswg/about/','/wg/nomcon/about/','/meeting/mcp-503-cswg-workshop-status/session/cswg']){
   const response=await page.goto(base+path,{waitUntil:'domcontentloaded'});
   check(response.status()===200,`${path}: local page opens`);
   const statuses=page.locator('.team-chat-status');
   check(await statuses.count()>0,`${path}: unconfigured chat remains visible`);
   check((await statuses.allTextContents()).every(s=>s.trim()==='Team chat is not configured'),`${path}: approved status wording is used`);
   check(await page.locator('a.team-chat-status, button.team-chat-status').count()===0,`${path}: status does not pretend to be a working action`);
   check(await page.locator('a[href*="zulip.ietf.org"], a[href*="ietf.org/jabber/logs/"]').count()===0,`${path}: inherited chat destinations are absent`);
  }
  const response=await context.request.get(base+'/api/meeting/990/agenda-data');
  check(response.status()===200,'existing local full-meeting agenda API opens');
  const data=await response.json();
  check(data.schedule.length>0,'interactive proof uses actual scheduled local data');
  check(data.schedule.every(x=>!x.links.chat&&!x.links.chatArchive),'agenda API has no inherited live or historical chat fallback');
  check(data.schedule.every(x=>!x.links.notes||x.links.notes.startsWith('/meeting/meeting-minutes/')),'agenda API only supplies local notes workspace identities');
  const agenda=await page.goto(base+'/meeting/990/agenda',{waitUntil:'domcontentloaded'});
  check(agenda.status()===200,'actual interactive agenda page opens');
  await page.locator('.agenda-table-cell-links .team-chat-status').first().waitFor({state:'visible',timeout:30000});
  check(true,'compiled wide-screen agenda visibly shows Team chat is not configured');
  check(await page.locator('.agenda-table-cell-links .team-chat-status').first().innerText()==='Team chat is not configured','interactive agenda uses the approved status wording');
  check(await page.locator('a[href*="zulip.ietf.org"], a[href*="notes.ietf.org"], a[href*="ietf.org/jabber/logs/"]').count()===0,'interactive agenda has no inherited chat or notes anchors');
  await page.setViewportSize({width:800,height:1000});
  const menu=page.locator('.agenda-table-cell-links-buttons').first().getByRole('button').first();
  await menu.click();
  await page.locator('.team-chat-status:visible').filter({hasText:'Team chat is not configured'}).first().waitFor({state:'visible',timeout:15000});
  check(true,'compact agenda menu keeps the unconfigured chat feature visible');
  check(await page.locator('.team-chat-status').evaluateAll(nodes=>nodes.every(n=>!n.closest('a'))),'status in desktop and compact rendering is not a fake link');
  result.successful=true;result.check_count=result.checks.length;
 }catch(error){result.successful=false;result.error=error.message.replace(/https?:\/\/\S+/g,'[URL omitted]');throw error;}
 finally{result.checked_at=new Date().toISOString();fs.writeFileSync('/tmp/t122-team-chat-browser.json',JSON.stringify(result,null,2)+'\n');await browser.close();}
 console.log(JSON.stringify(result,null,2));
})().catch(e=>{console.error(e.message.replace(/https?:\/\/\S+/g,'[URL omitted]'));process.exitCode=1;});
