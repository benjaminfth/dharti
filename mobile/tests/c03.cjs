// Intercept only the unpublished B endpoints. Login and Work HTML use real Django.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
const fs = require('node:fs');
const path = require('node:path');
const sample = fs.readFileSync(path.join(__dirname,'../release/c01/work.html'),'utf8');
const work = JSON.parse(sample.match(/id="work">([^<]+)/)[1]);
const url = '/work/?day=2027-06-12';

async function check() {
  const baseURL = process.argv[2];
  assert.equal(new URL(baseURL).hostname,'127.0.0.1');
  const password = process.env.DEMO_PASSWORD;
  delete process.env.DEMO_PASSWORD;
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH});
  try {
    const page = await browser.newPage({baseURL,viewport:{width:360,height:800}});
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on('pageerror',e => errors.push(e.message));
    let running = false;
    const starts = [];
    await page.route('**/api/work/**', route => {
      const day = new URL(route.request().url()).searchParams.get('day');
      const mine = day === '2027-06-12';
      const items = mine ? [{...work.items[0],state:running?'running':'reserved'}] : [];
      return route.fulfill({json:{...work,items}});
    });
    await page.route('**/requests/41/start/',route => {
      const req = route.request();
      starts.push({key:req.headers()['idempotency-key'],body:req.postData(),csrf:req.headers()['x-csrftoken']});
      if (starts.length === 1) return route.fulfill({status:409,json:{code:'stale_version'}});
      if (starts.length === 2) return route.abort();
      running = true;
      return route.fulfill({json:{id:7,status:'running',event:93}});
    });
    await page.goto('/login/');
    await page.fill('#username','operator01');
    await page.fill('#password',password);
    await page.click('#session-form button');
    await page.waitForURL('**/work/');
    await page.goto(url);
    await page.getByText(/Simrol/).waitFor();
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const field = page.locator('#assignments input');
    const submit = page.locator('#assignments button');
    await field.fill('99.999999');
    await submit.click();
    assert.equal(starts.length,0);
    await field.fill('100');
    await submit.click();
    await page.getByText(/Assignment changed/).waitFor();
    assert(await submit.isDisabled());
    await page.reload();
    await field.fill('100.000001');
    await submit.evaluate(b => { b.click(); b.click(); });
    await page.getByText('Retry same start').waitFor();
    assert(await field.isDisabled());
    assert.equal(starts.length,2);
    await submit.click();
    await page.getByText('running',{exact:true}).waitFor();
    assert.equal(starts.length,3);
    assert.deepEqual(starts[1],starts[2]);
    assert.notEqual(starts[0].key,starts[1].key);
    assert.match(starts[1].key,/^[a-f0-9-]{36}$/);
    assert(starts[1].csrf);
    assert.deepEqual(JSON.parse(starts[1].body),{version:3,initial:'100.000001'});
    assert.equal(await submit.count(),0);
    await page.goto('/work/?day=2027-06-13');
    await page.getByText(/No assignments/).waitFor();
    assert.equal(await page.locator('#assignments section').count(),0);
    await page.getByRole('button',{name:'Sign out'}).click();
    await page.waitForURL('**/login/');
    await page.route('**/api/work/**',route => route.fulfill({json:{...work,items:[]}}));
    await page.fill('#username','operator02');
    await page.fill('#password',password);
    await page.click('#session-form button');
    await page.waitForURL('**/work/');
    await page.goto(url);
    await page.getByText(/No assignments/).waitFor();
    assert.doesNotMatch(await page.locator('body').innerText(), /Simrol|T01|operator01/);
    assert.deepEqual(errors,[]);
    console.log('C03 browser contract checks passed');
  } finally { await browser.close(); }
}
check().catch(error => { console.error(error); process.exitCode=1; });
