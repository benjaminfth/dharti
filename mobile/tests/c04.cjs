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
    const errors = [], calls = [];
    page.on('pageerror',error => errors.push(error.message));
    const active = {request:41, job:7, initial:'100.000000', village:'Simrol', code:'T01'};
    // Only the test browser supplies B's pending server context.
    await page.route('**/work/',async route => {
      const response = await route.fetch();
      const body = (await response.text()).replace(
        /(<script id="active-job" type="application\/json">)[^<]*/, '$1'+JSON.stringify(active));
      await route.fulfill({response,body});
    });
    await page.route('**/api/work/**',route => route.fulfill({json:{items:[],page:1,has_more:false}}));
    const quote = {job:7,quantity:'3.000000',unit:'hour',rate:'1000.00',amount:'3000.00'};
    let release;
    const delayed = new Promise(resolve => { release=resolve; });
    await page.route('**/jobs/7/quote/',async route => {
      const req=route.request();
      calls.push({body:req.postDataJSON(),headers:req.headers()});
      if (calls.length===1) return route.abort();
      if (calls.length===2) await delayed;
      if (calls.length===4) return route.fulfill({json:{...quote,job:8}});
      if (calls.length===5) return route.fulfill({status:422,json:{fields:{acres:'Check acreage.'}}});
      if (calls.length===6) return route.fulfill({status:409,json:{code:'already_closed'}});
      return route.fulfill({json:quote});
    });
    await page.goto('/login/');
    await page.fill('#username','operator01');
    await page.fill('#password',password);
    await page.click('#session-form button');
    await page.waitForURL('**/work/');
    await page.locator('#record').waitFor();
    const fits = () => page.evaluate(() => document.documentElement.scrollWidth<=innerWidth);
    assert(await fits());
    await page.fill('[name=final]','104');
    await page.fill('[name=idle]','4');
    await page.fill('[name=acres]','3');
    await page.click('#preview');
    await page.getByText(/less than elapsed/).waitFor();
    await page.fill('[name=idle]','1');
    await page.click('#preview');
    assert.equal(calls.length,0);
    const file = buffer => ({name:'field.jpg',mimeType:'image/jpeg',buffer});
    for (const buffer of [Buffer.from('<html>'),Buffer.from([255,216,255,0]),Buffer.alloc(5242881)]) {
      await page.setInputFiles('#picker',file(buffer));
      await page.getByText(/Photo rejected/).waitFor();
      assert(!await page.isVisible('#photo'));
    }
    const jpeg = await page.evaluate(() => {
      const canvas=document.createElement('canvas');
      canvas.getContext('2d').fillRect(0,0,100,100);
      return canvas.toDataURL('image/jpeg').split(',')[1];
    });
    const good = file(Buffer.from(jpeg,'base64'));
    const chooser = page.waitForEvent('filechooser');
    await page.getByRole('button',{name:'Choose file'}).click();
    const picker = await chooser;
    assert.equal(await picker.element().getAttribute('capture'),null);
    await picker.setFiles(good);
    await page.locator('#photo').waitFor();
    assert(await fits());
    if(process.env.C02_SCREENSHOT) await page.screenshot({path:process.env.C02_SCREENSHOT.replace('c02-work','c04-record'),fullPage:true});
    await page.click('#preview');
    await page.getByText('Retry estimate').waitFor();
    const requested = page.waitForRequest('**/jobs/7/quote/');
    await page.click('#preview');
    await requested;
    await page.fill('[name=acres]','3.5');
    const received = page.waitForResponse('**/jobs/7/quote/');
    release();
    await received;
    await page.waitForLoadState('networkidle');
    assert(!await page.isVisible('#review'));
    await page.fill('[name=acres]','3');
    await page.locator('#preview').evaluate(b => {b.click();b.click();});
    await page.locator('#review').waitFor();
    assert.equal(calls.length,3);
    for (const call of calls) {
      assert.deepEqual(call.body,{final:'104',idle:'1',acres:'3'});
      assert(call.headers['x-csrftoken']);
      assert(!call.headers['idempotency-key']);
    }
    assert.equal(await page.innerText('#amount'),'₹3,000.00');
    assert.equal(await page.innerText('#rate-unit'),'प्रति घंटा दर');
    assert.equal(await page.innerText('#accept [lang=hi]'),'मुझे ये माप मंज़ूर हैं');
    for (const width of [180,360]) {
      await page.setViewportSize({width,height:800});
      assert(await page.locator('#review').evaluate(el=>el.scrollWidth<=el.clientWidth));
      for (const id of ['#accept','#edit']) {
        await page.locator(id).scrollIntoViewIfNeeded();
        assert(await page.locator(id).evaluate(el=>el.offsetHeight>=44 && el.offsetWidth>=44));
      }
    }
    await page.locator('#review').evaluate(el=>el.scrollTop=0);
    assert(await page.isDisabled('[name=final]'));
    assert(await page.locator('#review').evaluate(el=>el.scrollWidth<=el.clientWidth));
    if(process.env.C02_SCREENSHOT) await page.screenshot({path:process.env.C02_SCREENSHOT.replace('c02-work','c04-review')});
    await page.click('#accept');
    await page.getByText(/Readings agreed/).waitFor();
    await page.click('#revise');
    assert(!await page.isVisible('#quote-status'));
    await page.click('#remove');
    assert(!await page.isVisible('#photo'));
    await page.setInputFiles('#camera',good);
    await page.locator('#photo').waitFor();
    await page.click('#preview');
    await page.getByText('Retry estimate').waitFor();
    assert(!await page.isVisible('#review'));
    await page.click('#preview');
    await page.getByText('Check acreage.').waitFor();
    assert.equal(await page.locator('[name=acres]').getAttribute('aria-invalid'),'true');
    await page.fill('[name=acres]','3.1');
    await page.click('#preview');
    await page.getByText(/already closed/).waitFor();
    assert(!await page.isVisible('#photo'));
    assert(await page.isDisabled('#preview'));
    assert.deepEqual(errors,[]);
    console.log('C04 browser contract checks passed');
    await require('./c05.cjs')(page,good);
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
}
check().catch(error=>{console.error(error);process.exitCode=1;});
