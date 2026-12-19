const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');

async function check() {
  const baseURL = process.argv[2];
  assert.equal(new URL(baseURL).hostname,'127.0.0.1');
  const password = process.env.DEMO_PASSWORD;
  delete process.env.DEMO_PASSWORD;
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH});
  try {
    const page = await browser.newPage({baseURL,viewport:{width:360,height:800}});
    page.setDefaultTimeout(6000);
    const errors = [], posts = [];
    page.on('pageerror',error => errors.push(error.message));
    let due = '3000.00', outcome = 'ok', reads = 0;
    await page.route('**/api/collections/**',route => {
      reads++;
      const items = due ? [{id:9,job:7,farmer:1,due},{id:10,job:null,farmer:2,due:'900.00'}] : [];
      return route.fulfill({json:{page:1,has_more:false,items}});
    });
    await page.route('**/charges/9/pay/',route => {
      const req=route.request();
      posts.push({key:req.headers()['idempotency-key'],csrf:req.headers()['x-csrftoken'],body:req.postData()});
      if(outcome==='lost') return route.abort();
      if(outcome==='reject') return route.fulfill({status:422,json:{code:'invalid_amount'}});
      if(outcome==='conflict') return route.fulfill({status:409,json:{code:'duplicate_reference'}});
      due = outcome==='ok' ? '2000.00' : null;
      return route.fulfill({json:{id:outcome==='ok'?21:22,status:'recorded',event:95}});
    });
    await page.goto('/login/');
    await page.fill('#username','operator01');
    await page.fill('#password',password);
    await page.click('#session-form button');
    await page.waitForURL('**/work/');
    await page.click('a[href="/collections/"]');
    const input=page.locator('#lines input');
    const review=page.locator('#lines button');
    const submit=page.locator('#confirm-cash');
    await page.getByText('₹3,000.00',{exact:true}).waitFor();
    assert.equal(await input.count(),1);
    assert.doesNotMatch(await page.innerText('body'),/UPI|900\.00|Charge #10/);
    for(const value of ['0','-1','1.234','3000.01','1e3']){
      await input.fill(value);
      await review.click();
      assert(!await page.isVisible('#cash-review'));
      assert.equal(await input.getAttribute('aria-invalid'),'true');
    }
    await input.fill('1000');
    await review.click();
    await page.click('#cancel-cash');
    assert.equal(posts.length,0);
    await review.click();
    assert.equal(await page.innerText('#confirm-amount'),'₹1,000.00');
    await submit.evaluate(b=>{b.click();b.click();});
    await page.getByText('₹2,000.00',{exact:true}).waitFor();
    assert.equal(reads,2);
    assert.equal(posts.length,1);
    assert.match(posts[0].key,/^[0-9a-f-]{36}$/);
    assert(posts[0].csrf);
    assert.deepEqual(JSON.parse(posts[0].body),{amount:'1000.00',method:'cash'});
    assert.match(await page.innerText('#receipt'),/Test receipt #21/);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    if(process.env.C02_SCREENSHOT) await page.screenshot({path:process.env.C02_SCREENSHOT.replace('c02-work','c06-cash')});
    async function pay(amount){
      await input.fill(amount);
      await review.click();
      await submit.click();
    }
    outcome='reject';
    await pay('1');
    await page.getByText(/Entry rejected/).waitFor();
    outcome='lost';
    await pay('2000');
    await page.getByText(/Receipt unconfirmed/).waitFor();
    await page.evaluate(()=>window.dispatchEvent(new Event('online')));
    await page.click('#refresh-cash');
    await input.waitFor();
    assert(await input.isDisabled());
    assert.equal(posts.length,3);
    assert.notEqual(posts[1].key,posts[2].key);
    outcome='replayed';
    await page.click('#retry-payment');
    await submit.click();
    await page.getByText('No open charges.').waitFor();
    assert.deepEqual(posts[2],posts[3]);
    assert.match(await page.innerText('#receipt'),/Test receipt #22/);
    due='10.00';
    outcome='conflict';
    await page.click('#refresh-cash');
    await pay('0.01');
    await page.getByText(/conflicts with current/).waitFor();
    await input.waitFor();
    assert(!await page.isVisible('#retry-payment'));
    assert(await input.isDisabled());
    assert.equal(posts.length,5);
    assert.deepEqual(errors,[]);
    console.log('C06 simulated cash, refreshed dues, rejection and recovery checks passed');
  } finally { await browser.close(); }
}
check().catch(error=>{console.error(error);process.exitCode=1;});
